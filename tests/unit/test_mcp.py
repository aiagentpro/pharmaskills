"""MCP server and installer tests (in-memory protocol client, no network)."""

from __future__ import annotations

import asyncio
import json
from enum import StrEnum
from pathlib import Path
from typing import Annotated, Any

import pytest
import typer
from mcp.client.client import Client
from typer.testing import CliRunner

from pharmaskills import cli_mcp, mcp_server
from pharmaskills.config import Settings
from pharmaskills.ct import install_package
from pharmaskills.mcp_server import (
    build_argv,
    build_tool_specs,
    create_server,
)
from pharmaskills.util.output import Result, emit

CT_FILE = Path(__file__).resolve().parents[1] / "fixtures" / "ct" / "sdtm_terminology_subset.txt"
runner = CliRunner()


def run(coro: Any) -> Any:
    return asyncio.run(coro)


# ---------------------------------------------------------------- synthetic CLI


class Color(StrEnum):
    red = "red"
    blue = "blue"


CALLS: list[list[str]] = []


def make_app() -> typer.Typer:
    app = typer.Typer()
    grp = typer.Typer()
    app.add_typer(grp, name="demo-group")
    adm = typer.Typer()
    app.add_typer(adm, name="mcp")

    @grp.command("do-it")
    def do_it(
        name: Annotated[str, typer.Argument(help="A name.")],
        extra: Annotated[list[str] | None, typer.Argument(help="More.")] = None,
        count: Annotated[int, typer.Option("--count", help="How many.")] = 3,
        ratio: Annotated[float, typer.Option("--ratio")] = 0.5,
        color: Annotated[Color, typer.Option("--color")] = Color.red,
        verbose: Annotated[bool, typer.Option("--verbose/--quiet")] = False,
        tag: Annotated[list[str] | None, typer.Option("--tag")] = None,
        report: Annotated[Path | None, typer.Option("--report")] = None,
        output_name: Annotated[str | None, typer.Option("--output-name")] = None,
        json_out: Annotated[bool, typer.Option("--json")] = False,
    ) -> None:
        """Do a thing.

        Long text that is not part of the tool description.
        """
        CALLS.append([name, str(extra), str(count), str(color), str(verbose), str(tag)])
        emit(
            Result(
                ok=True,
                summary="did it",
                data={
                    "name": name,
                    "extra": extra,
                    "count": count,
                    "color": color.value,
                    "verbose": verbose,
                    "tag": tag,
                    "report": str(report) if report else None,
                },
            ),
            json_out,
        )

    @grp.command("fails")
    def fails(json_out: Annotated[bool, typer.Option("--json")] = False) -> None:
        """Raises."""
        raise RuntimeError("boom")

    @grp.command("plain")
    def plain(json_out: Annotated[bool, typer.Option("--json")] = False) -> None:
        """Prints non JSON."""
        typer.echo("not json")

    @grp.command("no-json")
    def no_json() -> None:
        """Has no --json option so it is not a tool."""

    @adm.command("serve")
    def serve(json_out: Annotated[bool, typer.Option("--json")] = False) -> None:
        """Excluded group."""

    return app


@pytest.fixture
def synth(tmp_path: Path) -> mcp_server.ToolRunner:
    CALLS.clear()
    app = make_app()
    return mcp_server.ToolRunner(build_tool_specs(app), tmp_path, app)


def test_schema_from_click_params() -> None:
    specs = {s.name: s for s in build_tool_specs(make_app())}
    assert set(specs) == {"demo_group_do_it", "demo_group_fails", "demo_group_plain"}
    spec = specs["demo_group_do_it"]
    props = spec.input_schema["properties"]
    assert spec.input_schema["required"] == ["name"]
    assert props["count"] == {"type": "integer", "description": "How many.", "default": 3}
    assert props["ratio"]["type"] == "number"
    assert props["color"]["enum"] == ["red", "blue"]
    assert props["verbose"]["type"] == "boolean"
    assert props["tag"] == {"type": "array", "items": {"type": "string"}}
    assert props["extra"]["type"] == "array"
    assert "json_out" not in props
    assert spec.description.startswith("Do a thing. (pharmaskills demo-group do-it)")
    assert "Long text" not in spec.description
    assert spec.params["report"].typed_path and spec.params["output_name"].is_path
    assert not spec.params["output_name"].typed_path


def test_call_builds_argv_and_parses_json(synth: mcp_server.ToolRunner) -> None:
    out = synth.call(
        "demo_group_do_it",
        {
            "name": "a",
            "extra": ["b", "-c"],
            "count": 7,
            "color": "blue",
            "verbose": True,
            "tag": ["x", "y"],
        },
    )
    assert out["ok"] and out["exit_code"] == 0 and out["summary"] == "did it"
    assert out["data"]["count"] == 7 and out["data"]["color"] == "blue"
    assert out["data"]["extra"] == ["b", "-c"] and out["data"]["tag"] == ["x", "y"]
    assert out["data"]["verbose"] is True
    quiet = synth.call("demo_group_do_it", {"name": "a", "verbose": False})
    assert quiet["data"]["verbose"] is False
    assert set(out) == {"ok", "summary", "data", "report_path", "exit_code"}


def test_validation_errors(synth: mcp_server.ToolRunner) -> None:
    assert synth.call("nope", {})["exit_code"] == 2
    assert (
        "unknown parameter" in synth.call("demo_group_do_it", {"name": "a", "bogus": 1})["summary"]
    )
    assert "missing required" in synth.call("demo_group_do_it", {})["summary"]
    bad_choice = synth.call("demo_group_do_it", {"name": "a", "color": "green"})
    assert bad_choice["ok"] is False and bad_choice["exit_code"] == 2
    assert synth.call("demo_group_do_it", {"name": "a", "count": "many"})["exit_code"] == 2


def test_exceptions_and_non_json_output(synth: mcp_server.ToolRunner) -> None:
    crashed = synth.call("demo_group_fails", {})
    assert crashed["ok"] is False and crashed["exit_code"] == 1
    assert "RuntimeError: boom" in crashed["summary"]
    plain = synth.call("demo_group_plain", {})
    assert plain["ok"] is False and "not json" in plain["summary"]


def test_path_traversal_rejected_and_command_not_run(
    synth: mcp_server.ToolRunner, tmp_path: Path
) -> None:
    for bad in ("../escape.json", "/etc/passwd", "sub/../../x"):
        out = synth.call("demo_group_do_it", {"name": "a", "report": bad})
        assert out["ok"] is False and out["exit_code"] == 2
        assert "escapes project directory" in out["summary"]
    out = synth.call("demo_group_do_it", {"name": "a", "output_name": "../../x"})
    assert out["ok"] is False and "escapes" in out["summary"]
    assert CALLS == []  # the command never ran


def test_symlink_escape_rejected(synth: mcp_server.ToolRunner, tmp_path: Path) -> None:
    outside = tmp_path.parent / f"{tmp_path.name}_outside"
    outside.mkdir()
    (tmp_path / "link").symlink_to(outside, target_is_directory=True)
    out = synth.call("demo_group_do_it", {"name": "a", "report": "link/r.json"})
    assert out["ok"] is False and "escapes" in out["summary"]
    assert CALLS == []


def test_path_inside_project_accepted(synth: mcp_server.ToolRunner, tmp_path: Path) -> None:
    out = synth.call("demo_group_do_it", {"name": "a", "report": "out/r.json"})
    assert out["ok"] and out["data"]["report"] == str(tmp_path.resolve() / "out" / "r.json")
    ok2 = synth.call("demo_group_do_it", {"name": "a", "output_name": "plain-name"})
    assert ok2["ok"]


def test_build_argv_unit(tmp_path: Path) -> None:
    spec = {s.name: s for s in build_tool_specs(make_app())}["demo_group_do_it"]
    argv = build_argv(
        spec, {"name": "n", "extra": ["e"], "tag": ["t1", "t2"], "verbose": True}, tmp_path
    )
    assert argv[:2] == ["demo-group", "do-it"]
    assert argv.count("--tag") == 2 and "--verbose" in argv and argv[-3:] == ["--", "n", "e"]
    assert "--json" in argv
    with pytest.raises(ValueError):
        build_argv(spec, {}, tmp_path)


# ---------------------------------------------------------------- real CLI


def test_real_tool_listing_names_and_schemas() -> None:
    server = create_server()
    tools = {t.name: t for t in run(server.list_tools())}
    expected = [
        "sdtm_build",
        "ct_lookup",
        "ct_codelist",
        "stats_sample_size",
        "safety_validate_e2b",
        "skills_list",
        "define_build",
        "connectors_pubmed_search",
        "pubmed_search",
        "connectors_list",
        "clinicaltrials_search",
        "openfda_fetch",
        "pubmed_build_query",
        "cdisc_library_search",
    ]
    for name in expected:
        assert name in tools, name
    for banned in ("mcp_serve", "mcp_install", "mcp_tools", "eval_run", "setup"):
        assert banned not in tools
    lookup = tools["ct_lookup"]
    assert lookup.input_schema["required"] == ["term"]
    assert "codelist" in lookup.input_schema["properties"]
    assert "json_out" not in lookup.input_schema["properties"]
    assert set(lookup.output_schema["properties"]) == {
        "ok",
        "summary",
        "data",
        "report_path",
        "exit_code",
    }
    assert tools["pubmed_search"].input_schema == tools["connectors_pubmed_search"].input_schema
    assert tools["sdtm_build"].input_schema["type"] == "object"
    assert all(t.description for t in tools.values())


def test_protocol_round_trip_skills_list(tmp_path: Path) -> None:
    async def go() -> Any:
        server = create_server(tmp_path)
        async with Client(server) as client:
            listed = await client.list_tools()
            res = await client.call_tool("skills_list", {})
            return len(listed.tools), res

    count, res = run(go())
    assert count > 40
    assert res.is_error is False
    env = res.structured_content
    assert env["ok"] is True and env["exit_code"] == 0 and "skills" in env["data"]


def test_ct_lookup_round_trip(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    cache = tmp_path / "cache"
    monkeypatch.setenv("PHARMASKILLS_CACHE_DIR", str(cache))
    install_package(Settings(cache_dir=str(cache)), CT_FILE, "2024-03-29")
    server = create_server(tmp_path)
    res = run(server.call_tool("ct_lookup", {"term": "MALE", "codelist": "SEX"}))
    assert res.is_error is False
    env = res.structured_content
    assert env["ok"] and env["data"]["version"] == "2024-03-29"
    assert {h["codelist_submission"] for h in env["data"]["hits"]} == {"SEX"}
    assert json.loads(res.content[0].text)["ok"] is True
    miss = run(server.call_tool("ct_lookup", {"term": "ZZZZ"}))
    assert miss.is_error and miss.structured_content["exit_code"] == 2


def test_ct_validate_values_path_confinement(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cache = tmp_path / "cache"
    monkeypatch.setenv("PHARMASKILLS_CACHE_DIR", str(cache))
    install_package(Settings(cache_dir=str(cache)), CT_FILE, "2024-03-29")
    project = tmp_path / "proj"
    project.mkdir()
    (project / "v.csv").write_text("sex\nM\nF\n")
    (tmp_path / "secret.csv").write_text("sex\nM\n")
    server = create_server(project)
    ok = run(
        server.call_tool(
            "ct_validate_values", {"codelist": "SEX", "file": "v.csv", "column": "sex"}
        )
    )
    assert ok.structured_content["ok"] is True
    bad = run(
        server.call_tool(
            "ct_validate_values",
            {"codelist": "SEX", "file": "../secret.csv", "column": "sex"},
        )
    )
    assert bad.is_error and "escapes project directory" in bad.structured_content["summary"]
    assert bad.structured_content["exit_code"] == 2


def test_connector_tool_reports_not_configured(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("CDISC_LIBRARY_API_KEY", raising=False)
    monkeypatch.setenv("PHARMASKILLS_CACHE_DIR", str(tmp_path))
    server = create_server(tmp_path)
    res = run(server.call_tool("cdisc_library_search", {"query": "AE"}))
    assert res.is_error and "not configured" in res.structured_content["summary"]
    assert res.structured_content["exit_code"] == 1
    built = run(server.call_tool("pubmed_build_query", {"term": ["aspirin"]}))
    assert built.structured_content["data"]["query"] == "aspirin[Title/Abstract]"


# ---------------------------------------------------------------- resources


def test_resources(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    cache = tmp_path / "cache"
    monkeypatch.setenv("PHARMASKILLS_CACHE_DIR", str(cache))
    server = create_server(tmp_path)

    def read(uri: str) -> dict[str, Any]:
        contents = list(run(server.read_resource(uri)))
        return json.loads(contents[0].content)  # type: ignore[no-any-return]

    assert read("pharmaskills://standards/ich-e3")["id"] == "ich-e3"
    missing = read("pharmaskills://standards/not-real")
    assert "unknown standard" in missing["error"] and "ich-e3" in missing["available"]
    assert "not cached" in read("pharmaskills://ct/SEX")["error"]
    install_package(Settings(cache_dir=str(cache)), CT_FILE, "2024-03-29")
    cl = read("pharmaskills://ct/SEX")
    assert cl["version"] == "2024-03-29" and cl["terms"]
    assert "not found" in read("pharmaskills://ct/NOPE")["error"]
    assert read("pharmaskills://skills")["skills"]
    templates = [t.uri_template for t in run(server.list_resource_templates())]
    assert (
        "pharmaskills://standards/{id}" in templates and "pharmaskills://ct/{codelist}" in templates
    )


# ---------------------------------------------------------------- serve


def test_serve_refuses_non_loopback_and_dispatches(monkeypatch: pytest.MonkeyPatch) -> None:
    with pytest.raises(ValueError, match="loopback"):
        mcp_server.serve("http", host="0.0.0.0")
    with pytest.raises(ValueError, match="unknown transport"):
        mcp_server.serve("sse")
    seen: list[tuple[Any, ...]] = []

    def fake_run(self: Any, transport: str, **kw: Any) -> None:
        seen.append((transport, kw))

    monkeypatch.setattr(mcp_server.PharmaSkillsServer, "run", fake_run)
    mcp_server.serve("stdio")
    mcp_server.serve("http", host="127.0.0.1", port=9911)
    assert seen[0] == ("stdio", {})
    assert seen[1] == ("streamable-http", {"host": "127.0.0.1", "port": 9911})


def test_cli_serve_and_tools(monkeypatch: pytest.MonkeyPatch) -> None:
    from pharmaskills.cli import app

    bad = runner.invoke(app, ["mcp", "serve", "--transport", "http", "--host", "0.0.0.0", "--json"])
    assert bad.exit_code == 2 and "loopback" in json.loads(bad.output)["summary"]
    assert runner.invoke(app, ["mcp", "serve", "--transport", "x"]).exit_code == 2
    called: list[Any] = []
    monkeypatch.setattr(mcp_server, "serve", lambda *a, **k: called.append(a))
    ok = runner.invoke(app, ["mcp", "serve", "--port", "9000"])
    assert ok.exit_code == 0 and called == [("stdio", "127.0.0.1", 9000, None)]

    def boom(*a: Any, **k: Any) -> None:
        raise OSError("address in use")

    monkeypatch.setattr(mcp_server, "serve", boom)
    err = runner.invoke(app, ["mcp", "serve", "--transport", "http", "--json"])
    assert err.exit_code == 1 and "address in use" in err.output
    tools = runner.invoke(app, ["mcp", "tools", "--json"])
    assert tools.exit_code == 0
    names = [t["name"] for t in json.loads(tools.output)["data"]["tools"]]
    assert "ct_lookup" in names and "mcp_serve" not in names
    assert runner.invoke(app, ["mcp", "tools"]).exit_code == 0
    assert runner.invoke(app, ["mcp", "--help"]).exit_code == 0


# ---------------------------------------------------------------- install


@pytest.fixture
def home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    h = tmp_path / "home"
    h.mkdir()
    monkeypatch.setenv("HOME", str(h))
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: h))
    proj = tmp_path / "project"
    proj.mkdir()
    monkeypatch.chdir(proj)
    return h


def install_cli(*args: str) -> Any:
    from pharmaskills.cli import app

    return runner.invoke(app, ["mcp", "install", *args, "--json"])


@pytest.mark.parametrize(
    ("client", "rel", "key"),
    [
        ("claude-code", ".mcp.json", "mcpServers"),
        ("cursor", ".cursor/mcp.json", "mcpServers"),
        ("gemini-cli", ".gemini/settings.json", "mcpServers"),
        ("opencode", "opencode.json", "mcp"),
    ],
)
def test_install_json_clients_merge_idempotently(
    client: str, rel: str, key: str, home: Path
) -> None:
    path = Path.cwd() / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"theme": "dark", key: {"other": {"command": "x"}}}))
    first = install_cli("--client", client)
    assert first.exit_code == 0, first.output
    doc = json.loads(path.read_text())
    assert doc["theme"] == "dark" and doc[key]["other"] == {"command": "x"}
    assert "pharmaskills" in doc[key]
    entry = doc[key]["pharmaskills"]
    if client == "opencode":
        assert entry["command"] == ["pharmaskills", "mcp", "serve"] and entry["type"] == "local"
    else:
        assert entry["command"] == "pharmaskills" and entry["args"] == ["mcp", "serve"]
    before = path.read_text()
    second = install_cli("--client", client)
    payload = json.loads(second.output)["data"]
    assert second.exit_code == 0 and payload["changed"] is False
    assert path.read_text() == before


def test_install_creates_file_and_dry_run(home: Path) -> None:
    dry = install_cli("--client", "cursor", "--dry-run")
    assert dry.exit_code == 0
    data = json.loads(dry.output)["data"]
    assert data["dry_run"] and data["changed"] and not data["written"]
    assert not (Path.cwd() / ".cursor" / "mcp.json").exists()
    assert "pharmaskills" in data["content"]
    real = install_cli("--client", "cursor")
    assert json.loads(real.output)["data"]["written"] is True
    assert (Path.cwd() / ".cursor" / "mcp.json").is_file()
    text = runner.invoke(
        __import__("pharmaskills.cli", fromlist=["app"]).app,
        ["mcp", "install", "--client", "cursor", "--dry-run"],
    )
    assert text.exit_code == 0 and "already up to date" not in text.output


def test_install_user_scope_paths(home: Path) -> None:
    install_cli("--client", "claude-code", "--scope", "user")
    install_cli("--client", "gemini-cli", "--scope", "user")
    install_cli("--client", "opencode", "--scope", "user")
    assert "pharmaskills" in json.loads((home / ".claude.json").read_text())["mcpServers"]
    assert (home / ".gemini" / "settings.json").is_file()
    oc = json.loads((home / ".config" / "opencode" / "opencode.json").read_text())
    assert oc["$schema"].startswith("https://opencode.ai") and "pharmaskills" in oc["mcp"]


def test_install_codex_toml_idempotent_and_preserving(home: Path) -> None:
    cfg = home / ".codex" / "config.toml"
    cfg.parent.mkdir(parents=True)
    cfg.write_text('model = "gpt-5"\n\n[mcp_servers.other]\ncommand = "o"\n')
    res = install_cli("--client", "codex")
    assert res.exit_code == 0 and json.loads(res.output)["data"]["path"] == str(cfg)
    text = cfg.read_text()
    assert 'model = "gpt-5"' in text and "[mcp_servers.other]" in text
    assert text.count("[mcp_servers.pharmaskills]") == 1
    assert 'args = ["mcp", "serve"]' in text
    import tomllib

    parsed = tomllib.loads(text)
    assert parsed["mcp_servers"]["pharmaskills"]["command"] == "pharmaskills"
    assert parsed["mcp_servers"]["other"]["command"] == "o"
    again = install_cli("--client", "codex")
    assert json.loads(again.output)["data"]["changed"] is False
    assert cfg.read_text() == text
    # a stale entry is replaced, not duplicated
    cfg.write_text(text.replace('command = "pharmaskills"', 'command = "old"'))
    fixed = install_cli("--client", "codex")
    assert json.loads(fixed.output)["data"]["changed"] is True
    final = cfg.read_text()
    assert final.count("[mcp_servers.pharmaskills]") == 1 and 'command = "old"' not in final
    assert tomllib.loads(final)["mcp_servers"]["other"]["command"] == "o"


def test_install_codex_creates_new_and_project_scope(home: Path) -> None:
    install_cli("--client", "codex")
    assert (home / ".codex" / "config.toml").read_text().startswith("[mcp_servers.pharmaskills]")
    install_cli("--client", "codex", "--scope", "project")
    assert (Path.cwd() / ".codex" / "config.toml").is_file()


def test_install_validation_errors(home: Path) -> None:
    assert install_cli("--client", "vim").exit_code == 2
    assert install_cli("--client", "cursor", "--scope", "galaxy").exit_code == 2
    bad = Path.cwd() / ".mcp.json"
    bad.write_text("{not json")
    res = install_cli("--client", "claude-code")
    assert res.exit_code == 2 and bad.read_text() == "{not json"
    bad.write_text("[1, 2]")
    assert install_cli("--client", "claude-code").exit_code == 2
    bad.write_text(json.dumps({"mcpServers": []}))
    assert install_cli("--client", "claude-code").exit_code == 2


def test_install_write_failure_is_exit_1(home: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(self: Path, *a: Any, **k: Any) -> int:
        raise OSError("read-only file system")

    monkeypatch.setattr(Path, "write_text", fail)
    res = install_cli("--client", "cursor")
    assert res.exit_code == 1 and "read-only" in res.output


def test_config_path_unknown_client() -> None:
    with pytest.raises(cli_mcp.InstallError):
        cli_mcp.config_path("emacs", "project", Path("."), Path("."))
