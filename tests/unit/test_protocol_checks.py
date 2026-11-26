"""Tests for protocol estimand and schedule-of-activities checks."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from docx import Document
from typer.testing import CliRunner

from pharmaskills.cli_protocol import app
from pharmaskills.protocol.estimands import (
    EstimandInputError,
    canonical_attribute,
    check_estimands,
)
from pharmaskills.protocol.soa import SoaInputError, check_soa, valid_window

runner = CliRunner()

GOOD_MD = """# Protocol

## 3 Trial objectives, endpoints and estimands

### 3.1 Primary objective, endpoints and estimand

#### Primary endpoint: Change in HbA1c at week 26

- Population: adults with type 2 diabetes who are randomised
- Treatment: drug X 10 mg versus placebo
- **Variable:** change from baseline in HbA1c at week 26
- Intercurrent events: rescue medication (hypothetical strategy)
- Summary measure: difference in means

### 3.2 Secondary objectives, endpoints and estimands

- Population: should be ignored here
"""

PARTIAL_MD = """## Primary endpoint: Body weight

- Population: adults with obesity
- Treatment: [DATA NEEDED: dose]
- Variable: percent change in body weight

## Secondary endpoints

- Population: ignored
"""


def test_m11_step4_analysis_heading_is_not_an_endpoint(tmp_path: Path) -> None:
    """Final M11 template: 10.4 "Analyses associated with the primary objective(s)" is a
    statistics section, not a primary endpoint missing its estimand."""
    f = tmp_path / "p.md"
    f.write_text(
        GOOD_MD.replace(
            "Trial objectives, endpoints and estimands", "Trial objectives and associated estimands"
        )
        + "\n## 10 Statistical considerations\n\n"
        "### 10.4 Analyses associated with the primary objective(s)\n\n"
        "Mixed model for repeated measures.\n\n"
        "#### Primary analysis of the primary estimand\n\nANCOVA.\n"
    )
    rep = check_estimands(f)
    assert rep["passed"] and rep["primary_endpoints"] == 1, rep


def test_complete_markdown_passes(tmp_path: Path) -> None:
    f = tmp_path / "p.md"
    f.write_text(GOOD_MD)
    rep = check_estimands(f)
    assert rep["passed"] and rep["primary_endpoints"] == 1 and rep["complete"] == 1
    assert rep["endpoints"][0]["endpoint"] == "Change in HbA1c at week 26"


def test_missing_and_placeholder_attributes_reported(tmp_path: Path) -> None:
    f = tmp_path / "p.md"
    f.write_text(PARTIAL_MD)
    rep = check_estimands(f)
    ep = rep["endpoints"][0]
    assert not rep["passed"]
    assert ep["missing"] == ["intercurrent_events", "summary_measure"]
    assert ep["placeholder"] == ["treatment"]


def test_labelled_line_without_estimand_is_flagged(tmp_path: Path) -> None:
    f = tmp_path / "p.md"
    f.write_text("## Objectives\n\nPrimary endpoint: Overall survival\n\nSome text.\n")
    rep = check_estimands(f)
    assert rep["primary_endpoints"] == 1
    assert len(rep["endpoints"][0]["missing"]) == 5


def test_no_primary_endpoint_fails(tmp_path: Path) -> None:
    f = tmp_path / "p.md"
    f.write_text("# Title\n\nNothing here.\n")
    rep = check_estimands(f)
    assert not rep["passed"]
    assert "no primary endpoint" in rep["issues"][0]


def test_table_layout_and_docx(tmp_path: Path) -> None:
    doc = Document()
    doc.add_heading("Primary endpoint: Time to first event", level=3)
    table = doc.add_table(rows=6, cols=2)
    rows = [
        ("Attribute", "Description"),
        ("Population", "adults"),
        ("Treatment", "X vs Y"),
        ("Variable", "time to first event"),
        ("Intercurrent events", "treatment discontinuation (treatment policy)"),
        ("Population-level summary", "hazard ratio"),
    ]
    for r, (a, b) in enumerate(rows):
        table.cell(r, 0).text = a
        table.cell(r, 1).text = b
    doc.add_heading("Secondary endpoints", level=3)
    doc.add_paragraph("Population: ignored")
    f = tmp_path / "p.docx"
    doc.save(str(f))
    rep = check_estimands(f)
    assert rep["passed"], rep["issues"]


def test_yaml_inline_and_referenced_estimands(tmp_path: Path) -> None:
    f = tmp_path / "p.yaml"
    f.write_text(
        """
endpoints:
  - {id: E1, name: Primary one, type: primary}
  - {id: E2, name: Primary two, estimand: {population: a, treatment: b, variable: c,
      intercurrent_events: d, summary_measure: e}}
  - {id: E3, name: Secondary, type: secondary}
estimands:
  - {endpoint: E1, population: a, treatment: b, variable: c, intercurrent_events: d,
     summary_measure: e}
"""
    )
    rep = check_estimands(f)
    assert rep["primary_endpoints"] == 2 and rep["passed"]
    f.write_text("- not a mapping\n")
    with pytest.raises(EstimandInputError):
        check_estimands(f)


def test_input_errors(tmp_path: Path) -> None:
    with pytest.raises(EstimandInputError):
        check_estimands(tmp_path / "missing.md")
    f = tmp_path / "x.pdf"
    f.write_text("x")
    with pytest.raises(EstimandInputError):
        check_estimands(f)
    assert canonical_attribute("Handling of something") is None
    assert canonical_attribute("Intercurrent event strategy") == "intercurrent_events"


SOA_OK = """item,SCR,BL,W4
visit_name,Screening,Baseline,Week 4
nominal_day,-28,1,29
window,-28 to -1 d,n/a,+/-3 d
Informed consent,X,,
Vital signs,X,X,X
Study drug,,X,X
"""


def test_soa_ok(tmp_path: Path) -> None:
    f = tmp_path / "soa.csv"
    f.write_text(SOA_OK)
    rep = check_soa(f)
    assert rep["passed"] and rep["visits"] == 3 and rep["procedures"] == 3


def test_soa_errors_and_warnings(tmp_path: Path) -> None:
    f = tmp_path / "soa.csv"
    f.write_text(
        """item,V1,V1,V3,
visit_name,A,B,C,D
nominal_day,1,x,5,2
window,+/-3 d,soon,,
Labs,,,,
Vitals,X,,,
"""
    )
    rep = check_soa(f)
    text = " ".join(rep["errors"])
    assert "duplicate visit id 'V1'" in text
    assert "window 'soon'" in text
    assert "window is empty" in text
    assert "empty visit id" in text
    assert "nominal_day 'x'" in text
    assert any("not scheduled" in w for w in rep["warnings"])
    assert not rep["passed"]


def test_soa_missing_rows_and_bad_header(tmp_path: Path) -> None:
    f = tmp_path / "soa.csv"
    f.write_text("name,V1\nLabs,X\n")
    rep = check_soa(f)
    assert any("'visit_name' is missing" in e for e in rep["errors"])
    assert any("expected 'item'" in e for e in rep["errors"])
    f.write_text("item,V1\nvisit_name,A\nnominal_day,1\nwindow,0\n")
    assert "no procedure rows found" in check_soa(f)["errors"]
    f.write_text("item\n")
    with pytest.raises(SoaInputError):
        check_soa(f)
    with pytest.raises(SoaInputError):
        check_soa(tmp_path / "none.csv")


def test_window_formats() -> None:
    for ok in ["+/-3 d", "+/-2 days", "-28 to -1", "-3 to +3 d", "+7 d", "n/a", "0", "±1 w"]:
        assert valid_window(ok), ok
    for bad in ["around week 4", "", "3"]:
        assert not valid_window(bad), bad


def test_soa_order_warning(tmp_path: Path) -> None:
    f = tmp_path / "soa.csv"
    f.write_text("item,V1,V2\nvisit_name,A,B\nnominal_day,10,1\nwindow,0,0\nLabs,X,X\n")
    assert any("ascending" in w for w in check_soa(f)["warnings"])


def test_cli(tmp_path: Path) -> None:
    md = tmp_path / "p.md"
    md.write_text(GOOD_MD)
    res = runner.invoke(app, ["check-estimands", str(md), "--out", str(tmp_path / "e.json")])
    assert res.exit_code == 0, res.output
    md.write_text(PARTIAL_MD)
    res = runner.invoke(
        app, ["check-estimands", str(md), "--out", str(tmp_path / "e.json"), "--json"]
    )
    assert res.exit_code == 2
    assert json.loads(res.output)["data"]["primary_endpoints"] == 1
    res = runner.invoke(app, ["check-estimands", str(tmp_path / "none.md")])
    assert res.exit_code == 1

    soa = tmp_path / "soa.csv"
    soa.write_text(SOA_OK)
    res = runner.invoke(app, ["check-soa", str(soa), "--out", str(tmp_path / "s.json")])
    assert res.exit_code == 0, res.output
    soa.write_text("item,V1\nvisit_name,A\n")
    res = runner.invoke(app, ["check-soa", str(soa), "--out", str(tmp_path / "s.json")])
    assert res.exit_code == 2
    res = runner.invoke(app, ["check-soa", str(tmp_path / "none.csv")])
    assert res.exit_code == 1


def test_synopsis_mention_merges_with_estimand_section(tmp_path: Path) -> None:
    f = tmp_path / "p.md"
    f.write_text(
        "## Synopsis\n\n- Primary endpoint: Change in HbA1c.\n\n"
        "## Estimands\n\n### Primary endpoint: Change in HbA1c\n\n- Population: a\n"
        "- Treatment: b\n- Variable: c\n- Intercurrent events: d\n- Summary measure: e\n"
    )
    rep = check_estimands(f)
    assert rep["primary_endpoints"] == 1 and rep["passed"]
