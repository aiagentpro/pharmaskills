# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""``pharmaskills mcp``: serve the MCP server and install client configuration.

Config formats and how sure we are of them (verify against each client's current docs):

- claude-code project scope: ``.mcp.json`` with top-level ``mcpServers`` (documented, confident).
  User scope: top-level ``mcpServers`` in ``~/.claude.json`` (believed correct; the file also holds
  unrelated client state which is preserved).
- cursor: ``.cursor/mcp.json`` or ``~/.cursor/mcp.json`` with ``mcpServers`` (confident).
- gemini-cli: ``.gemini/settings.json`` or ``~/.gemini/settings.json`` with ``mcpServers``
  (confident).
- codex: ``~/.codex/config.toml`` table ``[mcp_servers.pharmaskills]`` (confident for user scope).
  A project-scoped ``.codex/config.toml`` is written when ``--scope project`` is given; support for
  project-level Codex config is UNCERTAIN and depends on the Codex version.
- opencode: ``opencode.json`` (project) or ``~/.config/opencode/opencode.json`` (user) with an
  ``mcp`` map whose entries are ``{"type": "local", "command": [...], "enabled": true}``
  (believed correct, less certain than the others).
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Annotated, Any

import typer

from pharmaskills._meta import NAME
from pharmaskills.util.output import Exit, Result, emit

JsonOpt = Annotated[bool, typer.Option("--json", help="Emit machine-readable JSON.")]

app = typer.Typer(help="MCP server: serve and install.", no_args_is_help=True)

SERVER_KEY = NAME
COMMAND = NAME
ARGS = ["mcp", "serve"]
CLIENTS = ("claude-code", "codex", "cursor", "gemini-cli", "opencode")
SCOPES = ("project", "user")


class InstallError(ValueError):
    """The existing configuration file cannot be merged safely."""


def entry_for(client: str) -> dict[str, Any]:
    """The server entry for ``client`` (JSON-based clients)."""
    if client == "opencode":
        return {"type": "local", "command": [COMMAND, *ARGS], "enabled": True}
    entry: dict[str, Any] = {"command": COMMAND, "args": list(ARGS)}
    if client == "claude-code":
        entry = {"type": "stdio", **entry, "env": {}}
    return entry


def config_path(client: str, scope: str, project: Path, home: Path) -> Path:
    root = project if scope == "project" else home
    if client == "claude-code":
        return project / ".mcp.json" if scope == "project" else home / ".claude.json"
    if client == "cursor":
        return root / ".cursor" / "mcp.json"
    if client == "gemini-cli":
        return root / ".gemini" / "settings.json"
    if client == "codex":
        return root / ".codex" / "config.toml"
    if client == "opencode":
        return (
            project / "opencode.json"
            if scope == "project"
            else (home / ".config" / "opencode" / "opencode.json")
        )
    raise InstallError(f"unknown client {client!r}")


def _servers_key(client: str) -> str:
    return "mcp" if client == "opencode" else "mcpServers"


def merge_json(existing: str | None, client: str) -> tuple[str, bool]:
    """Merge the pharmaskills entry into JSON text. Returns (new_text, changed)."""
    if existing is None or not existing.strip():
        doc: dict[str, Any] = {}
    else:
        try:
            doc = json.loads(existing)
        except ValueError as exc:
            raise InstallError(f"existing config is not valid JSON: {exc}") from exc
        if not isinstance(doc, dict):
            raise InstallError("existing config is not a JSON object")
    key = _servers_key(client)
    servers = doc.get(key)
    if servers is None:
        servers = {}
    if not isinstance(servers, dict):
        raise InstallError(f"existing {key!r} is not an object")
    entry = entry_for(client)
    changed = servers.get(SERVER_KEY) != entry
    servers[SERVER_KEY] = entry
    doc[key] = servers
    if client == "opencode" and "$schema" not in doc:
        doc = {"$schema": "https://opencode.ai/config.json", **doc}
    return json.dumps(doc, indent=2) + "\n", changed or not existing


_TOML_ARGS = ", ".join(json.dumps(a) for a in ARGS)
_TOML_BLOCK = f'[mcp_servers.{SERVER_KEY}]\ncommand = "{COMMAND}"\nargs = [{_TOML_ARGS}]\n'
_TOML_TABLE_RE = re.compile(
    rf"^\[mcp_servers\.{SERVER_KEY}\][^\n]*\n(?:(?!\[)[^\n]*\n?)*", re.MULTILINE
)


def merge_toml(existing: str | None) -> tuple[str, bool]:
    """Idempotently set ``[mcp_servers.pharmaskills]`` in a Codex config.toml (text based)."""
    text = existing or ""
    if _TOML_TABLE_RE.search(text):
        match = _TOML_TABLE_RE.search(text)
        assert match is not None
        current = match.group(0)
        if current.rstrip("\n") == _TOML_BLOCK.rstrip("\n"):
            return text, False
        new = text[: match.start()] + _TOML_BLOCK + "\n" + text[match.end() :].lstrip("\n")
        return new.rstrip("\n") + "\n", True
    sep = "" if not text else ("\n" if text.endswith("\n") else "\n\n")
    if text and not text.endswith("\n\n") and text.endswith("\n"):
        sep = "\n"
    return text + sep + _TOML_BLOCK, True


def install(client: str, scope: str, project: Path, home: Path, dry_run: bool) -> dict[str, Any]:
    path = config_path(client, scope, project, home)
    existing = path.read_text(encoding="utf-8") if path.is_file() else None
    if client == "codex":
        new_text, changed = merge_toml(existing)
    else:
        new_text, changed = merge_json(existing, client)
    if changed and not dry_run:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(new_text, encoding="utf-8")
    return {
        "client": client,
        "scope": scope,
        "path": str(path),
        "changed": changed,
        "dry_run": dry_run,
        "written": changed and not dry_run,
        "entry": _TOML_BLOCK if client == "codex" else entry_for(client),
        "content": new_text,
    }


@app.command("serve")
def mcp_serve(
    transport: Annotated[
        str, typer.Option("--transport", help="stdio (default) or http (streamable HTTP).")
    ] = "stdio",
    host: Annotated[str, typer.Option("--host", help="HTTP bind address (loopback only).")] = (
        "127.0.0.1"
    ),
    port: Annotated[int, typer.Option("--port", min=1, max=65535, help="HTTP port.")] = 8765,
    project_dir: Annotated[
        Path | None, typer.Option("--project-dir", help="Directory tool paths are confined to.")
    ] = None,
    json_out: JsonOpt = False,
) -> None:
    """Run the MCP server (stdio by default; stdout carries protocol messages only)."""
    from pharmaskills.mcp_server import serve

    try:
        serve(transport, host, port, project_dir)
    except ValueError as exc:
        emit(Result(ok=False, summary=str(exc), exit_code=Exit.VALIDATION), json_out)
    except OSError as exc:  # port in use and similar
        emit(
            Result(ok=False, summary=f"cannot start server: {exc}", exit_code=Exit.ERROR), json_out
        )


@app.command("tools")
def mcp_tools(json_out: JsonOpt = False) -> None:
    """List the MCP tool names and descriptions this server would expose."""
    from pharmaskills.mcp_server import build_tool_specs

    specs = build_tool_specs()
    emit(
        Result(
            ok=True,
            summary="\n".join(f"{s.name:36s} {s.description}" for s in specs),
            data={
                "tools": [
                    {
                        "name": s.name,
                        "description": s.description,
                        "input_schema": s.input_schema,
                        "alias_of": s.alias_of,
                    }
                    for s in specs
                ]
            },
        ),
        json_out,
    )


@app.command("install")
def mcp_install(
    client: Annotated[
        str, typer.Option("--client", help="claude-code, codex, cursor, gemini-cli or opencode.")
    ],
    scope: Annotated[
        str | None,
        typer.Option("--scope", help="project or user (default: project; codex: user)."),
    ] = None,
    dry_run: Annotated[bool, typer.Option("--dry-run", help="Print the change only.")] = False,
    json_out: JsonOpt = False,
) -> None:
    """Write or print the MCP client entry for the pharmaskills stdio server."""
    if client not in CLIENTS:
        emit(
            Result(
                ok=False,
                summary=f"unknown client {client!r}; choose from {', '.join(CLIENTS)}",
                exit_code=Exit.VALIDATION,
            ),
            json_out,
        )
        return
    chosen = scope or ("user" if client == "codex" else "project")
    if chosen not in SCOPES:
        emit(
            Result(
                ok=False,
                summary=f"scope must be project or user, got {chosen!r}",
                exit_code=Exit.VALIDATION,
            ),
            json_out,
        )
        return
    try:
        info = install(client, chosen, Path.cwd(), Path.home(), dry_run)
    except InstallError as exc:
        emit(Result(ok=False, summary=str(exc), exit_code=Exit.VALIDATION), json_out)
        return
    except OSError as exc:
        emit(
            Result(ok=False, summary=f"cannot write config: {exc}", exit_code=Exit.ERROR), json_out
        )
        return
    verb = "would write" if dry_run else ("wrote" if info["written"] else "already up to date:")
    lines = [f"{verb} {info['path']} ({client}, {chosen} scope)"]
    if dry_run or info["written"]:
        lines.append(info["content"].rstrip())
    emit(Result(ok=True, summary="\n".join(lines), data=info), json_out)
