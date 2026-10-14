"""E5.S3: CAPA field checks, Part 11 and Annex 11 checklist, rubrics."""

from __future__ import annotations

import csv
import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from pharmaskills.cli_quality import app
from pharmaskills.evalharness.rubric import load_rubric
from pharmaskills.quality import capa, part11
from pharmaskills.quality.capa import QualityInputError, check_capa

runner = CliRunner()
REPO = Path(__file__).resolve().parents[2]
RUBRICS = REPO / "tests" / "evals" / "rubrics"

GOOD_MD = """# Deviation DEV-001

## Timeline

- 2026-01-05 08:00 event noted by operator

## Root cause analysis

Method: 5 whys, supported by an Ishikawa diagram.

## Product impact assessment

Batch PSK-B1 is on hold; impact on other batches is [DATA NEEDED: batch genealogy].
"""
GOOD_CSV = (
    "capa_id,action,type,owner,due_date,effectiveness_check\n"
    "CAPA-1,Revise SOP,corrective,[OWNER: QA lead],2026-03-01,Audit 10 batch records in 90 days\n"
)


def write(tmp: Path, md: str = GOOD_MD, rows: str = GOOD_CSV) -> tuple[Path, Path]:
    a, b = tmp / "investigation.md", tmp / "capa.csv"
    a.write_text(md)
    b.write_text(rows)
    return a, b


def test_good_investigation_passes(tmp_path: Path) -> None:
    rep = check_capa(*write(tmp_path))
    assert rep.ok and rep.capa_rows == 1
    assert rep.methods_found == ["5 whys", "ishikawa"]
    assert any("placeholder" in w for w in rep.warnings)


def test_missing_method_impact_timeline(tmp_path: Path) -> None:
    rep = check_capa(*write(tmp_path, md="# Deviation\n\nSomething happened.\n"))
    assert not rep.ok
    text = " ".join(rep.errors)
    assert "root-cause method" in text and "product impact" in text and "timeline" in text


def test_empty_section_does_not_count(tmp_path: Path) -> None:
    md = "## Timeline\n\n## Product impact\n\n## Method\n\n5 whys\n"
    rep = check_capa(*write(tmp_path, md=md))
    assert not rep.timeline and not rep.product_impact and rep.methods_found == ["5 whys"]


def test_other_method_names_are_recognised() -> None:
    assert capa.find_methods("We built a fault tree and an FMEA") == ["fault tree", "fmea"]
    assert capa.find_methods("fishbone and five whys") == ["5 whys", "ishikawa"]


def test_capa_row_field_errors(tmp_path: Path) -> None:
    rows = (
        "capa_id,action,type,owner,due_date,effectiveness_check\n"
        "C1,Do thing,corrective,,2026-03-01,check\n"
        "C2,Do other,preventive,QA,31/03/2026,check\n"
        "C3,[DATA NEEDED: action],preventive,QA,2026-13-40,\n"
        "C4,Act,corrective,QA,[DATA NEEDED: date],check\n"
    )
    rep = check_capa(*write(tmp_path, rows=rows))
    joined = "\n".join(rep.errors)
    assert "C1: owner is empty" in joined
    assert "C2: due_date" in joined
    assert "C3: action is only a placeholder" in joined
    assert "C3: effectiveness_check is empty" in joined
    assert "C3: due_date" in joined
    assert not any(e.startswith("C4") for e in rep.errors)
    assert any("C4" in w for w in rep.warnings)


def test_missing_columns_and_no_rows(tmp_path: Path) -> None:
    rep = check_capa(*write(tmp_path, rows="capa_id,action\nC1,x\n"))
    assert any("missing column" in e for e in rep.errors)
    rep = check_capa(*write(tmp_path, rows="capa_id,action,owner,due_date,effectiveness_check\n"))
    assert any("no CAPA rows" in e for e in rep.errors)


def test_unreadable_inputs(tmp_path: Path) -> None:
    a, _ = write(tmp_path)
    with pytest.raises(QualityInputError):
        check_capa(tmp_path / "nope.md", a)
    with pytest.raises(QualityInputError):
        check_capa(a, tmp_path / "nope.csv")


def test_checklist_scales_with_impact_and_type() -> None:
    high = part11.build_checklist("ai-agent", "high")
    low = part11.build_checklist("ai-agent", "low")
    none = part11.build_checklist("ai-agent", "none")
    assert len(high) > len(low) >= len(none)
    topics = {r["topic"] for r in high}
    assert {"audit_trail", "electronic_signature", "model_version_control"} <= topics
    assert {"data_governance", "performance_monitoring", "human_oversight"} <= topics
    assert all(r["rigour"] == part11.NON_GXP_RIGOUR for r in none)
    assert all("lower rigour" not in r["rigour"] for r in high)
    standalone = part11.build_checklist("standalone", "high")
    assert "model_version_control" not in {r["topic"] for r in standalone}
    saas = {r["id"] for r in part11.build_checklist("saas", "medium")}
    assert "SAAS-1" in saas and "STAND-1" not in saas
    cites = {r["citation"] for r in high}
    for c in ("11.10(a)", "11.10(k)", "11.50", "11.70", "11.100", "11.200", "11.300"):
        assert c in cites


def test_checklist_validation_errors() -> None:
    with pytest.raises(QualityInputError):
        part11.build_checklist("mainframe", "high")
    with pytest.raises(QualityInputError):
        part11.build_checklist("saas", "extreme")


def test_load_requirements_errors(tmp_path: Path) -> None:
    bad = tmp_path / "t.yaml"
    bad.write_text("other: 1\n")
    with pytest.raises(QualityInputError):
        part11.load_requirements(bad)
    with pytest.raises(QualityInputError):
        part11.load_requirements(tmp_path / "missing.yaml")


def _complete(rows: list[dict[str, str]], status: str = "met") -> str:
    for r in rows:
        r["status"] = status
    return part11.render_csv(rows)


def test_check_checklist_pass_and_fail(tmp_path: Path) -> None:
    rows = part11.build_checklist("saas", "high")
    good = tmp_path / "good.csv"
    good.write_text(_complete(rows))
    assert part11.check_checklist(good).ok
    blank = tmp_path / "blank.csv"
    blank.write_text(part11.render_csv(part11.build_checklist("saas", "high")))
    rep = part11.check_checklist(blank)
    assert not rep.ok and any("no status" in e for e in rep.errors)
    only_audit = [
        r for r in part11.build_checklist("saas", "high") if r["topic"] != "electronic_signature"
    ]
    p = tmp_path / "noesig.csv"
    p.write_text(_complete(only_audit))
    rep = part11.check_checklist(p)
    assert any("electronic_signature items" in e for e in rep.errors)


def test_check_checklist_statuses_and_gaps(tmp_path: Path) -> None:
    rows = part11.build_checklist("standalone", "medium")
    for r in rows:
        r["status"] = "met"
    first = next(r for r in rows if r["topic"] == "audit_trail")
    first["status"] = "partial"
    sig = [r for r in rows if r["topic"] == "electronic_signature"]
    sig[0]["status"] = "bogus"
    sig[1]["status"] = "not-applicable"
    p = tmp_path / "c.csv"
    p.write_text(part11.render_csv(rows))
    rep = part11.check_checklist(p)
    assert not rep.ok
    assert any("bogus" in e for e in rep.errors)
    assert any("justification" in e for e in rep.errors)
    assert rep.open_gaps and rep.topic_counts["audit_trail"] >= 2


def test_check_checklist_bad_files(tmp_path: Path) -> None:
    p = tmp_path / "x.csv"
    p.write_text("a,b\n1,2\n")
    assert any("missing column" in e for e in part11.check_checklist(p).errors)
    with pytest.raises(QualityInputError):
        part11.check_checklist(tmp_path / "none.csv")


def test_cli_check_capa(tmp_path: Path) -> None:
    a, b = write(tmp_path)
    out = tmp_path / "r.json"
    res = runner.invoke(app, ["check-capa", str(a), str(b), "--out", str(out), "--json"])
    assert res.exit_code == 0
    assert json.loads(out.read_text())["ok"] is True
    a.write_text("# nothing\n")
    res = runner.invoke(app, ["check-capa", str(a), str(b), "--out", str(out)])
    assert res.exit_code == 2 and "FAIL" in res.output
    res = runner.invoke(app, ["check-capa", str(tmp_path / "no.md"), str(b)])
    assert res.exit_code == 1


def test_cli_generate_and_check(tmp_path: Path) -> None:
    out = tmp_path / "cl.csv"
    args = ["part11-checklist", "--system-type", "ai-agent", "--gxp-impact", "none"]
    res = runner.invoke(app, [*args, "--out", str(out)])
    assert res.exit_code == 0 and "not GxP: lower rigour" in res.output
    with out.open() as fh:
        rows = list(csv.DictReader(fh))
    assert rows and all(r["rigour"] == "not GxP: lower rigour" for r in rows)
    res = runner.invoke(app, ["part11-checklist", "--check", str(out)])
    assert res.exit_code == 2
    rep = tmp_path / "rep.json"
    done = tmp_path / "done.csv"
    done.write_text(_complete(part11.build_checklist("ai-agent", "none"), "gap"))
    res = runner.invoke(
        app, ["part11-checklist", "--check", str(done), "--out", str(rep), "--json"]
    )
    assert res.exit_code == 0
    assert json.loads(rep.read_text())["open_gaps"]
    res = runner.invoke(app, ["part11-checklist", "--check", str(tmp_path / "none.csv")])
    assert res.exit_code == 1


def test_cli_generate_errors(tmp_path: Path) -> None:
    assert runner.invoke(app, ["part11-checklist"]).exit_code == 1
    bad = ["part11-checklist", "--system-type", "x", "--gxp-impact", "high"]
    assert runner.invoke(app, bad).exit_code == 1
    res = runner.invoke(
        app,
        [
            "part11-checklist",
            "--system-type",
            "saas",
            "--gxp-impact",
            "high",
            "--json",
            "--out",
            str(tmp_path / "o.csv"),
        ],
    )
    assert res.exit_code == 0 and json.loads(res.output)["data"]["rows"] > 20


@pytest.mark.parametrize(
    "name", ["medical_writing", "regulatory_writing", "safety_assessment", "protocol_quality"]
)
def test_rubrics_validate(name: str) -> None:
    rub = load_rubric(RUBRICS / f"{name}.yaml")
    assert 4 <= len(rub.criteria) <= 6
    for c in rub.criteria:
        assert {1, 5} <= set(c.anchors) and c.description
