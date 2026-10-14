"""Tests for E5.S1 tools: required studies, risk register, TLF shells and skill routing."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from docx import Document
from typer.testing import CliRunner

from pharmaskills.cli import app as main_app
from pharmaskills.cli_protocol import app as protocol_app
from pharmaskills.cli_reg import app as reg_app
from pharmaskills.protocol.risk import RiskInputError, check_risk_register
from pharmaskills.protocol.tlfshells import (
    TlfInputError,
    check_tlf_shells,
    read_index,
    sap_analyses,
)
from pharmaskills.reg.required import (
    RequiredStudiesError,
    load_table,
    repeat_dose_duration,
    required_studies,
)
from pharmaskills.standards import load_standard

runner = CliRunner()

HEADER = "risk_id,ctq_factor,description,likelihood,impact,detectability,mitigation,kri,qtl"
HEADER += ",primary_endpoint,owner\n"
GOOD_ROW = (
    "R01,Primary data,Missing,high,high,medium,Reminders,Missing rate,Above 15 percent,yes,Lead\n"
)


def _ids(report: dict[str, object]) -> list[str]:
    studies = report["studies"]
    assert isinstance(studies, list)
    return [s["id"] for s in studies]


# ----------------------------------------------------------------- required studies


def test_small_molecule_fih_has_two_species_repeat_dose() -> None:
    rep = required_studies("small-molecule", "first-in-human", 4)
    assert "repeat-dose-tox" in _ids(rep)
    assert "2 species" in rep["species_rule"]
    assert rep["repeat_dose"]["rodent_weeks"] == 4
    assert "repro-efd" not in _ids(rep)


def test_stage_is_cumulative_and_marketing_adds_ppnd() -> None:
    p2 = _ids(required_studies("small-molecule", "phase2"))
    p3 = _ids(required_studies("small-molecule", "phase3"))
    mk = _ids(required_studies("small-molecule", "marketing"))
    assert set(p2) < set(p3) < set(mk)
    assert "genotox-complete" in p2
    assert "repro-efd" in p3 and "repro-ppnd" in mk


def test_biologic_cites_s6r1_and_has_no_genotox() -> None:
    rep = required_studies("biologic", "first-in-human", 8)
    assert "S6(R1)" in rep["repeat_dose"]["citation"]
    assert not any(i.startswith("genotox") for i in _ids(rep))
    assert "tissue-cross-reactivity" in _ids(rep)


def test_oncology_relaxations_move_repro_to_marketing() -> None:
    fih = _ids(required_studies("oncology", "first-in-human", 12))
    mk = _ids(required_studies("oncology", "marketing", 12))
    assert "repro-efd-oncology" not in fih
    assert "repro-efd-oncology" in mk
    assert "genotox-oncology-mkt" in mk
    assert required_studies("oncology", "marketing")["uncertain_cells"]


@pytest.mark.parametrize(
    ("weeks", "rodent", "non_rodent"),
    [(1, 2, 2), (2, 2, 2), (13, 13, 13), (26, 26, 26), (52, 26, 39)],
)
def test_repeat_dose_duration_rule(weeks: float, rodent: float, non_rodent: float) -> None:
    rule = repeat_dose_duration("small-molecule", weeks, load_table())
    assert (rule["rodent_weeks"], rule["nonrodent_weeks"]) == (rodent, non_rodent)


def test_oncology_duration_follows_schedule() -> None:
    rule = repeat_dose_duration("oncology", 52, load_table())
    assert rule["rodent_weeks"] == 13 and rule["uncertain"] is True


@pytest.mark.parametrize(
    ("modality", "stage", "weeks"),
    [("peptide", "phase2", None), ("biologic", "post-approval", None), ("biologic", "phase2", 0)],
)
def test_required_studies_rejects_bad_input(modality: str, stage: str, weeks: float | None) -> None:
    with pytest.raises(RequiredStudiesError):
        required_studies(modality, stage, weeks)


def test_reg_cli_required_studies(tmp_path: Path) -> None:
    out = tmp_path / "r.json"
    res = runner.invoke(
        reg_app,
        [
            "required-studies",
            "--modality",
            "small-molecule",
            "--stage",
            "first-in-human",
            "--duration-weeks",
            "4",
            "--out",
            str(out),
        ],
    )
    assert res.exit_code == 0
    assert json.loads(out.read_text())["repeat_dose"]["nonrodent_weeks"] == 4
    res = runner.invoke(
        reg_app, ["required-studies", "--modality", "oncology", "--stage", "marketing", "--json"]
    )
    assert res.exit_code == 0 and json.loads(res.stdout)["ok"] is True
    res = runner.invoke(
        reg_app, ["required-studies", "--modality", "small-molecule", "--stage", "nope"]
    )
    assert res.exit_code == 2


# ----------------------------------------------------------------- risk register


def _write(tmp_path: Path, text: str, name: str = "r.csv") -> Path:
    p = tmp_path / name
    p.write_text(text)
    return p


def test_risk_register_passes(tmp_path: Path) -> None:
    rep = check_risk_register(_write(tmp_path, HEADER + GOOD_ROW))
    assert rep["passed"] is True
    assert rep["with_qtl"] == 1 and rep["primary_endpoint_risks"] == 1


def test_risk_register_empty_fails(tmp_path: Path) -> None:
    rep = check_risk_register(_write(tmp_path, HEADER))
    assert rep["passed"] is False
    assert any("empty" in e for e in rep["errors"])


def test_risk_register_missing_fields_and_bad_rating(tmp_path: Path) -> None:
    rows = (
        "R01,Primary,Missing,high,high,,Reminders,k,Above 15 percent,yes,Lead\n"
        "R02,Eligibility,Wrong,extreme,high,low,[DATA NEEDED: mitigation],,,no,Lead\n"
        "R02,Consent,Late,3,2,1,Training,,,no,Lead\n"
    )
    rep = check_risk_register(_write(tmp_path, HEADER + rows))
    text = " ".join(rep["errors"])
    assert "R01: detectability is empty" in text
    assert "R02: likelihood 'extreme'" in text
    assert "R02: mitigation is empty or a placeholder" in text
    assert "duplicate risk_id" in text


def test_risk_register_qtl_rules(tmp_path: Path) -> None:
    no_qtl = "R01,Primary,Missing,high,high,low,Reminders,k,,yes,Lead\n"
    rep = check_risk_register(_write(tmp_path, HEADER + no_qtl))
    assert any("primary endpoint risk has no QTL" in e for e in rep["errors"])
    assert any("no quality tolerance limit" in e for e in rep["errors"])
    no_flag = "R01,Primary,Missing,high,high,low,Reminders,k,Above 15,no,Lead\n"
    rep = check_risk_register(_write(tmp_path, HEADER + no_flag, "f.csv"))
    assert any("primary_endpoint=yes" in e for e in rep["errors"])
    no_kri = "R01,Primary,Missing,1,5,3,Reminders,,Above 15,yes,Lead\n"
    rep = check_risk_register(_write(tmp_path, HEADER + no_kri, "k.csv"))
    assert rep["passed"] is True and rep["warnings"]


def test_risk_register_missing_column_and_io(tmp_path: Path) -> None:
    rep = check_risk_register(_write(tmp_path, "risk_id,description\nR1,x\n"))
    assert any("missing columns" in e for e in rep["errors"])
    with pytest.raises(RiskInputError):
        check_risk_register(tmp_path / "none.csv")
    with pytest.raises(RiskInputError):
        check_risk_register(_write(tmp_path, "", "blank.csv"))


def test_risk_register_cli(tmp_path: Path) -> None:
    good = _write(tmp_path, HEADER + GOOD_ROW)
    res = runner.invoke(
        protocol_app, ["check-risk-register", str(good), "--out", str(tmp_path / "o.json")]
    )
    assert res.exit_code == 0
    bad = _write(tmp_path, HEADER, "bad.csv")
    res = runner.invoke(
        protocol_app, ["check-risk-register", str(bad), "--out", str(tmp_path / "o2.json")]
    )
    assert res.exit_code == 2
    res = runner.invoke(protocol_app, ["check-risk-register", str(tmp_path / "none.csv")])
    assert res.exit_code == 1


# ----------------------------------------------------------------- TLF shells

SAP_TEXT = """# SAP

## 16 Planned tables
- Table 14.1.1 Disposition
- Listing 16.2.1 Discontinuations
- Figure 14.2.5 LS means
- Table 14.3.2 Adverse events by SOC and PT
Also [TLF: 14.1.2] demographics. Table 14.1.1 is repeated.
"""
INDEX = (
    "table_id,title\n14.1.1,Disposition\n16.2.1,Discontinuations\n14.2.5,LS means\n"
    "14.3.2,Adverse events by SOC and PT\n14.1.2,Demographics\n"
)
SHELLS = """# Shells
## Table 14.1.1 Disposition
xx
## Listing 16.2.1 Discontinuations
xx
## Figure 14.2.5 LS means
plot
## Table 14.1.2 Demographics
xx
## Table 14.3.2 Adverse events by SOC and PT
| SOC / PT | Placebo |
| SOC 1 | xx |
|   PT 1.1 | xx |
"""


def test_sap_analyses_markers(tmp_path: Path) -> None:
    sap = _write(tmp_path, SAP_TEXT, "sap.md")
    assert sap_analyses(sap) == ["14.1.1", "16.2.1", "14.2.5", "14.3.2", "14.1.2"]


def test_tlf_check_passes_with_shells(tmp_path: Path) -> None:
    rep = check_tlf_shells(
        _write(tmp_path, INDEX, "i.csv"),
        _write(tmp_path, SAP_TEXT, "sap.md"),
        _write(tmp_path, SHELLS, "s.md"),
    )
    assert rep["passed"] is True, rep["errors"]
    assert rep["shell_document"]["ae_soc_pt_shells"] == ["14.3.2"]


def test_tlf_check_errors(tmp_path: Path) -> None:
    sap = _write(tmp_path, SAP_TEXT, "sap.md")
    dup = INDEX + "14.1.1,Again\n14.9.9,Extra\n"
    rep = check_tlf_shells(_write(tmp_path, dup, "d.csv"), sap)
    assert any("not unique" in e for e in rep["errors"])
    assert rep["not_in_sap"] == ["14.9.9"] and rep["warnings"]
    short = "table_id,title\n14.1.1,Disposition\n"
    rep = check_tlf_shells(_write(tmp_path, short, "s.csv"), sap)
    assert "14.3.2" in rep["missing_from_index"]
    blank = "table_id,title\n,\n14.1.1,\n"
    rep = check_tlf_shells(_write(tmp_path, blank, "b.csv"), sap)
    assert any("no table_id" in e for e in rep["errors"])
    assert any("title is empty" in e for e in rep["errors"])


def test_tlf_check_shell_document_problems(tmp_path: Path) -> None:
    no_pt = SHELLS.replace("|   PT 1.1 | xx |\n", "").replace("SOC / PT", "Term")
    rep = check_tlf_shells(
        _write(tmp_path, INDEX, "i.csv"),
        _write(tmp_path, SAP_TEXT, "sap.md"),
        _write(tmp_path, no_pt.replace("| SOC 1 | xx |\n", ""), "s.md"),
    )
    text = " ".join(rep["errors"])
    assert "14.3.2: AE shell lacks a SOC placeholder" in text
    assert "14.3.2: AE shell lacks a PT placeholder" in text
    short = _write(tmp_path, "# Shells\n## Table 14.1.1 Disposition\nxx\n", "short.md")
    rep = check_tlf_shells(
        _write(tmp_path, INDEX, "i2.csv"), _write(tmp_path, SAP_TEXT, "sap2.md"), short
    )
    assert "14.3.2" in rep["shell_document"]["ids_absent"]


def test_tlf_check_docx_shells_and_sap(tmp_path: Path) -> None:
    doc = Document()
    doc.add_heading("Table 14.1.1 Disposition", 2)
    doc.add_paragraph("xx")
    doc.add_heading("Table 14.3.2 Adverse events by SOC and PT", 2)
    table = doc.add_table(rows=2, cols=2)
    table.rows[0].cells[0].text = "SOC 1"
    table.rows[1].cells[0].text = "PT 1.1"
    shells = tmp_path / "s.docx"
    doc.save(str(shells))
    sap_doc = Document()
    sap_doc.add_paragraph("Table 14.1.1 Disposition; Table 14.3.2 Adverse events by SOC and PT.")
    sap = tmp_path / "sap.docx"
    sap_doc.save(str(sap))
    idx = _write(
        tmp_path, "table_id,title\n14.1.1,Disposition\n14.3.2,Adverse events by SOC and PT\n"
    )
    rep = check_tlf_shells(idx, sap, shells)
    assert rep["passed"] is True, rep["errors"]


def test_tlf_input_errors(tmp_path: Path) -> None:
    sap = _write(tmp_path, SAP_TEXT, "sap.md")
    with pytest.raises(TlfInputError):
        read_index(tmp_path / "none.csv")
    with pytest.raises(TlfInputError):
        read_index(_write(tmp_path, "a,b\n1,2\n", "bad.csv"))
    with pytest.raises(TlfInputError):
        sap_analyses(tmp_path / "none.md")
    with pytest.raises(TlfInputError):
        check_tlf_shells(_write(tmp_path, INDEX, "i.csv"), sap, tmp_path / "none.md")
    empty = check_tlf_shells(
        _write(tmp_path, "table_id,title\n", "e.csv"), _write(tmp_path, "no refs", "e.md")
    )
    assert empty["passed"] is False


def test_tlf_cli(tmp_path: Path) -> None:
    idx = _write(tmp_path, INDEX, "i.csv")
    sap = _write(tmp_path, SAP_TEXT, "sap.md")
    shells = _write(tmp_path, SHELLS, "s.md")
    res = runner.invoke(
        protocol_app,
        [
            "check-tlf-shells",
            str(idx),
            "--sap",
            str(sap),
            "--shells",
            str(shells),
            "--out",
            str(tmp_path / "o.json"),
        ],
    )
    assert res.exit_code == 0
    short = _write(tmp_path, "table_id,title\n14.1.1,Disposition\n", "short.csv")
    res = runner.invoke(
        protocol_app,
        ["check-tlf-shells", str(short), "--sap", str(sap), "--out", str(tmp_path / "o2.json")],
    )
    assert res.exit_code == 2
    res = runner.invoke(
        protocol_app, ["check-tlf-shells", str(tmp_path / "x.csv"), "--sap", str(sap)]
    )
    assert res.exit_code == 1


# ----------------------------------------------------------------- SAP standard and routing


def test_sap_standard_loads_and_has_core_sections() -> None:
    std = load_standard("sap")
    by_id = std.by_id()
    for sid in ("4", "5", "7", "10", "11", "12"):
        assert by_id[sid].required
    assert not by_id["18"].required


def test_skills_route(tmp_path: Path) -> None:
    good = _write(tmp_path, "Use `skill:sample-size` and skill:protocol-m11.\n", "good.md")
    res = runner.invoke(main_app, ["skills", "route", str(good), "--json"])
    assert res.exit_code == 0
    assert json.loads(res.stdout)["data"]["references"] == ["protocol-m11", "sample-size"]
    bad = _write(tmp_path, "skill:sample-size and skill:no-such-skill\n", "bad.md")
    res = runner.invoke(main_app, ["skills", "route", str(bad)])
    assert res.exit_code == 2 and "no-such-skill" in res.output
    none = _write(tmp_path, "nothing routed\n", "none.md")
    assert runner.invoke(main_app, ["skills", "route", str(none)]).exit_code == 2
    assert runner.invoke(main_app, ["skills", "route", str(tmp_path / "x.md")]).exit_code == 1
