"""``pharmaskills setup``: one-command install of tool, skills and MCP registration."""

from __future__ import annotations

import json
import subprocess
from collections.abc import Sequence
from pathlib import Path

import pytest
from typer.testing import CliRunner

from pharmaskills import setup_cmd
from pharmaskills._meta import NAME, VERSION
from pharmaskills.cli import app

runner = CliRunner()


class FakeRunner:
    """Records commands and replays canned ``uv tool list`` output."""

    def __init__(self, listed: str = "", install_rc: int = 0, stderr: str = "") -> None:
        self.listed, self.install_rc, self.stderr = listed, install_rc, stderr
        self.calls: list[list[str]] = []

    def __call__(self, cmd: Sequence[str]) -> subprocess.CompletedProcess[str]:
        self.calls.append(list(cmd))
        if list(cmd)[1:3] == ["tool", "list"]:
            return subprocess.CompletedProcess(list(cmd), 0, self.listed, "")
        return subprocess.CompletedProcess(list(cmd), self.install_rc, "", self.stderr)


def which_only(*names: str):  # type: ignore[no-untyped-def]
    return lambda name: f"/bin/{name}" if name in names else None


@pytest.fixture
def home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    h = tmp_path / "home"
    h.mkdir()
    monkeypatch.setenv("HOME", str(h))
    monkeypatch.setenv("USERPROFILE", str(h))
    monkeypatch.chdir(tmp_path)
    return h


def test_persist_tool_skips_when_pinned_version_already_installed() -> None:
    fake = FakeRunner(listed=f"{NAME} v{VERSION}\n- {NAME}\n")
    step = setup_cmd.persist_tool(False, fake, which_only("uv"))
    assert step.status == "ok"
    assert all(c[1:3] != ["tool", "install"] for c in fake.calls)


def test_persist_tool_installs_pinned_version_with_uv() -> None:
    fake = FakeRunner(listed="other v1.0\n")
    step = setup_cmd.persist_tool(False, fake, which_only("uv", "pipx"))
    assert step.status == "ok"
    assert fake.calls[-1] == ["/bin/uv", "tool", "install", "--force", f"{NAME}=={VERSION}"]


def test_persist_tool_falls_back_to_pipx() -> None:
    fake = FakeRunner()
    step = setup_cmd.persist_tool(False, fake, which_only("pipx"))
    assert step.status == "ok"
    assert fake.calls == [["/bin/pipx", "install", "--force", f"{NAME}=={VERSION}"]]


def test_persist_tool_reports_missing_runner_with_install_hint() -> None:
    step = setup_cmd.persist_tool(False, FakeRunner(), which_only())
    assert step.status == "fail"
    assert "astral.sh/uv/install.sh" in step.detail


def test_persist_tool_reports_install_failure() -> None:
    fake = FakeRunner(install_rc=1, stderr="no matching distribution\n")
    step = setup_cmd.persist_tool(False, fake, which_only("uv"))
    assert step.status == "fail"
    assert "no matching distribution" in step.detail


def test_persist_tool_dry_run_does_not_install() -> None:
    fake = FakeRunner()
    step = setup_cmd.persist_tool(True, fake, which_only("uv"))
    assert step.status == "ok" and step.detail.startswith("would run")
    assert all(c[1:3] != ["tool", "install"] for c in fake.calls)


def test_detect_agents_uses_config_folders(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("shutil.which", lambda _name: None)
    (tmp_path / ".claude").mkdir()
    (tmp_path / ".codex").mkdir()
    assert setup_cmd.detect_agents(tmp_path) == ["claude-code", "codex"]


def test_setup_installs_skills_and_mcp_and_is_idempotent(home: Path) -> None:
    args = ["setup", "--agent", "claude-code", "--no-tool", "--json"]
    first = runner.invoke(app, args)
    assert first.exit_code == 0, first.output
    doc = json.loads(first.output)
    data = doc["data"]
    assert doc["ok"] and data["agents"] == ["claude-code"] and data["scope"] == "user"
    assert {s["name"] for s in data["steps"]} >= {"tool", "skills[claude-code]", "mcp[claude-code]"}
    skills = home / ".claude" / "skills"
    assert (skills / "sdtm-mapper" / "SKILL.md").is_file()
    assert not (skills / "sdtm-mapper" / "evals").exists()
    config = json.loads((home / ".claude.json").read_text())
    assert config["mcpServers"][NAME]["command"] == NAME
    again = runner.invoke(app, ["setup", "--agent", "claude-code", "--no-tool"])
    assert again.exit_code == 0
    assert "already up to date" in again.output
    assert " installed" not in again.output


def test_setup_preserves_existing_client_config(home: Path) -> None:
    (home / ".claude.json").write_text(json.dumps({"theme": "dark", "mcpServers": {"x": {}}}))
    result = runner.invoke(app, ["setup", "--agent", "claude-code", "--no-tool"])
    assert result.exit_code == 0, result.output
    config = json.loads((home / ".claude.json").read_text())
    assert config["theme"] == "dark" and "x" in config["mcpServers"]
    assert NAME in config["mcpServers"]


def test_setup_dry_run_writes_nothing(home: Path) -> None:
    result = runner.invoke(app, ["setup", "--agent", "codex", "--no-tool", "--dry-run"])
    assert result.exit_code == 0, result.output
    assert "dry run" in result.output
    assert not (home / ".agents").exists()
    assert not (home / ".codex").exists()


def test_setup_no_mcp_skips_registration(home: Path) -> None:
    result = runner.invoke(app, ["setup", "--agent", "claude-code", "--no-tool", "--no-mcp"])
    assert result.exit_code == 0, result.output
    assert (home / ".claude" / "skills").is_dir()
    assert not (home / ".claude.json").exists()


def test_setup_rejects_unknown_agent_and_scope(home: Path) -> None:
    assert runner.invoke(app, ["setup", "--agent", "vim"]).exit_code == 2
    assert runner.invoke(app, ["setup", "--agent", "codex", "--scope", "galaxy"]).exit_code == 2


def test_setup_without_agents_found_asks_for_agent(
    home: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(setup_cmd, "detect_agents", lambda home=None: [])
    result = runner.invoke(app, ["setup", "--no-tool"])
    assert result.exit_code == 2
    assert "--agent" in result.output


def test_setup_fails_visibly_when_tool_install_cannot_run(
    home: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("shutil.which", lambda _name: None)
    result = runner.invoke(app, ["setup", "--agent", "claude-code"])
    assert result.exit_code == 2
    assert "FAIL tool" in result.output
    assert "incomplete" in result.output
    assert (home / ".claude" / "skills" / "sdtm-mapper").is_dir()
