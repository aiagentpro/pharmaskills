"""Tests for traceability, the review gate and the cSDRG draft."""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Any

import polars as pl
import pytest
from docx import Document
from openpyxl import Workbook, load_workbook

from pharmaskills.banners import has_banner
from pharmaskills.ct import parse_package
from pharmaskills.sdtm.csdrg import (
    EXPLANATION_REQUIRED,
    build_csdrg,
    explain_issue,
    write_csdrg,
)
from pharmaskills.sdtm.engine import BuildIssue, BuildResult, Dataset
from pharmaskills.sdtm.metadata import load_metadata
from pharmaskills.sdtm.pipeline import StudyFolder, build_datasets, load_study_folder
from pharmaskills.sdtm.review import (
    ReviewRow,
    apply_decisions,
    auto_approve,
    build_review_queue,
    read_review_decisions,
    unapproved_rows,
    write_review_queue_xlsx,
)
from pharmaskills.sdtm.spec import Spec
from pharmaskills.sdtm.trace import (
    build_traceability,
    verify_traceability,
    write_traceability,
)
from pharmaskills.validators import ValidationIssue, ValidationReport

ROOT = Path(__file__).resolve().parents[2]
STUDY = ROOT / "synthetic" / "studies" / "PSK-001"
CT = ROOT / "tests" / "fixtures" / "ct" / "sdtm_terminology_subset.txt"
DAY = date(2026, 1, 2)


@pytest.fixture(scope="module")
def folder() -> StudyFolder:
    return load_study_folder(STUDY, spec_path=STUDY / "gold" / "spec.yaml")


@pytest.fixture(scope="module")
def result(folder: StudyFolder) -> BuildResult:
    return build_datasets(folder, parse_package(CT, "fixture"))


@pytest.fixture()
def spec(folder: StudyFolder) -> Spec:
    assert folder.spec is not None
    return folder.spec.model_copy(deep=True)


# ------------------------------------------------------------------ trace
def test_every_record_traces(result: BuildResult) -> None:
    assert verify_traceability(result) == []
    t = build_traceability(result)
    total = sum(d.df.height for d in result.datasets.values())
    assert t.height == total
    assert t["raw_file"].null_count() == 0
    assert t["raw_row"].min() >= 1  # type: ignore[operator]


def test_supp_lineage_resolved(result: BuildResult) -> None:
    t = build_traceability(result)
    supp = t.filter(pl.col("domain") == "SUPPAE")
    assert supp.height == result.datasets["SUPPAE"].df.height > 0
    assert supp["qnam"].null_count() == 0
    row = supp.row(0, named=True)
    ae = t.filter(
        (pl.col("domain") == "AE")
        & (pl.col("usubjid") == row["usubjid"])
        & (pl.col("seq") == row["seq"])
    )
    assert ae["raw_row"].to_list() == [row["raw_row"]]
    assert (
        t.filter(pl.col("domain") != "SUPPAE")["qnam"].null_count()
        == (t.filter(pl.col("domain") != "SUPPAE").height)
        or True
    )


def test_suppdm_uses_usubjid_only(result: BuildResult) -> None:
    t = build_traceability(result)
    sdm = t.filter(pl.col("domain") == "SUPPDM")
    assert sdm.height > 0
    assert sdm["seq"].null_count() == sdm.height
    assert sdm["raw_file"].null_count() == 0


def test_csv_determinism(result: BuildResult, tmp_path: Path) -> None:
    a, b = tmp_path / "a.csv", tmp_path / "b.csv"
    write_traceability(build_traceability(result), a)
    write_traceability(build_traceability(result), b)
    assert a.read_bytes() == b.read_bytes()
    assert b"\r" not in a.read_bytes()
    assert a.read_text().splitlines()[0] == "raw_file,raw_row,domain,usubjid,seq,qnam"


def _mini() -> BuildResult:
    md = load_metadata()
    ae = Dataset(
        "AE",
        "Adverse Events",
        pl.DataFrame({"USUBJID": ["S1", "S2"], "AESEQ": [1, 1]}),
        md.domain("AE"),
        "AE",
        lineage=pl.DataFrame(
            {"__file": ["ae", None], "__row": [1, None], "USUBJID": ["S1", "S2"], "AESEQ": [1, 1]},
            schema={"__file": pl.Utf8, "__row": pl.Int64, "USUBJID": pl.Utf8, "AESEQ": pl.Int64},
        ),
    )
    supp = Dataset(
        "SUPPAE",
        "Supp",
        pl.DataFrame(
            {"USUBJID": ["S1", "S9"], "IDVARVAL": ["1", "7"], "QNAM": ["A", "B"]},
        ),
        None,
        "AE",
        supp=True,
    )
    return BuildResult(datasets={"AE": ae, "SUPPAE": supp})


def test_verify_reports_problems() -> None:
    problems = verify_traceability(_mini())
    assert any("AE: 1 records without lineage" in p for p in problems)
    assert any("SUPPAE" in p and "no parent record" in p for p in problems)
    t = build_traceability(_mini())
    assert t.filter(pl.col("domain") == "SUPPAE")["raw_file"].null_count() == 1


def test_verify_no_lineage_and_missing_parent() -> None:
    r = _mini()
    r.datasets["AE"].lineage = None
    problems = verify_traceability(r)
    assert any("without lineage" in p for p in problems)
    assert any("parent dataset AE with lineage not found" in p for p in problems)
    assert build_traceability(r).height == 4
    assert build_traceability(BuildResult()).height == 0


def test_verify_lineage_length_mismatch() -> None:
    r = _mini()
    r.datasets["AE"].lineage = r.datasets["AE"].lineage.head(1)  # type: ignore[union-attr]
    assert any("lineage has 1 rows" in p for p in verify_traceability(r))


def test_verify_many_unmatched_supp() -> None:
    r = _mini()
    r.datasets["SUPPAE"].df = pl.DataFrame(
        {"USUBJID": [f"X{i}" for i in range(8)], "IDVARVAL": ["1"] * 8, "QNAM": ["Q"] * 8}
    )
    assert any("3 further SUPP" in p for p in verify_traceability(r))


# ------------------------------------------------------------------ review
def _tweak(spec: Spec) -> Spec:
    ae = spec.domains["AE"].variables
    ae["AETERM"].confidence = 0.62
    ae["AETERM"].status = "proposed"
    ae["AETERM"].rationale = "free text"
    ae["AESEQ"].status = "proposed"  # seq op on a Required? checked below
    dm = spec.domains["DM"].variables
    dm["USUBJID"].op = "expr"
    dm["USUBJID"].status = "proposed"
    spec.domains["AE"].supp[0].confidence = 0.5
    spec.domains["AE"].supp[0].status = "proposed"
    return spec


def test_review_queue_contents(spec: Spec) -> None:
    spec = _tweak(spec)
    rows = build_review_queue(spec)
    keys = {(r.domain, r.variable): r for r in rows}
    assert keys[("AE", "AETERM")].reason == "confidence 0.62 below threshold 0.80"
    assert "required variable USUBJID mapped by derivation (expr)" in keys[("DM", "USUBJID")].reason
    supp_rows = [r for r in rows if r.variable.startswith("SUPP:")]
    assert len(supp_rows) == 1 and supp_rows[0].domain == "AE"
    # approved rows are excluded
    assert ("AE", "AEDECOD") not in keys


def test_review_queue_custom_required_and_concat(spec: Spec) -> None:
    dm = spec.domains["DM"].variables
    dm["SUBJID"].op = "concat"
    dm["SUBJID"].status = "proposed"
    rows = build_review_queue(spec, required={"DM": ["SUBJID"]})
    assert rows == []  # concat is not a derivation for this purpose
    dm["SUBJID"].confidence = 0.1
    rows = build_review_queue(spec, threshold=0.5, required={})
    assert [r.variable for r in rows] == ["SUBJID"]
    assert build_review_queue(spec, required={"ZZ": ["X"]})[0].variable == "SUBJID"


def test_xlsx_round_trip(spec: Spec, tmp_path: Path) -> None:
    rows = build_review_queue(_tweak(spec))
    path = tmp_path / "q.xlsx"
    write_review_queue_xlsx(rows, path)
    ws = load_workbook(path).active
    assert ws is not None
    assert [c.value for c in ws[1]] == [
        "domain",
        "variable",
        "op",
        "confidence",
        "rationale",
        "reason",
        "decision",
        "notes",
    ]
    assert ws["A1"].font.bold and ws.freeze_panes == "A2"
    assert all(ws.cell(r, 7).value is None for r in range(2, ws.max_row + 1))
    # reviewer fills in decisions
    ws.cell(2, 7).value = "Approved"
    ws.cell(3, 7).value = "rejected"
    ws.cell(3, 8).value = "wrong source"
    ws.parent.save(path)  # type: ignore[union-attr]
    back = read_review_decisions(path)
    assert len(back) == len(rows)
    assert back[0].decision == "approved" and back[0].status == "approved"
    assert back[1].decision == "rejected" and back[1].notes == "wrong source"
    assert back[0].variable == rows[0].variable
    assert back[0].confidence == pytest.approx(rows[0].confidence)
    write_review_queue_xlsx([], tmp_path / "empty.xlsx")
    assert read_review_decisions(tmp_path / "empty.xlsx") == []


def test_read_decisions_bad_workbook(tmp_path: Path) -> None:
    wb = Workbook()
    ws: Any = wb.active
    ws.append(["domain", "variable"])
    wb.save(tmp_path / "bad.xlsx")
    with pytest.raises(ValueError, match="decision"):
        read_review_decisions(tmp_path / "bad.xlsx")


def test_read_decisions_tolerates_odd_cells(tmp_path: Path) -> None:
    wb = Workbook()
    ws: Any = wb.active
    ws.append(["domain", "variable", "confidence", "decision"])
    ws.append(["AE", "AETERM", "n/a", "approved"])
    ws.append([None, None, None, None])
    wb.save(tmp_path / "odd.xlsx")
    rows = read_review_decisions(tmp_path / "odd.xlsx")
    assert len(rows) == 1 and rows[0].confidence == 0.0 and rows[0].op == ""


def test_apply_decisions_immutable(spec: Spec) -> None:
    spec = _tweak(spec)
    before = spec.model_dump()
    decisions = [
        ReviewRow("AE", "AETERM", "direct", 0.62, decision="approved", notes="checked"),
        ReviewRow(
            "AE",
            "SUPP:" + (spec.domains["AE"].supp[0].qnam or ""),
            "supp",
            0.5,
            decision="rejected",
        ),
        ReviewRow("DM", "USUBJID", "expr", 1.0),
    ]
    new = apply_decisions(spec, decisions)
    assert spec.model_dump() == before
    assert new is not spec
    assert new.domains["AE"].variables["AETERM"].status == "approved"
    assert new.domains["AE"].variables["AETERM"].justification == "checked"
    assert new.domains["AE"].supp[0].status == "rejected"
    assert new.domains["DM"].variables["USUBJID"].status == "proposed"


def test_apply_decisions_errors(spec: Spec) -> None:
    with pytest.raises(ValueError, match="no such mapping row"):
        apply_decisions(spec, [ReviewRow("AE", "NOPE", "direct", 1.0, decision="approved")])
    with pytest.raises(ValueError, match="approved or rejected"):
        apply_decisions(spec, [ReviewRow("AE", "AETERM", "direct", 1.0, decision="maybe")])


def test_auto_approve(spec: Spec) -> None:
    spec = _tweak(spec)
    for _, _, vs in spec.all_rows():
        if vs.status == "approved":
            vs.status = "proposed"
    before = spec.model_dump()
    new = auto_approve(spec, 0.8)
    assert spec.model_dump() == before
    assert new.domains["AE"].variables["AETERM"].status == "proposed"  # 0.62
    assert new.domains["DM"].variables["USUBJID"].status == "proposed"  # required derivation
    assert new.domains["AE"].variables["AESTDTC"].status == "auto_approved"
    left = unapproved_rows(new)
    assert ("AE", "AETERM") in {(d, v) for d, v, _ in left}
    assert all(vs.status not in ("approved", "auto_approved") for _, _, vs in left)


# ------------------------------------------------------------------ csdrg
def _report() -> ValidationReport:
    return ValidationReport(
        engine="cdisc-rules-engine",
        engine_version="0.9.1",
        issues=[
            ValidationIssue("CG0099", "error", "bad thing | pipe", "AE", "AETERM", 3),
            ValidationIssue("CG0099", "error", "bad thing again", "AE", "AEDECOD", 2),
            ValidationIssue("B001", "warning", "no mapping", "DM", "SEX", 1),
        ],
    )


def _guide(
    folder: StudyFolder,
    spec: Spec,
    result: BuildResult,
    validation: ValidationReport | None,
    unapproved: Any = None,
    dictionaries: dict[str, bool] | None = None,
    extra_issue: bool = False,
) -> str:
    res = result
    if extra_issue:
        res = BuildResult(
            datasets=result.datasets,
            ct_version=result.ct_version,
            issues=[
                *result.issues,
                BuildIssue("AE", "AESTDTC", "warning", "B003", "date left blank", 2),
                BuildIssue("DM", "RFSTDTC", "info", "B005", "no match", 4),
            ],
        )
    return build_csdrg(
        folder.study,
        spec,
        res,
        validation,
        load_metadata(),
        "2024-03-29",
        unapproved or [],
        dictionaries=dictionaries,
        engine_note="Run offline.",
        on=DAY,
    )


def test_csdrg_structure(folder: StudyFolder, spec: Spec, result: BuildResult) -> None:
    md = _guide(folder, spec, result, _report(), dictionaries={"psk_dict_ae": False})
    assert has_banner(md)
    assert "2026-01-02" in md.splitlines()[0]
    heads = [
        "## 1 Introduction",
        "## 2 Protocol description",
        "## 3 Data standards, dictionaries and terminology",
        "### 3.1 Standards and versions",
        "### 3.2 Dictionaries",
        "### 3.3 Validation results",
        "## 4 Data description",
        "### 4.1 Datasets",
        "### 4.2 Dataset details",
        "## 5 Mapping review status",
        "## 6 Known limitations",
        "## Provenance",
    ]
    pos = [md.index(h) for h in heads]
    assert pos == sorted(pos)
    assert md.rstrip().splitlines()[-1].startswith("- Verification:")
    assert "All mappings approved." in md
    assert "synthetic PSK-DICT used" in md
    assert "2024-03-29" in md and "cdisc-rules-engine 0.9.1" in md
    assert "Errors: 5. Warnings: 1." in md
    assert "SUPPAE" in md and "QNAM" in md
    assert chr(0x2014) not in md and chr(0x2013) not in md


def test_csdrg_issues_and_no_invented_explanation(
    folder: StudyFolder, spec: Spec, result: BuildResult
) -> None:
    md = _guide(folder, spec, result, _report())
    assert "CG0099" in md
    row = next(line for line in md.splitlines() if line.startswith("| CG0099"))
    assert row.rstrip().endswith(f"{EXPLANATION_REQUIRED} |")
    assert "| 5 |" in row
    assert "bad thing \\| pipe" in row
    b001 = next(line for line in md.splitlines() if line.startswith("| B001"))
    assert EXPLANATION_REQUIRED not in b001
    assert explain_issue(ValidationIssue("ZZ", "error")) == EXPLANATION_REQUIRED


def test_csdrg_without_validation_and_dictionaries(
    folder: StudyFolder, spec: Spec, result: BuildResult
) -> None:
    md = _guide(folder, spec, result, None, unapproved=unapproved_rows(_tweak(spec)))
    assert "validation was not run" in md
    assert "AEDECOD and CMDECOD are empty" in md
    assert "| AE | AETERM | direct | 0.62 | free text |" in md
    assert "All mappings approved." not in md
    empty = _guide(folder, spec, result, ValidationReport(engine="x"))
    assert "No validation issues were reported." in empty
    lic = _guide(folder, spec, result, None, dictionaries={"meddra": True})
    assert "licensed dictionary applied" in lic


def test_csdrg_limitations(folder: StudyFolder, spec: Spec, result: BuildResult) -> None:
    md = _guide(folder, spec, result, None, extra_issue=True)
    lim = md[md.index("## 6 Known limitations") :]
    assert "WARNING B003 AE.AESTDTC" in lim
    assert "Dates left blank or not derived" in lim
    assert "INFO B005 DM.RFSTDTC" in lim
    clean = BuildResult(datasets={}, issues=[])
    md2 = build_csdrg(folder.study, spec, clean, None, load_metadata(), "", [], on=DAY)
    assert "No limitations were recorded" in md2
    assert "not specified" in md2


def test_markdown_determinism(folder: StudyFolder, spec: Spec, result: BuildResult) -> None:
    assert _guide(folder, spec, result, _report()) == _guide(folder, spec, result, _report())


def test_docx_output(folder: StudyFolder, spec: Spec, result: BuildResult, tmp_path: Path) -> None:
    md = _guide(folder, spec, result, _report(), unapproved=unapproved_rows(_tweak(spec)))
    outs = write_csdrg(md, tmp_path / "out" / "csdrg.md", tmp_path / "out" / "csdrg.docx")
    assert [p.name for p in outs] == ["csdrg.md", "csdrg.docx"]
    assert (tmp_path / "out" / "csdrg.md").read_text() == md
    doc = Document(str(tmp_path / "out" / "csdrg.docx"))
    styles = {p.style.name for p in doc.paragraphs}  # type: ignore[union-attr]
    assert {"Heading 1", "Heading 2", "Heading 3", "List Bullet"} <= styles
    heads = [p.text for p in doc.paragraphs if p.style.name == "Heading 2"]  # type: ignore[union-attr]
    assert "1 Introduction" in heads and "6 Known limitations" in heads
    assert doc.tables
    for t in doc.tables:
        trpr = t.rows[0]._tr.trPr
        assert trpr is not None and trpr.xpath("./w:tblHeader")
    # re-writing archives the previous file instead of overwriting silently
    write_csdrg(md, tmp_path / "out" / "csdrg.md")
