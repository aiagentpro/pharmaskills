"""Skill installer, uninstall, version check and doctor reporting (E6.S1)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from pharmaskills import _meta, doctor
from pharmaskills.cli import app
from pharmaskills.skilltools import installer
from pharmaskills.skilltools.registry import packaged_skills_dir, skills_dir

runner = CliRunner()


def make_source(tmp_path: Path) -> Path:
    src = tmp_path / "src"
    for sid in ("alpha-skill", "beta-skill"):
        d = src / sid
        (d / "references").mkdir(parents=True)
        (d / "evals" / "cases").mkdir(parents=True)
        (d / "examples").mkdir()
        (d / "SKILL.md").write_text(f"---\nname: {sid}\n---\nbody\n")
        (d / "references" / "ref.md").write_text("ref")
        (d / "evals" / "cases" / "c.json").write_text("{}")
        (d / "examples" / "e.md").write_text("example")
    return src


def test_agents_table_covers_five_agents_with_both_scopes() -> None:
    agents = installer.load_agents()
    assert set(agents) == {"claude-code", "codex", "cursor", "gemini-cli", "opencode"}
    assert agents["claude-code"] == {"project": ".claude/skills", "user": "~/.claude/skills"}
    assert agents["codex"]["project"] == ".agents/skills"
    assert all(set(v) == {"project", "user"} for v in agents.values())


def test_resolve_dest(tmp_path: Path) -> None:
    assert installer.resolve_dest("claude-code", cwd=tmp_path) == tmp_path / ".claude" / "skills"
    got = installer.resolve_dest("opencode", "user", home=tmp_path)
    assert got == tmp_path / ".config" / "opencode" / "skills"
    assert installer.resolve_dest("codex", dest=tmp_path / "x") == tmp_path / "x"
    with pytest.raises(installer.InstallError):
        installer.resolve_dest("nope")
    with pytest.raises(installer.InstallError):
        installer.resolve_dest("codex", "galaxy")


def test_install_excludes_evals_examples_and_is_idempotent(tmp_path: Path) -> None:
    src, dest = make_source(tmp_path), tmp_path / "out"
    first = installer.install_skills("claude-code", dest, None, source=src)
    assert [a.status for a in first.actions] == ["installed", "installed"]
    assert (dest / "alpha-skill" / "references" / "ref.md").is_file()
    assert not (dest / "alpha-skill" / "evals").exists()
    assert not (dest / "alpha-skill" / "examples").exists()
    second = installer.install_skills("claude-code", dest, None, source=src)
    assert [a.status for a in second.actions] == ["unchanged", "unchanged"]
    (src / "alpha-skill" / "SKILL.md").write_text("---\nname: alpha-skill\n---\nnew\n")
    third = installer.install_skills("claude-code", dest, ["alpha-skill"], source=src)
    assert [a.status for a in third.actions] == ["updated"]


def test_install_never_deletes_other_skills(tmp_path: Path) -> None:
    src, dest = make_source(tmp_path), tmp_path / "out"
    (dest / "someone-elses-skill").mkdir(parents=True)
    (dest / "someone-elses-skill" / "SKILL.md").write_text("keep")
    installer.install_skills("codex", dest, ["alpha-skill"], source=src)
    installer.install_skills("codex", dest, ["beta-skill"], source=src)
    assert (dest / "someone-elses-skill" / "SKILL.md").read_text() == "keep"
    marker = installer.read_marker(dest)
    assert marker is not None and marker["skills"] == ["alpha-skill", "beta-skill"]


def test_dry_run_writes_nothing(tmp_path: Path) -> None:
    src, dest = make_source(tmp_path), tmp_path / "out"
    rep = installer.install_skills("codex", dest, None, dry_run=True, source=src)
    assert rep.dry_run and len(rep.actions) == 2
    assert not dest.exists()


def test_unknown_or_unsafe_skill_rejected(tmp_path: Path) -> None:
    src = make_source(tmp_path)
    for bad in ("nope", "../etc", "alpha-skill/../x"):
        with pytest.raises(installer.InstallError):
            installer.install_skills("codex", tmp_path / "o", [bad], source=src)


def test_marker_uses_source_date_epoch(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SOURCE_DATE_EPOCH", "86400")
    src, dest = make_source(tmp_path), tmp_path / "out"
    installer.install_skills("codex", dest, ["alpha-skill"], source=src)
    marker = json.loads((dest / installer.MARKER).read_text())
    assert marker == {
        "installed_at": "1970-01-02T00:00:00Z",
        "pharmaskills": _meta.VERSION,
        "skills": ["alpha-skill"],
    }


def test_marker_without_epoch_and_corrupt_marker(tmp_path: Path) -> None:
    dest = tmp_path / "out"
    dest.mkdir()
    (dest / installer.MARKER).write_text("not json")
    assert installer.read_marker(dest) is None
    (dest / installer.MARKER).write_text("[1]")
    assert installer.read_marker(dest) is None
    installer.install_skills("codex", dest, ["alpha-skill"], source=make_source(tmp_path))
    marker = installer.read_marker(dest)
    assert marker is not None and marker["installed_at"].endswith("Z")


def test_uninstall(tmp_path: Path) -> None:
    src, dest = make_source(tmp_path), tmp_path / "out"
    installer.install_skills("codex", dest, None, source=src)
    dry = installer.uninstall_skills("codex", dest, ["alpha-skill"], dry_run=True)
    assert dry.actions[0].status == "removed" and (dest / "alpha-skill").exists()
    rep = installer.uninstall_skills("codex", dest, ["alpha-skill", "ghost"])
    assert {a.skill: a.status for a in rep.actions} == {
        "alpha-skill": "removed",
        "ghost": "missing",
    }
    assert not (dest / "alpha-skill").exists() and (dest / "beta-skill").exists()
    marker = installer.read_marker(dest)
    assert marker is not None and marker["skills"] == ["beta-skill"]
    installer.uninstall_skills("codex", dest)
    assert not (dest / installer.MARKER).exists()
    with pytest.raises(installer.InstallError):
        installer.uninstall_skills("codex", dest, ["../x"])


def test_parse_version_and_check() -> None:
    assert installer.parse_version("v0.5.0") == (0, 5, 0)
    assert installer.parse_version("1.2.3rc1") == (1, 2, 3)
    assert installer.parse_version("x") == ()
    ok, required, _ = installer.check_skill_version("sdtm-mapper", "0.5.0")
    assert ok and required
    ok, required, installed = installer.check_skill_version("sdtm-mapper", "0.1.0")
    assert not ok and installed == "0.1.0"
    assert installer.check_skill_version("sdtm-mapper", "0.2")[0]
    with pytest.raises(installer.InstallError):
        installer.check_skill_version("no-such-skill")


def test_cli_install_uninstall_check(tmp_path: Path) -> None:
    dest = tmp_path / "skills"
    res = runner.invoke(
        app,
        [
            "skills",
            "install",
            "--agent",
            "claude-code",
            "--dest",
            str(dest),
            "--skill",
            "sdtm-mapper",
            "--json",
        ],
    )
    assert res.exit_code == 0, res.output
    assert json.loads(res.output)["data"]["actions"][0]["skill"] == "sdtm-mapper"
    assert sorted(p.name for p in dest.iterdir() if p.is_dir()) == ["sdtm-mapper"]
    assert not (dest / "sdtm-mapper" / "evals").exists()
    text = runner.invoke(
        app,
        [
            "skills",
            "install",
            "--agent",
            "codex",
            "--dest",
            str(dest),
            "--skill",
            "sdtm-mapper",
            "--dry-run",
        ],
    )
    assert "would" in text.output and "unchanged" in text.output
    bad = runner.invoke(app, ["skills", "install", "--agent", "vim", "--skill", "x"])
    assert bad.exit_code == 2
    out = runner.invoke(app, ["skills", "uninstall", "--agent", "codex", "--dest", str(dest)])
    assert out.exit_code == 0 and not (dest / "sdtm-mapper").exists()
    ok = runner.invoke(app, ["skills", "check-version", "sdtm-mapper"])
    assert ok.exit_code == 0
    unknown = runner.invoke(app, ["skills", "check-version", "nope"])
    assert unknown.exit_code == 1


def test_cli_check_version_too_old(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(installer, "check_skill_version", lambda sid: (False, "0.2.0", "0.1.0"))
    res = runner.invoke(app, ["skills", "check-version", "sdtm-mapper", "--json"])
    assert res.exit_code == 2
    assert json.loads(res.output)["data"]["installed"] == "0.1.0"
    plain = runner.invoke(app, ["skills", "check-version", "sdtm-mapper"])
    assert "needs pharmaskills >= 0.2.0" in plain.output


def test_doctor_reports_installed_skills(tmp_path: Path) -> None:
    cwd, home = tmp_path / "proj", tmp_path / "home"
    cwd.mkdir()
    home.mkdir()
    assert doctor.check_skill_folders(cwd, home).status == "warn"
    installer.install_skills(
        "claude-code", cwd / ".claude" / "skills", ["alpha-skill"], source=make_source(tmp_path)
    )
    chk = doctor.check_skill_folders(cwd, home)
    assert chk.status == "ok"
    assert "claude-code[project]" in chk.detail and "1 skills" in chk.detail


def test_skills_dir_prefers_checkout_then_wheel_fallback(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert skills_dir().name == "skills"
    monkeypatch.chdir(tmp_path)
    fake = tmp_path / "pkg" / "_skills"
    fake.mkdir(parents=True)
    from pharmaskills.skilltools import registry

    monkeypatch.setattr(registry, "packaged_skills_dir", lambda: fake)
    assert skills_dir() == fake
    assert packaged_skills_dir().name == "_skills"
