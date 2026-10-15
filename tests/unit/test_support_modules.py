"""Coverage for supporting modules: interfaces, logging, runners with a fake claude CLI, doctor."""

from __future__ import annotations

import json
import logging
import stat
import sys
from pathlib import Path

import httpx
import pytest
import yaml

from pharmaskills import doctor
from pharmaskills.connectors.base import Connector, ConnectorResult
from pharmaskills.docs.reader import (
    UnsupportedDocument,
    docx_table_header_rows,
    extract_headings,
    read_text,
)
from pharmaskills.evalharness.rubric import ClaudeCodeJudge, Rubric
from pharmaskills.evalharness.runner import ClaudeCodeRunner
from pharmaskills.skilltools.frontmatter import FrontmatterError, parse_skill_text
from pharmaskills.skilltools.registry import find_repo_root, load_registry
from pharmaskills.util import log
from pharmaskills.util.output import Exit, Result, emit, truncate_summary, write_json_report
from pharmaskills.validators import ValidationIssue, ValidationReport, Validator


def _fake_cli(tmp_path: Path, stdout: str) -> str:
    script = tmp_path / "fakeclaude"
    script.write_text(f"#!/bin/sh\ncat <<'EOF'\n{stdout}\nEOF\n")
    script.chmod(script.stat().st_mode | stat.S_IEXEC)
    return str(script)


def test_connector_protocol_and_result() -> None:
    class Dummy:
        name = "dummy"

        def search(self, query: str, **params: object) -> ConnectorResult:
            return ConnectorResult(data=[query], source_url="https://example.org")

        def fetch(self, identifier: str, **params: object) -> ConnectorResult:
            return ConnectorResult(data=identifier, source_url="https://example.org/1", cached=True)

    d = Dummy()
    assert isinstance(d, Connector)
    res = d.search("x")
    assert res.source_url.startswith("https://") and res.retrieved_at and not res.cached
    assert d.fetch("1").cached


def test_validation_report_counts() -> None:
    rep = ValidationReport(
        engine="native",
        issues=[
            ValidationIssue(rule="R1", severity="error", count=2),
            ValidationIssue(rule="R2", severity="warning", count=3),
        ],
    )
    assert rep.errors == 2 and rep.warnings == 3 and not rep.passed
    assert rep.to_dict()["engine"] == "native"

    class V:
        id = "v"
        applies_to = {"sdtm"}

        def validate(self, target: Path, options: dict[str, object]) -> ValidationReport:
            return ValidationReport(engine="v")

    assert isinstance(V(), Validator)


def test_logger_levels_and_describe() -> None:
    lg = log.get_logger("unit")
    log.set_verbosity(0)
    assert logging.getLogger("pharmaskills").level == logging.WARNING
    log.set_verbosity(1)
    assert logging.getLogger("pharmaskills").level == logging.INFO
    log.set_verbosity(2)
    assert logging.getLogger("pharmaskills").level == logging.DEBUG
    assert lg.name == "pharmaskills.unit"
    assert log.describe_frame("dm.csv", 120, 14) == "dm.csv: 120 rows x 14 columns"
    log.set_verbosity(0)


def test_output_helpers(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert truncate_summary("a" * 10) == "a" * 10
    assert "truncated" in truncate_summary("a" * 10000)
    path = write_json_report(tmp_path / "r" / "x.json", {"b": 1, "a": 2})
    assert json.loads(Path(path).read_text()) == {"a": 2, "b": 1}
    import typer

    with pytest.raises(typer.Exit) as exc:
        emit(
            Result(ok=False, summary="bad", report_path="r.json", exit_code=Exit.VALIDATION), False
        )
    assert exc.value.exit_code == 2
    assert "report: r.json" in capsys.readouterr().out


def test_frontmatter_errors() -> None:
    with pytest.raises(FrontmatterError):
        parse_skill_text("---\n: : bad\n  - [\n---\nbody")
    with pytest.raises(FrontmatterError):
        parse_skill_text("---\n- a\n- b\n---\nbody")
    doc = parse_skill_text("---\nname: a\n---\n## One\ntext\n## Two\n")
    assert doc.headings == ["One", "Two"] and doc.body_lines == 3


def test_registry_ignores_broken_and_finds_root(make_skill, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    good = make_skill("good-skill")
    broken = good.parent / "broken-skill"
    broken.mkdir()
    (broken / "SKILL.md").write_text("no frontmatter")
    (good.parent / ".hidden").mkdir()
    (good.parent / "empty-dir").mkdir()
    root = good.parents[1]
    assert [s.id for s in load_registry(root)] == ["good-skill"]
    assert find_repo_root(good) == root
    assert load_registry(tmp_path / "nowhere") == []


def test_docx_headings_text_and_table_headers(tmp_path: Path) -> None:
    from docx import Document
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn

    d = Document()
    d.add_heading("Title", level=0)
    d.add_heading("1 Intro", level=1)
    t = d.add_table(rows=2, cols=2)
    t.rows[0].cells[0].text = "h"
    tr_pr = t.rows[0]._tr.get_or_add_trPr()
    tr_pr.append(OxmlElement("w:tblHeader"))
    assert tr_pr.find(qn("w:tblHeader")) is not None
    t2 = d.add_table(rows=1, cols=1)
    t2.rows[0].cells[0].text = "no header flag"
    path = tmp_path / "x.docx"
    d.save(str(path))
    assert extract_headings(path) == ["Title", "1 Intro"]
    assert "h | " in read_text(path)
    assert docx_table_header_rows(path) == [True, False]


def test_reader_rejects_binary(tmp_path: Path) -> None:
    p = tmp_path / "x.bin"
    p.write_bytes(b"\x00\x01")
    with pytest.raises(UnsupportedDocument):
        read_text(p)


@pytest.mark.skipif(sys.platform == "win32", reason="fake executable is a POSIX shell script")
def test_judge_parses_and_reports_failures(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    rubric = Rubric.model_validate(
        {
            "id": "r",
            "criteria": [
                {"id": str(i), "description": "d", "anchors": {1: "a", 5: "b"}} for i in range(4)
            ],
        }
    )
    good = _fake_cli(tmp_path, json.dumps({"score": 4.25, "rationale": "solid"}))
    res = ClaudeCodeJudge(model="m", binary=good).score(rubric, "text")
    assert res.score == 4.25 and res.rationale == "solid"
    bad_dir = tmp_path / "bad"
    bad_dir.mkdir()
    bad = _fake_cli(bad_dir, "not json at all")
    with pytest.raises(RuntimeError, match="unparsable"):
        ClaudeCodeJudge(binary=bad).score(rubric, "text")
    with pytest.raises(RuntimeError, match="not found"):
        ClaudeCodeJudge(binary="definitely-not-a-binary-xyz").score(rubric, "t")


@pytest.mark.skipif(sys.platform == "win32", reason="fake executable is a POSIX shell script")
def test_claude_code_runner_parses_json_and_installs_skill(tmp_path: Path) -> None:
    skill = tmp_path / "skill-x"
    (skill / "evals").mkdir(parents=True)
    (skill / "SKILL.md").write_text("---\nname: skill-x\n---\n")
    (skill / "evals" / "secret.yaml").write_text("x: 1")
    ws = tmp_path / "ws"
    ws.mkdir()
    exe = _fake_cli(tmp_path, json.dumps({"result": "ok", "total_cost_usd": 0.5}))
    run = ClaudeCodeRunner(model="m", binary=exe).run("prompt", ws, skill)
    assert run.text == "ok" and run.cost_usd == 0.5
    assert (ws / ".claude" / "skills" / "skill-x" / "SKILL.md").is_file()
    assert not (ws / ".claude" / "skills" / "skill-x" / "evals").exists()
    with pytest.raises(RuntimeError, match="claude CLI"):
        ClaudeCodeRunner(binary="nope-xyz").run("p", ws, skill)


def test_doctor_network_probe(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(httpx, "get", lambda *a, **k: httpx.Response(200))
    assert doctor.check_network().status == "ok"

    def boom(*a: object, **k: object) -> httpx.Response:
        raise httpx.ConnectError("offline")

    monkeypatch.setattr(httpx, "get", boom)
    assert doctor.check_network().status == "warn"


def test_doctor_agents_and_core_variants(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(doctor.shutil, "which", lambda b: None)
    assert doctor.check_agents(tmp_path).status == "warn"
    from importlib import metadata

    def missing(name: str) -> str:
        raise metadata.PackageNotFoundError(name)

    monkeypatch.setattr(doctor.metadata, "version", missing)
    monkeypatch.setattr(doctor.sys, "version_info", (3, 13, 0, "final", 0))
    assert doctor.check_core().status == "warn"
    monkeypatch.setattr(doctor.sys, "version_info", (3, 12, 0, "final", 0))
    assert doctor.check_core().status == "fail"
    monkeypatch.setattr(doctor.sys, "version_info", (3, 9, 0, "final", 0))
    assert doctor.check_python().status == "fail"


def test_run_doctor_without_network(tmp_path: Path) -> None:
    from pharmaskills.config import load_settings

    settings = load_settings(env={}, overrides={"cache_dir": str(tmp_path)})
    checks = doctor.run_doctor(settings, network=False)
    assert any(c.name == "network" and "skipped" in c.detail for c in checks)
    assert doctor.as_dicts(checks)[0]["status"] == "ok"


def test_yaml_roundtrip_of_registry_fields(make_skill) -> None:  # type: ignore[no-untyped-def]
    folder = make_skill("round-trip")
    data = yaml.safe_load((folder / "SKILL.md").read_text().split("---")[1])
    assert data["metadata"]["tier"] == 1
