"""Tests for CDASH field mapping."""

from __future__ import annotations

import csv
import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from pharmaskills.cdash.mapper import (
    CdashError,
    form_variables,
    forms,
    map_fields,
    metadata_version,
    norm,
    read_fields,
)
from pharmaskills.cli_cdash import app
from pharmaskills.ct.loader import parse_package

runner = CliRunner()
CT_HEADER = (
    "Code\tCodelist Code\tCodelist Extensible (Yes/No)\tCodelist Name\t"
    "CDISC Submission Value\tCDISC Synonym(s)\tCDISC Definition\tNCI Preferred Term\n"
)
CT_ROWS = [
    ("C66769", "", "No", "Severity", "AESEV", "", "", ""),
    ("C41338", "C66769", "", "Severity", "MILD", "Mild", "", ""),
    ("C41339", "C66769", "", "Severity", "MODERATE", "", "", ""),
    ("C66742", "", "No", "No Yes Response", "NY", "", "", ""),
    ("C49487", "C66742", "", "No Yes Response", "N", "No", "", ""),
    ("C49488", "C66742", "", "No Yes Response", "Y", "Yes", "", ""),
    ("C66726", "", "Yes", "Dosage Form", "FRM", "", "", ""),
]


@pytest.fixture
def ct_file(tmp_path: Path) -> Path:
    p = tmp_path / "ct_test.txt"
    p.write_text(CT_HEADER + "\n".join("\t".join(r) for r in CT_ROWS) + "\n")
    return p


def fields_csv(tmp_path: Path, rows: list[tuple[str, str]]) -> Path:
    p = tmp_path / "fields.csv"
    with p.open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["label", "values"])
        w.writerows(rows)
    return p


def test_metadata_covers_requested_forms() -> None:
    assert forms() == ["AE", "CM", "DM", "EX", "LB", "VS"]
    assert metadata_version()
    names = {v.name for v in form_variables("ae")}
    assert {"AETERM", "AESTDAT", "AESEV", "AESER"} <= names
    with pytest.raises(CdashError):
        form_variables("ZZ")
    assert norm("  Start-Date! ") == "start date"


def test_map_exact_alias_fuzzy_unknown(ct_file: Path, tmp_path: Path) -> None:
    pkg = parse_package(ct_file, "t")
    fields = [
        {"label": "Adverse event term"},
        {"label": "Onset date"},
        {"label": "Severty intensity"},
        {"label": "Favourite colour"},
        {"label": "Serious", "values": "Y;Maybe"},
        {"label": "Severity", "values": "mild; MODERATE ;extreme"},
    ]
    rep = map_fields("AE", fields, pkg)
    by = {r["field_label"]: r for r in rep["fields"]}
    assert by["Adverse event term"]["variable"] == "AETERM"
    assert by["Adverse event term"]["match"] == "exact"
    assert by["Onset date"]["variable"] == "AESTDAT" and by["Onset date"]["match"] == "alias"
    assert by["Severty intensity"]["match"] == "fuzzy"
    assert "fuzzy" in by["Severty intensity"]["flag"]
    assert by["Favourite colour"]["variable"] is None
    assert rep["unknown_fields"] == ["Favourite colour"]
    ser = by["Serious"]["values"]
    assert ser[0]["resolved"] and ser[0]["codelist_code"] == "C66742"
    assert not ser[1]["resolved"]
    sev = by["Severity"]["values"]
    assert sev[0]["submission_value"] == "MILD" and sev[0]["term_code"] == "C41338"
    assert sev[2]["note"] == "term not in codelist"
    assert not rep["passed"]
    assert "AEACN" in rep["missing_highly_recommended"]
    assert rep["ct_version"] == "t"


def test_duplicate_and_uncertain_flags_and_no_ct() -> None:
    rep = map_fields(
        "AE",
        [
            {"label": "Relationship to study drug", "values": "related"},
            {"label": "Causality"},
            {"label": "Ongoing", "values": "Y"},
        ],
        None,
    )
    rows = rep["fields"]
    assert "uncertain" in rows[0]["flag"]
    assert "duplicate" in rows[1]["flag"]
    assert rows[2]["values"][0]["note"].startswith("no CT package")
    assert rep["ct_version"] is None
    assert rows[2]["values"][0]["resolved"] is False
    assert rows[0]["values"][0]["note"] == "no codelist for this variable"


def test_values_without_codelist_and_missing_codelist(ct_file: Path) -> None:
    pkg = parse_package(ct_file, "t")
    rep = map_fields(
        "CM",
        [
            {"label": "Medication name", "values": "aspirin"},
            {"label": "Dose units", "values": "mg"},
        ],
        pkg,
    )
    assert rep["fields"][0]["values"][0]["note"] == "no codelist for this variable"
    assert "not in CT" in rep["fields"][1]["values"][0]["note"]


def test_extensible_note(ct_file: Path) -> None:
    pkg = parse_package(ct_file, "t")
    rep = map_fields("CM", [{"label": "Dose form", "values": "gel"}], pkg)
    assert "extensible" in rep["fields"][0]["values"][0]["note"]


def test_read_fields_errors(tmp_path: Path) -> None:
    with pytest.raises(CdashError):
        read_fields(tmp_path / "missing.csv")
    bad = tmp_path / "bad.csv"
    bad.write_text("name\nx\n")
    with pytest.raises(CdashError):
        read_fields(bad)
    ok = tmp_path / "ok.csv"
    ok.write_text("label\nSex\n\n")
    assert read_fields(ok) == [{"label": "Sex"}]


def test_cli(ct_file: Path, tmp_path: Path) -> None:
    f = fields_csv(tmp_path, [("Adverse event term", ""), ("Severity", "MILD")])
    out = tmp_path / "r.json"
    res = runner.invoke(
        app,
        [
            "map",
            "--form",
            "AE",
            "--fields",
            str(f),
            "--ct-file",
            str(ct_file),
            "--out",
            str(out),
            "--csv",
            str(tmp_path / "m.csv"),
            "--json",
        ],
    )
    assert res.exit_code == 0, res.output
    assert json.loads(out.read_text())["mapped"] == 2
    assert (tmp_path / "m.csv").read_text().startswith("field_label,variable")
    f2 = fields_csv(tmp_path, [("Mystery", "")])
    res = runner.invoke(
        app,
        ["map", "--form", "AE", "--fields", str(f2), "--ct-file", str(ct_file), "--out", str(out)],
    )
    assert res.exit_code == 2
    res = runner.invoke(app, ["map", "--form", "XX", "--fields", str(f), "--out", str(out)])
    assert res.exit_code == 1
    res = runner.invoke(app, ["map", "--form", "AE", "--fields", str(f), "--out", str(out)])
    assert res.exit_code in (0, 2)


SOA = """item,V1,V2
visit_name,Screening,Week 4
nominal_day,-7,28
window,n/a,+/-3 d
Adverse events,X,X
Vital signs,X,
Physical examination,X,
Study drug dispensing,,X
Hypoglycaemia diary review,,X
"""


def test_assign_forms_and_read_soa(tmp_path: Path) -> None:
    from pharmaskills.cdash.spec import assign_forms, read_soa

    soa = tmp_path / "soa.csv"
    soa.write_text(SOA)
    parsed = read_soa(soa)
    assert [v["id"] for v in parsed["visits"]] == ["V1", "V2"]
    assert parsed["visits"][1]["window"] == "+/-3 d"
    forms_ = {
        p["procedure"]: (p["form"], p["suggested_domain"])
        for p in assign_forms(parsed["procedures"])
    }
    assert forms_["Adverse events"] == ("AE", None)
    assert forms_["Vital signs"] == ("VS", None)
    assert forms_["Study drug dispensing"] == ("EX", None)
    assert forms_["Physical examination"] == (None, "PE")
    assert forms_["Hypoglycaemia diary review"] == (None, None)


def test_read_soa_errors(tmp_path: Path) -> None:
    from pharmaskills.cdash.spec import read_soa

    with pytest.raises(CdashError):
        read_soa(tmp_path / "none.csv")
    bad = tmp_path / "bad.csv"
    bad.write_text("item\n")
    with pytest.raises(CdashError):
        read_soa(bad)


def test_build_spec_workbook_and_cli(ct_file: Path, tmp_path: Path) -> None:
    import openpyxl

    soa = tmp_path / "soa.csv"
    soa.write_text(SOA)
    ae = fields_csv(tmp_path, [("Adverse event term", ""), ("Severity", "MILD"), ("Ongoing", "Y")])
    xlsx = tmp_path / "out" / "crf_spec.xlsx"
    res = runner.invoke(
        app,
        [
            "build-spec",
            "--soa",
            str(soa),
            "--fields",
            f"ae={ae}",
            "--ct-file",
            str(ct_file),
            "--xlsx",
            str(xlsx),
            "--out",
            str(tmp_path / "out" / "r.json"),
            "--json",
        ],
    )
    assert res.exit_code == 0, res.output
    data = json.loads(res.output)["data"]
    assert data["forms_by_visit"]["AE"] == ["V1", "V2"]
    assert data["forms_without_field_lists"] == ["EX", "VS"]
    assert {u["procedure"] for u in data["unmapped_procedures"]} == {
        "Physical examination",
        "Hypoglycaemia diary review",
    }
    wb = openpyxl.load_workbook(xlsx)
    assert wb.sheetnames[:3] == ["About", "Forms by visit", "Unmapped procedures"]
    assert "AE" in wb.sheetnames
    rows = list(wb["AE"].iter_rows(values_only=True))
    assert rows[1][1] == "AETERM"
    sev = next(r for r in rows if r[4] == "MILD")
    assert sev[6] == "C41338" and sev[7] == "C66769"


def test_build_spec_cli_errors_and_unknown(ct_file: Path, tmp_path: Path) -> None:
    soa = tmp_path / "soa.csv"
    soa.write_text(SOA)
    bad = fields_csv(tmp_path, [("Mystery", "")])
    base = [
        "build-spec",
        "--soa",
        str(soa),
        "--ct-file",
        str(ct_file),
        "--xlsx",
        str(tmp_path / "s.xlsx"),
        "--out",
        str(tmp_path / "s.json"),
    ]
    res = runner.invoke(app, [*base, "--fields", f"AE={bad}"])
    assert res.exit_code == 2
    res = runner.invoke(app, [*base, "--fields", "AE"])
    assert res.exit_code == 1
    res = runner.invoke(app, [*base, "--fields", f"ZZ={bad}"])
    assert res.exit_code == 1
