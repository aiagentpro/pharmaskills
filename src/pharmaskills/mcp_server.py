# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""MCP server: every deterministic CLI command exposed generically as an MCP tool.

Tools are derived by introspecting ``pharmaskills.cli.app`` (click parameters become the JSON
input schema). A call runs the CLI command in-process with ``--json`` and returns the parsed
envelope ``{ok, summary, data, report_path, exit_code}``. Path-like parameters are confined to the
project directory. Built on the ``mcp`` 2.x SDK (``MCPServer``); the low-level list and call hooks
are overridden so the tool schemas come from the CLI definitions rather than function signatures.

Nothing in this module sends data anywhere except through the commands it wraps.
"""

from __future__ import annotations

import contextlib
import json
import os
import re
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import typer
from mcp.server.mcpserver import MCPServer
from mcp_types import CallToolResult, TextContent
from mcp_types import Tool as MCPTool
from typer.testing import CliRunner

from pharmaskills import _meta
from pharmaskills.util.paths import PathTraversalError, resolve_within

SERVER_NAME = _meta.NAME
LOOPBACK_HOSTS = frozenset({"127.0.0.1", "localhost", "::1"})

#: Command groups never exposed over MCP (they manage the server itself).
EXCLUDED_GROUPS = frozenset({"mcp"})
#: Individual tool names not safe or not meaningful over MCP. ``eval_run`` can launch headless
#: model agents and spend money; ``setup`` installs software and rewrites agent config files.
#: The rest of the CLI is deterministic.
EXCLUDED_TOOLS = frozenset({"eval_run", "setup"})

_PATH_NAME_RE = re.compile(r"path|file|dir|folder|spec|out|report|study", re.IGNORECASE)

ENVELOPE_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "ok": {"type": "boolean"},
        "summary": {"type": "string"},
        "data": {"type": "object"},
        "report_path": {"type": ["string", "null"]},
        "exit_code": {"type": "integer", "description": "0 ok, 1 runtime error, 2 validation"},
    },
    "required": ["ok", "summary", "exit_code"],
}

#: Aliases for the PRD tool names: ``connectors <name> <op>`` is also exposed as ``<name>_<op>``.
CONNECTOR_GROUP = "connectors"


@dataclass
class ParamSpec:
    name: str
    kind: str  # "argument" | "option"
    flag: str  # primary option flag, "" for arguments
    negative_flag: str  # secondary flag for booleans, "" if none
    is_flag: bool
    multiple: bool
    is_path: bool
    typed_path: bool
    required: bool


@dataclass
class ToolSpec:
    name: str
    path: list[str]
    description: str
    input_schema: dict[str, Any]
    params: dict[str, ParamSpec] = field(default_factory=dict)
    has_json: bool = True
    alias_of: str | None = None


def _json_default(value: Any) -> Any:
    if isinstance(value, Path | os.PathLike):
        return str(value)
    if isinstance(value, str | int | float | bool):
        return value
    return None


def _type_name(param: Any) -> str:
    """Click parameter type name. Typer 0.27 vendors click, so duck typing is used throughout."""
    return str(getattr(param.type, "name", "")).lower()


def _value_schema(param: Any) -> dict[str, Any]:
    name = _type_name(param)
    choices = getattr(param.type, "choices", None)
    schema: dict[str, Any]
    if choices:
        schema = {"type": "string", "enum": [str(c) for c in choices]}
    elif name.startswith("int"):
        schema = {"type": "integer"}
    elif name.startswith("float"):
        schema = {"type": "number"}
    elif name.startswith("bool") or getattr(param, "is_flag", False):
        schema = {"type": "boolean"}
    elif _is_typed_path(param):
        schema = {"type": "string", "description": "Path inside the project directory."}
    else:
        schema = {"type": "string"}
    return schema


def _is_typed_path(param: Any) -> bool:
    return _type_name(param) in ("path", "file", "filename", "directory")


def _is_path_param(param: Any) -> bool:
    if _is_typed_path(param):
        return True
    return bool(param.name and _PATH_NAME_RE.search(param.name))


def _tool_for(path: list[str], cmd: Any) -> ToolSpec | None:
    if not any("--json" in getattr(p, "opts", []) for p in cmd.params):
        return None  # placeholder or non-JSON command: not a deterministic tool
    props: dict[str, Any] = {}
    required: list[str] = []
    params: dict[str, ParamSpec] = {}
    for p in cmd.params:
        if p.name is None or "--json" in getattr(p, "opts", []):
            continue
        if getattr(p, "hidden", False):
            continue
        schema = _value_schema(p)
        if p.multiple or p.nargs != 1:
            schema = {"type": "array", "items": schema}
        help_text = getattr(p, "help", None)
        if help_text:
            schema["description"] = str(help_text)
        default = _json_default(p.default) if not callable(p.default) else None
        if default is not None and not (isinstance(default, bool) and not p.default):
            schema["default"] = default
        props[p.name] = schema
        if p.required:
            required.append(p.name)
        is_arg = getattr(p, "param_type_name", "") == "argument"
        flag = "" if is_arg else max(p.opts, key=len) if p.opts else ""
        neg = ""
        if getattr(p, "secondary_opts", None):
            neg = max(p.secondary_opts, key=len)
        params[p.name] = ParamSpec(
            name=p.name,
            kind="argument" if is_arg else "option",
            flag=flag,
            negative_flag=neg,
            is_flag=bool(getattr(p, "is_flag", False)),
            multiple=bool(p.multiple or p.nargs != 1),
            is_path=_is_path_param(p),
            typed_path=_is_typed_path(p),
            required=bool(p.required),
        )
    name = "_".join(path).replace("-", "_")
    doc = (cmd.help or cmd.short_help or "").strip().split("\n\n")[0].replace("\n", " ")
    input_schema: dict[str, Any] = {
        "type": "object",
        "properties": props,
        "additionalProperties": False,
    }
    if required:
        input_schema["required"] = required
    return ToolSpec(
        name=name,
        path=list(path),
        description=f"{doc} (pharmaskills {' '.join(path)})",
        input_schema=input_schema,
        params=params,
    )


def _walk(cmd: Any, path: list[str]) -> list[ToolSpec]:
    specs: list[ToolSpec] = []
    if hasattr(cmd, "commands"):
        for sub_name, sub in sorted(cmd.commands.items()):
            if not path and sub_name in EXCLUDED_GROUPS:
                continue
            specs.extend(_walk(sub, [*path, sub_name]))
        return specs
    spec = _tool_for(path, cmd)
    if spec is not None and spec.name not in EXCLUDED_TOOLS:
        specs.append(spec)
    return specs


def build_tool_specs(app: typer.Typer | None = None) -> list[ToolSpec]:
    """Introspect the CLI and return one spec per deterministic command, plus connector aliases."""
    if app is None:
        from pharmaskills.cli import app as cli_app

        app = cli_app
    root = typer.main.get_command(app)
    specs = _walk(root, [])
    names = {s.name for s in specs}
    aliases: list[ToolSpec] = []
    for s in specs:
        if len(s.path) == 3 and s.path[0] == CONNECTOR_GROUP:
            alias = f"{s.path[1]}_{s.path[2]}".replace("-", "_")
            if alias not in names and s.path[1] != "ct":
                names.add(alias)
                aliases.append(
                    ToolSpec(
                        name=alias,
                        path=s.path,
                        description=s.description,
                        input_schema=s.input_schema,
                        params=s.params,
                        alias_of=s.name,
                    )
                )
    return sorted([*specs, *aliases], key=lambda t: t.name)


# ---------------------------------------------------------------- execution


def _error(summary: str, code: int = 2, data: dict[str, Any] | None = None) -> dict[str, Any]:
    return {
        "ok": False,
        "summary": summary,
        "data": data or {},
        "report_path": None,
        "exit_code": code,
    }


def _confine(base: Path, value: Any) -> Any:
    """Return ``value`` (str or list of str) resolved inside ``base``; raises on escape."""
    if isinstance(value, list):
        return [_confine(base, v) for v in value]
    if isinstance(value, str | os.PathLike):
        return str(resolve_within(base, str(value)))
    return value


def build_argv(spec: ToolSpec, arguments: dict[str, Any], base: Path) -> list[str]:
    """Translate tool arguments into CLI argv. Raises ``ValueError`` or ``PathTraversalError``."""
    unknown = sorted(set(arguments) - set(spec.params))
    if unknown:
        raise ValueError(f"unknown parameter(s): {', '.join(unknown)}")
    missing = sorted(
        n for n, p in spec.params.items() if p.required and arguments.get(n) in (None, [], "")
    )
    if missing:
        raise ValueError(f"missing required parameter(s): {', '.join(missing)}")
    options: list[str] = []
    positionals: list[str] = []
    for name, ps in spec.params.items():
        if name not in arguments or arguments[name] is None:
            continue
        value = arguments[name]
        if ps.is_path:
            value = _confine(base, value) if ps.typed_path else _check_inside(base, value)
        if ps.kind == "argument":
            items = value if isinstance(value, list) else [value]
            positionals += [_to_text(v) for v in items]
        elif isinstance(value, bool):
            if value and ps.flag:
                options.append(ps.flag)
            elif not value and ps.negative_flag:
                options.append(ps.negative_flag)
        else:
            items = value if isinstance(value, list) else [value]
            for item in items:
                options += [ps.flag, _to_text(item)]
    argv = [*spec.path, *options, "--json"]
    if positionals:
        argv += ["--", *positionals]
    return argv


def _to_text(value: Any) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


def _check_inside(base: Path, value: Any) -> Any:
    """Validate a path-like value without rewriting it."""
    _confine(base, value)
    return value


class ToolRunner:
    """Executes tool calls in-process against the CLI, serialised by a lock."""

    def __init__(
        self,
        specs: list[ToolSpec],
        project_dir: Path | None = None,
        app: typer.Typer | None = None,
    ) -> None:
        self.specs = {s.name: s for s in specs}
        self.project_dir = (project_dir or Path.cwd()).resolve()
        self._app = app
        self._lock = threading.Lock()

    def _cli(self) -> typer.Typer:
        if self._app is None:
            from pharmaskills.cli import app

            self._app = app
        return self._app

    def call(self, name: str, arguments: dict[str, Any] | None) -> dict[str, Any]:
        spec = self.specs.get(name)
        if spec is None:
            return _error(f"unknown tool {name!r}")
        try:
            argv = build_argv(spec, dict(arguments or {}), self.project_dir)
        except PathTraversalError as exc:
            return _error(f"rejected: {exc}")
        except ValueError as exc:
            return _error(str(exc))
        with self._lock, contextlib.chdir(self.project_dir):
            result = CliRunner().invoke(self._cli(), argv, catch_exceptions=True)
        return _envelope(result.stdout, result.exit_code, result.exception)


def _envelope(stdout: str, exit_code: int, exc: BaseException | None) -> dict[str, Any]:
    text = stdout.strip()
    if exc is not None and not isinstance(exc, SystemExit):
        return _error(f"{type(exc).__name__}: {exc}", 1)
    try:
        payload = json.loads(text)
    except ValueError:
        payload = None
    if isinstance(payload, dict) and "ok" in payload:
        return {
            "ok": bool(payload.get("ok")),
            "summary": str(payload.get("summary", "")),
            "data": payload.get("data") or {},
            "report_path": payload.get("report_path"),
            "exit_code": int(payload.get("exit_code", exit_code)),
        }
    return _error(text or f"command exited with code {exit_code}", exit_code or 1)


# ---------------------------------------------------------------- server


class PharmaSkillsServer(MCPServer[Any]):  # type: ignore[misc]
    """MCPServer whose tool list and tool calls come from the CLI definitions."""

    def __init__(self, project_dir: Path | None = None, app: typer.Typer | None = None) -> None:
        super().__init__(
            name=SERVER_NAME,
            title=_meta.DISPLAY_NAME,
            instructions=(
                "Deterministic pharma tools (SDTM, CT, Define-XML, stats, safety, CMC, "
                "connectors). Outputs are drafts for qualified human review. Paths must be "
                "inside the project directory."
            ),
            version=_meta.VERSION,
        )
        self.specs = build_tool_specs(app)
        self.runner = ToolRunner(self.specs, project_dir, app)
        self._by_name = {s.name: s for s in self.specs}

    def _tool_input_schema(self, name: str) -> dict[str, Any] | None:
        spec = self._by_name.get(name)
        return spec.input_schema if spec else None

    async def list_tools(self) -> list[MCPTool]:
        return [
            MCPTool(
                name=s.name,
                description=s.description,
                input_schema=s.input_schema,
                output_schema=ENVELOPE_SCHEMA,
            )
            for s in self.specs
        ]

    async def call_tool(
        self, name: str, arguments: dict[str, Any], context: Any = None
    ) -> CallToolResult:
        envelope = self.runner.call(name, arguments)
        return CallToolResult(
            content=[TextContent(type="text", text=json.dumps(envelope, indent=2, default=str))],
            structured_content=envelope,
            is_error=not envelope["ok"],
        )


def _register_resources(server: PharmaSkillsServer) -> None:
    @server.resource(  # type: ignore[untyped-decorator]
        "pharmaskills://standards/{id}",
        name="standard",
        description="Document structure definition from pharmaskills.standards",
        mime_type="application/json",
    )
    def standard(id: str) -> str:  # noqa: A002 - parameter name fixed by the URI template
        from pharmaskills.standards import StandardError, list_standards, load_standard

        try:
            return load_standard(id).model_dump_json(indent=2)
        except (StandardError, KeyError, FileNotFoundError, OSError):
            return json.dumps({"error": f"unknown standard {id!r}", "available": list_standards()})

    @server.resource(  # type: ignore[untyped-decorator]
        "pharmaskills://ct/{codelist}",
        name="ct-codelist",
        description="CDISC codelist from the locally cached controlled terminology",
        mime_type="application/json",
    )
    def ct_codelist(codelist: str) -> str:
        from pharmaskills.config import load_settings
        from pharmaskills.ct import CTError, load_cached

        try:
            pkg = load_cached(load_settings())
        except CTError as exc:
            return json.dumps(
                {
                    "error": f"controlled terminology is not cached: {exc}",
                    "hint": "pharmaskills ct sync",
                }
            )
        cl = pkg.codelist(codelist)
        if cl is None:
            return json.dumps({"error": f"codelist {codelist!r} not found in CT {pkg.version}"})
        return json.dumps(
            {
                "version": pkg.version,
                "code": cl.code,
                "name": cl.name,
                "submission_value": cl.submission_value,
                "extensible": cl.extensible,
                "terms": [
                    {"code": t.code, "value": t.submission_value, "synonyms": list(t.synonyms)}
                    for t in cl.terms.values()
                ],
            },
            indent=2,
        )

    @server.resource(  # type: ignore[untyped-decorator]
        "pharmaskills://skills",
        name="skills",
        description="Skill catalogue from SKILL.md frontmatter",
        mime_type="application/json",
    )
    def skills() -> str:
        from pharmaskills.skilltools.registry import load_registry

        return json.dumps({"skills": [s.model_dump() for s in load_registry()]}, indent=2)


def create_server(
    project_dir: Path | None = None, app: typer.Typer | None = None
) -> PharmaSkillsServer:
    """Build the server with tools and resources registered."""
    server = PharmaSkillsServer(project_dir, app)
    _register_resources(server)
    return server


def serve(
    transport: str = "stdio",
    host: str = "127.0.0.1",
    port: int = 8765,
    project_dir: Path | None = None,
) -> None:
    """Run the server. HTTP is bound to loopback only; anything else is refused."""
    if transport not in ("stdio", "http"):
        raise ValueError(f"unknown transport {transport!r}; use stdio or http")
    if transport == "http" and host not in LOOPBACK_HOSTS:
        raise ValueError(f"refusing to bind {host!r}: HTTP transport is loopback only")
    server = create_server(project_dir)
    if transport == "stdio":
        server.run("stdio")
    else:  # pragma: no cover - blocking network listener
        server.run("streamable-http", host=host, port=port)
