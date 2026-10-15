"""E1.S1/E1.S2: CLI conventions, exit codes, groups and doctor."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from pharmaskills import _meta, doctor
from pharmaskills.cli import GROUPS, app
from pharmaskills.config import load_settings

runner = CliRunner()


def test_version_and_help() -> None:
    res = runner.invoke(app, ["--version"])
    assert res.exit_code == 0 and res.stdout.strip() == f"{_meta.NAME} {_meta.VERSION}"
    res = runner.invoke(app, ["--help"])
    assert res.exit_code == 0 and _meta.DISPLAY_NAME in res.stdout


def test_all_prd_command_groups_are_registered() -> None:
    res = runner.invoke(app, ["--help"])
    for group in [
        "sdtm",
        "ct",
        "define",
        "send",
        "adam",
        "docs",
        "stats",
        "chem",
        "cmc",
        "safety",
        "reg",
        "connectors",
        "mcp",
        "doctor",
    ]:
        assert group in res.stdout, group
    assert set(GROUPS) >= {
        "sdtm",
        "ct",
        "define",
        "send",
        "adam",
        "docs",
        "stats",
        "chem",
        "cmc",
        "safety",
        "reg",
        "connectors",
        "mcp",
    }


def test_doctor_json_contract() -> None:
    res = runner.invoke(app, ["doctor", "--json", "--no-network"])
    assert res.exit_code in (0, 2)
    payload = json.loads(res.stdout)
    names = {c["name"] for c in payload["data"]["checks"]}
    assert {_meta.NAME, "python", "cdisc-core", "ct-cache", "network", "agents"} <= names
    assert payload["exit_code"] == res.exit_code


def test_doctor_text_output() -> None:
    res = runner.invoke(app, ["doctor", "--no-network"])
    assert "doctor:" in res.stdout


def test_skills_list_json_empty_or_populated() -> None:
    res = runner.invoke(app, ["skills", "list", "--json"])
    assert res.exit_code == 0
    assert "skills" in json.loads(res.stdout)["data"]


def test_skills_lint_exit_code_2_on_violation(make_skill, monkeypatch: pytest.MonkeyPatch) -> None:  # type: ignore[no-untyped-def]
    folder = make_skill(cases=1)
    monkeypatch.chdir(folder.parents[1])
    res = runner.invoke(app, ["skills", "lint", "--json"])
    assert res.exit_code == 2
    assert json.loads(res.stdout)["data"]["count"] >= 1


def test_skills_lint_writes_report_and_passes(
    make_skill, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:  # type: ignore[no-untyped-def]
    folder = make_skill()
    monkeypatch.chdir(folder.parents[1])
    report = tmp_path / "lint.json"
    res = runner.invoke(app, ["skills", "lint", "--report", str(report)])
    assert res.exit_code == 0 and json.loads(report.read_text())["count"] == 0


def test_qa_dash_check_exit_codes(tmp_path: Path) -> None:
    (tmp_path / "a.md").write_text("fine - text\n")
    assert runner.invoke(app, ["qa", "dash-check", str(tmp_path)]).exit_code == 0
    (tmp_path / "b.md").write_text("bad \u2014 text\n", encoding="utf-8")
    res = runner.invoke(app, ["qa", "dash-check", str(tmp_path), "--json"])
    assert res.exit_code == 2 and json.loads(res.stdout)["data"]["hits"][0]["path"] == "b.md"


def test_qa_license_guard_exit_codes(tmp_path: Path) -> None:
    assert runner.invoke(app, ["qa", "license-guard", str(tmp_path)]).exit_code == 0
    (tmp_path / "whodrug_b3.csv").write_text("drug_record_number,x\n1,2\n")
    assert runner.invoke(app, ["qa", "license-guard", str(tmp_path)]).exit_code == 2


def test_eval_run_deterministic_and_bad_mode(
    make_skill, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:  # type: ignore[no-untyped-def]
    folder = make_skill()
    monkeypatch.chdir(folder.parents[1])
    res = runner.invoke(app, ["eval", "run", "--results-dir", str(tmp_path / "r")])
    assert res.exit_code == 0 and "toy-skill" in res.stdout
    bad = runner.invoke(app, ["eval", "run", "--mode", "weird"])
    assert bad.exit_code == 1


def test_unimplemented_group_stub_exits_1() -> None:
    from pharmaskills.cli import _stub

    sub = _stub("zzz", "help", "E9")
    res = runner.invoke(sub, ["status"])
    assert res.exit_code == 1 and "E9" in res.stdout


def test_doctor_checks_units(tmp_path: Path) -> None:
    assert doctor.check_python().status in {"ok", "fail"}
    settings = load_settings(env={}, overrides={"cache_dir": str(tmp_path)})
    assert doctor.check_ct_cache(settings).status == "warn"
    (tmp_path / "ct" / "2025-09-26").mkdir(parents=True)
    assert doctor.check_ct_cache(settings).status == "ok"
    (tmp_path / ".claude").mkdir()
    assert doctor.find_agents(tmp_path)["claude-code"] is True
    assert "doctor:" in doctor.summarize([doctor.DoctorCheck("x", "ok", "y")])
    assert "RED" in doctor.summarize([doctor.DoctorCheck("x", "fail", "y")])


def test_commands_that_write_a_report_also_write_a_sidecar_manifest(tmp_path: Path) -> None:
    case = tmp_path / "case.json"
    case.write_text(
        json.dumps(
            {
                "case_id": "C1",
                "reporter": {"qualification": "physician", "country": "US"},
                "patient": {"age": 40, "age_unit": "year", "sex": "male"},
                "products": [{"name": "X", "role": "suspect"}],
                "events": [{"verbatim": "headache"}],
            }
        )
    )
    out = tmp_path / "mc.json"
    res = runner.invoke(app, ["safety", "minimum-criteria", str(case), "--out", str(out), "--json"])
    assert res.exit_code == 0
    manifest = json.loads((tmp_path / "mc.manifest.json").read_text())
    assert manifest["command"].endswith("safety minimum-criteria")
    assert manifest["inputs"][0]["path"] == str(case) and len(manifest["inputs"][0]["sha256"]) == 64
    assert manifest["outputs"][0]["path"] == str(out)
    assert manifest["verification"][0]["passed"] is True


def test_bench_compare_flags_regressions(tmp_path: Path) -> None:
    prev = tmp_path / "prev.json"
    cur = tmp_path / "cur.json"
    prev.write_text(json.dumps({"studies": [{"study": "A", "spec_accuracy": 0.97, "errors": 0}]}))
    cur.write_text(json.dumps({"studies": [{"study": "A", "spec_accuracy": 0.97, "errors": 0}]}))
    assert runner.invoke(app, ["bench", "compare", str(prev), str(cur)]).exit_code == 0
    cur.write_text(json.dumps({"studies": [{"study": "A", "spec_accuracy": 0.90, "errors": 2}]}))
    res = runner.invoke(app, ["bench", "compare", str(prev), str(cur), "--json"])
    assert res.exit_code == 2
    assert len(json.loads(res.stdout)["data"]["regressions"]) == 2
    tolerant = runner.invoke(app, ["bench", "compare", str(prev), str(cur), "--tolerance", "0.1"])
    assert tolerant.exit_code == 2  # the error count still rose
    assert (
        runner.invoke(app, ["bench", "compare", str(prev), str(tmp_path / "nope.json")]).exit_code
        == 1
    )
