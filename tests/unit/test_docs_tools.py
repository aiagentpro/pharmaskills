"""E3 document tools: structure, numbers, ICF, readability, PII, builders and the docs CLI."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pytest
from docx import Document
from typer.testing import CliRunner

from pharmaskills.banners import BANNER_REGEX, banner_text, has_banner
from pharmaskills.cli_docs import app
from pharmaskills.docs import builders, numbers
from pharmaskills.docs.checks import check_structure, document_headings, plain_text_headings
from pharmaskills.docs.icf import IcfRulesError, check_icf, load_rules
from pharmaskills.docs.pii import detect_pii, scan_text
from pharmaskills.docs.readability import ReadabilityError, analyse, count_syllables
from pharmaskills.docs.reader import docx_table_header_rows, extract_headings
from pharmaskills.standards import list_standards, load_standard

ROOT = Path(__file__).resolve().parents[2]
FIX = ROOT / "tests" / "fixtures" / "docs"
STUDIES = ROOT / "synthetic" / "studies"
runner = CliRunner()


# ------------------------------------------------------------------ standards YAML
@pytest.fixture(autouse=True)
def _run_in_tmp(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Commands default their report to the working directory; keep it out of the repo."""
    monkeypatch.chdir(tmp_path)


@pytest.mark.parametrize("sid", ["ib", "icf", "pbrer", "dsur", "us-pi", "smpc"])
def test_new_standards_load_cited_and_ascii(sid: str) -> None:
    std = load_standard(sid)
    assert sid in list_standards()
    assert std.citation_prefix and std.source_url
    assert all(std.effective_citation(s) for s in std.sections)
    raw = (ROOT / "src/pharmaskills/standards/data" / f"{sid}.yaml").read_text()
    assert chr(0x2013) not in raw and chr(0x2014) not in raw


def test_standard_shapes() -> None:
    assert [s.id for s in load_standard("pbrer").top_level()] == [str(i) for i in range(1, 21)]
    assert [s.id for s in load_standard("dsur").top_level()] == [str(i) for i in range(1, 21)]
    assert [s.id for s in load_standard("smpc").top_level()][:12] == [str(i) for i in range(1, 13)]
    assert len([s for s in load_standard("icf").sections if s.id.startswith("a")]) == 8
    assert len([s for s in load_standard("icf").sections if s.id.startswith("b")]) == 6
    pi = load_standard("us-pi")
    assert {str(i) for i in range(1, 18)} <= set(pi.by_id())
    assert not pi.by_id()["BW"].required


# ------------------------------------------------------------------ check-structure
def _md_from_standard(sid: str, skip: set[str] | None = None) -> str:
    std = load_standard(sid)
    lines = []
    for s in std.sections:
        if skip and s.id in skip:
            continue
        lines.append(f"{'#' * (2 + s.id.count('.'))} {s.id} {s.title}\n\nText.\n")
    return "\n".join(lines)


def test_check_structure_full_and_missing(tmp_path: Path) -> None:
    full = tmp_path / "ib.md"
    full.write_text(_md_from_standard("ib"))
    report, _ = check_structure(full, "ib")
    assert report.passed and not report.missing_required
    partial = tmp_path / "ib2.md"
    partial.write_text(_md_from_standard("ib", skip={"7.3", "10", "2"}))
    report, std = check_structure(partial, "ib")
    assert report.missing_required == ["7.3", "10"]
    assert report.missing_optional == ["2"]
    assert not report.passed
    assert std.id == "ib"


def test_check_structure_out_of_order(tmp_path: Path) -> None:
    p = tmp_path / "smpc.md"
    p.write_text(
        "# 2 Qualitative and quantitative composition\n\n# 1 Name of the medicinal product\n"
    )
    report, _ = check_structure(p, "smpc")
    assert report.out_of_order == ["2"] or report.out_of_order == ["1"] or report.out_of_order


def test_check_structure_docx_and_text(tmp_path: Path) -> None:
    doc = Document()
    for s in load_standard("dsur").sections:
        doc.add_heading(f"{s.id} {s.title}", level=1)
    p = tmp_path / "d.docx"
    doc.save(str(p))
    report, _ = check_structure(p, "dsur")
    assert not report.missing_required
    txt = tmp_path / "pi.txt"
    txt.write_text(
        "HIGHLIGHTS OF PRESCRIBING INFORMATION\n\n1 Indications and usage\nSome text here.\n"
        "2 Dosage and administration\nDose is invented.\n"
    )
    report, _ = check_structure(txt, "us-pi")
    assert "1" in report.present and "2" in report.present and "H0" in report.present


def test_plain_text_headings_and_unsupported(tmp_path: Path) -> None:
    assert plain_text_headings("1.2 Scope\nA sentence ends here.\n\nSUMMARY\n3.14\n") == [
        "1.2 Scope",
        "SUMMARY",
    ]
    bad = tmp_path / "x.xlsx"
    bad.write_text("x")
    with pytest.raises(ValueError, match="unsupported"):
        document_headings(bad)


def test_cli_check_structure(tmp_path: Path) -> None:
    f = tmp_path / "ib.md"
    f.write_text("# 1 Title page\n")
    out = tmp_path / "r.json"
    res = runner.invoke(app, ["check-structure", str(f), "--standard", "ib", "--out", str(out)])
    assert res.exit_code == 2
    data = json.loads(out.read_text())
    assert "7.1" in data["missing_required"]
    assert data["missing_required_detail"][0]["citation"]
    ok = tmp_path / "ok.md"
    ok.write_text(_md_from_standard("icf"))
    res = runner.invoke(app, ["check-structure", str(ok), "--standard", "icf", "--json"])
    assert res.exit_code == 0 and json.loads(res.output)["ok"] is True
    res = runner.invoke(app, ["check-structure", str(f), "--standard", "nope", "--out", str(out)])
    assert res.exit_code == 1 and "unknown standard" in res.output
    res = runner.invoke(app, ["check-structure", str(tmp_path / "none.md"), "--standard", "ib"])
    assert res.exit_code == 1
    x = tmp_path / "a.xlsx"
    x.write_text("a")
    res = runner.invoke(app, ["check-structure", str(x), "--standard", "ib"])
    assert res.exit_code == 1


# ------------------------------------------------------------------ numbers
def test_extract_numbers_exclusions() -> None:
    text = (
        "9.1 Overall design\n"
        "See Table 14.1.1 and Figure 3 in Section 5.2 [12] and [3-5].\n"
        "Study PSK-001 started on 2024-03-05 and 12 Mar 2024 in 2023 version 0.2.0.\n"
        "Treatment lasted 12 weeks, Day 14, Visit 3.\n"
        "A total of 59 subjects had a mean of 47.2 (p<0.001) and 30.0% responded.\n"
        "1. List item marker\n"
    )
    found = [n.text + ("%" if n.pct else "") for n in numbers.extract_numbers(text)]
    assert found == ["59", "47.2", "0.001", "30.0%"]


def test_year_kept_after_n_equals() -> None:
    found = [n.text for n in numbers.extract_numbers("Enrolment was n = 2024 subjects.")]
    assert found == ["2024"]


def test_trace_all_traced_with_sources(tmp_path: Path) -> None:
    doc = tmp_path / "csr.md"
    doc.write_text(
        "# Results\n\nThere were 40 placebo subjects and 38 active subjects.\n"
        "12 (30.0%) placebo and 19 (50%) active subjects responded; mean change -1.25.\n"
        "The p-value was 0.013 and the rounded change was -3.4.\n"
    )
    rep = numbers.trace_numbers(doc, [FIX / "tlf_demo.csv"])
    assert rep.passed, rep.untraceable
    first = rep.traced[0]
    assert first["table_id"] and first["file"] == "tlf_demo.csv"
    assert all(t["sources"][0]["location"].startswith("row") for t in rep.traced)
    assert "source-link" in rep.to_dict()["source_link_requirement"].lower()


def test_trace_untraceable_and_inconsistent(tmp_path: Path) -> None:
    doc = tmp_path / "csr.md"
    doc.write_text("There were 41 subjects.\n13 of 40 (30.0%) responded.\nMean was -1.26.\n")
    rep = numbers.trace_numbers(doc, [FIX / "tlf_demo.csv"])
    values = [u["number"] for u in rep.untraceable]
    assert "41" in values and "-1.26" in values
    assert any(i["recomputed"] == "32.50" for i in rep.inconsistent)
    assert not rep.passed


def test_trace_precision_rules(tmp_path: Path) -> None:
    tlf = tmp_path / "t14_2_1_x.csv"
    tlf.write_text("A,B\nmean,43.25\ncount,10\n")
    doc = tmp_path / "d.txt"
    doc.write_text("Means 43.3 and 43.25 and 43.2 and 43.250 and 43 and 10.0 and 10.5\n")
    rep = numbers.trace_numbers(doc, [tlf])
    untraced = {u["number"] for u in rep.untraceable}
    # 43.2 is traced because 43.25 may round either way; 43.250 and 10.0 claim extra precision
    assert untraced == {"43.250", "10.0", "10.5"}
    assert rep.traced[0]["table_id"] == "14.2.1"


def test_index_sources_docx_rtf_text_pdf(tmp_path: Path) -> None:
    d = Document()
    d.add_paragraph("Table 14.2.2 Adverse events")
    t = d.add_table(rows=2, cols=2)
    t.cell(0, 0).text = "Term"
    t.cell(0, 1).text = "n (%)"
    t.cell(1, 0).text = "Headache"
    t.cell(1, 1).text = "7 (17.5%)"
    d.add_table(rows=1, cols=1).cell(0, 0).text = "88"
    p = tmp_path / "ae.docx"
    d.save(str(p))
    rtf = tmp_path / "t14_9_1.rtf"
    rtf.write_text(r"{\rtf1\ansi Table 14.9.1 {\b Label}\cell 123\cell\row 77\'2e5\cell}")
    md = tmp_path / "t.md"
    md.write_text("Table 14.5.1 Demo\n\n| Item | Value |\n|---|---|\n| Age | 55.5 |\n")
    txt = tmp_path / "t.txt"
    txt.write_text("Table 14.6.1 Plain\nMean   61.2   SD   4.4\n")
    pdf = tmp_path / "x.pdf"
    pdf.write_bytes(b"%PDF-1.4")
    odd = tmp_path / "x.bin"
    odd.write_bytes(b"1")
    idx = numbers.build_index([p, rtf, md, txt, pdf, odd, tmp_path / "missing.csv"])
    ids = {n.table_id for n in idx.numbers}
    assert {"14.2.2", "ae#table2", "14.5.1", "14.6.1"} <= ids
    values = {str(n.value) for n in idx.numbers}
    assert {"7", "17.5", "123", "55.5", "61.2", "4.4", "88"} <= values
    assert any(n.table_id == "14.9.1" for n in idx.numbers)
    msgs = " ".join(idx.messages)
    assert "not found" in msgs and "unsupported" in msgs


def test_pdf_with_fake_pypdf(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    import types

    class Page:
        def extract_text(self) -> str:
            return "Table 14.7.1 PDF table\nMean 9.9\n"

    class Reader:
        def __init__(self, _p: str) -> None:
            self.pages = [Page()]

    fake = types.SimpleNamespace(PdfReader=Reader)
    monkeypatch.setattr(numbers.importlib, "import_module", lambda _n: fake)
    pdf = tmp_path / "f.pdf"
    pdf.write_bytes(b"x")
    idx = numbers.build_index([pdf])
    assert any(n.table_id == "14.7.1" and str(n.value) == "9.9" for n in idx.numbers)


def test_tlf_index_csv_maps_table_ids() -> None:
    idx = numbers.build_index([STUDIES / "PSK-001" / "tlf"])
    assert {"14.1.1", "14.3.1"} <= {n.table_id for n in idx.numbers}
    assert "tlf_index.csv" not in {n.file for n in idx.numbers}


def test_synthetic_study_numbers_trace() -> None:
    doc = ROOT / "tests" / "fixtures" / "docs" / "csr_snippet.md"
    rep = numbers.trace_numbers(doc, [STUDIES / "PSK-001" / "tlf"])
    assert rep.passed, rep.untraceable
    assert {t["table_id"] for t in rep.traced} >= {"14.1.1"}


def test_cli_trace_numbers(tmp_path: Path) -> None:
    doc = tmp_path / "d.md"
    doc.write_text("Placebo had 40 subjects and 99 events.\n")
    out = tmp_path / "t.json"
    res = runner.invoke(
        app, ["trace-numbers", str(doc), "--tlf", str(FIX / "tlf_demo.csv"), "--out", str(out)]
    )
    assert res.exit_code == 2
    data = json.loads(out.read_text())
    assert data["untraceable"][0]["number"] == "99"
    assert "untraceable" in res.output
    doc.write_text("Placebo had 40 subjects.\n")
    res = runner.invoke(
        app,
        [
            "trace-numbers",
            str(doc),
            "--tlf",
            str(FIX / "tlf_demo.csv"),
            "--out",
            str(out),
            "--json",
        ],
    )
    assert res.exit_code == 0
    res = runner.invoke(app, ["trace-numbers", str(tmp_path / "no.md"), "--tlf", str(FIX)])
    assert res.exit_code == 1


# ------------------------------------------------------------------ ICF
def test_check_icf_complete_and_placebo() -> None:
    rep = check_icf(FIX / "synthetic_icf.md")
    d = rep.to_dict()
    assert d["missing_basic"] == []
    assert rep.passed
    el = {e["id"]: e for e in rep.elements}
    assert el["a5"]["evidence"][0]["snippet"] and el["b1"]["present"]
    assert rep.additional_checks[0]["present"]


def test_check_icf_missing_elements_and_placebo_fail(tmp_path: Path) -> None:
    p = tmp_path / "icf.txt"
    p.write_text("You may receive a placebo. Taking part is voluntary and you may withdraw.\n")
    rep = check_icf(p)
    assert "a2" in rep.missing_basic and "a5" in rep.missing_basic
    check = rep.additional_checks[0]
    assert check["id"] == "placebo_randomisation" and not check["present"]
    assert not rep.passed
    no_placebo = tmp_path / "n.txt"
    no_placebo.write_text("Nothing relevant here.")
    assert check_icf(no_placebo).additional_checks == []


def test_icf_heading_evidence_and_rules_errors(tmp_path: Path) -> None:
    p = tmp_path / "h.md"
    p.write_text("# Withdrawal\n\nNone.\n")
    rep = check_icf(p)
    a8 = next(e for e in rep.elements if e["id"] == "a8")
    assert a8["present"] and a8["evidence"][0]["type"] == "heading"
    bad = tmp_path / "bad.yaml"
    bad.write_text("elements: [{id: x}]\n")
    with pytest.raises(IcfRulesError):
        load_rules(bad)
    rx = tmp_path / "rx.yaml"
    rx.write_text(
        "elements: [{id: z, kind: basic, citation: c, label: l, groups: [['re:(']]}]\n"
        "placebo: {citation: c, trigger: [placebo], randomisation_groups: [[a]],"
        " chance_groups: [[b]]}\n"
    )
    with pytest.raises(IcfRulesError):
        check_icf(p, load_rules(rx))


def test_cli_check_icf(tmp_path: Path) -> None:
    out = tmp_path / "i.json"
    res = runner.invoke(app, ["check-icf", str(FIX / "synthetic_icf.md"), "--out", str(out)])
    assert res.exit_code == 0, res.output
    bad = tmp_path / "bad.md"
    bad.write_text("Placebo only.")
    res = runner.invoke(app, ["check-icf", str(bad), "--out", str(out)])
    assert res.exit_code == 2 and "placebo check failed" in res.output
    res = runner.invoke(app, ["check-icf", str(bad), "--elements-file", str(tmp_path / "x.yaml")])
    assert res.exit_code == 1
    res = runner.invoke(app, ["check-icf", str(tmp_path / "none.md")])
    assert res.exit_code == 1


# ------------------------------------------------------------------ readability
def test_syllables() -> None:
    assert count_syllables("cat") == 1
    assert count_syllables("table") == 2
    assert count_syllables("make") == 1
    assert count_syllables("jumped") == 1
    assert count_syllables("wanted") == 2
    assert count_syllables("well-known") == 2
    assert count_syllables("randomisation") >= 4


def test_readability_simple_vs_complex() -> None:
    simple = analyse("You can leave the study at any time. Your doctor will help you. " * 3)
    hard = analyse(
        "Notwithstanding antecedent pharmacokinetic characterisation, participants experiencing "
        "gastrointestinal manifestations necessitate immediate discontinuation. " * 3
    )
    assert simple.passed and simple.grade < 6
    assert not hard.passed and hard.grade > 14
    assert hard.ease < simple.ease
    assert simple.to_dict()["result"] == "pass"
    assert not analyse("Short words here.", target_grade=-5).passed


def test_readability_ignores_banner_and_errors() -> None:
    banner = banner_text()
    txt = analyse("# Title\n\n| a | b |\n|---|---|\n\nThe dog ran home.\n")
    assert txt.sentences >= 2
    with pytest.raises(ReadabilityError):
        analyse(banner + "\n---\n123 456\n")


def test_cli_readability(tmp_path: Path) -> None:
    f = tmp_path / "r.txt"
    f.write_text("The sun is hot. We sit in the shade.\n")
    out = tmp_path / "r.json"
    res = runner.invoke(app, ["readability", str(f), "--out", str(out)])
    assert res.exit_code == 0 and json.loads(out.read_text())["result"] == "pass"
    res = runner.invoke(app, ["readability", str(f), "--target-grade", "-10", "--out", str(out)])
    assert res.exit_code == 2
    empty = tmp_path / "e.txt"
    empty.write_text("123\n")
    assert runner.invoke(app, ["readability", str(empty)]).exit_code == 1
    assert runner.invoke(app, ["readability", str(tmp_path / "no.txt")]).exit_code == 1


# ------------------------------------------------------------------ PII
def test_pii_synthetic_studies_are_clean() -> None:
    rep = detect_pii(STUDIES)
    assert rep.files_scanned > 20
    assert rep.passed, rep.counts()


def test_pii_detects_each_type_without_values(tmp_path: Path) -> None:
    f = tmp_path / "bad.txt"
    f.write_text(
        "SSN 123-45-6789\n"
        "NHS 943 476 5919\n"
        "Call 555-123-4567 or (555) 123-4567\n"
        "Mail jane.roe@hospital.example\n"
        "Lives at 221 Baker Street\n"
        "DOB: 03/04/1980\n"
        "MRN: A1234567\n"
        "Patient: Jane Roe\n"
        "Seen by Dr Alan Smith today\n"
    )
    rep = detect_pii(f)
    assert set(rep.counts()) == {
        "ssn",
        "nhs_number",
        "phone",
        "email",
        "street_address",
        "date_of_birth",
        "mrn",
        "name_cue",
    }
    dumped = json.dumps(rep.to_dict())
    for secret in ("6789", "jane.roe", "Baker", "Roe", "A1234567", "943"):
        assert secret not in dumped
    assert rep.to_dict()["recommendation"]


def test_pii_false_positive_resistance() -> None:
    text = (
        "Subject PSK-001-0001 had 12 events.\n"
        "Patient: Placebo group\n"
        "Table 14.1.1 on 2024-03-05 version 1.2.3\n"
        "Measured 123-456-7890123 units\n"
        "AGE 0.12 0.34 0.56\n"
    )
    assert scan_text(text) == []


def test_pii_skips_binary_and_reads_docx(tmp_path: Path) -> None:
    (tmp_path / "a.xpt").write_bytes(b"\x00\x01")
    (tmp_path / ".hidden").mkdir()
    (tmp_path / ".hidden" / "x.txt").write_text("123-45-6789")
    d = Document()
    d.add_paragraph("Contact: john@site.example")
    d.save(str(tmp_path / "n.docx"))
    (tmp_path / "r.rtf").write_text("Patient: Mary Jones")
    rep = detect_pii(tmp_path)
    assert "a.xpt" in rep.files_skipped
    assert rep.counts() == {"email": 1, "name_cue": 1}
    assert {f.file for f in rep.findings} == {"n.docx", "r.rtf"}
    with pytest.raises(FileNotFoundError):
        detect_pii(tmp_path / "missing")


def test_cli_detect_pii(tmp_path: Path) -> None:
    clean = tmp_path / "clean.txt"
    clean.write_text("Nothing personal.\n")
    out = tmp_path / "p.json"
    assert runner.invoke(app, ["detect-pii", str(clean), "--out", str(out)]).exit_code == 0
    dirty = tmp_path / "dirty.txt"
    dirty.write_text("x@y.example\n")
    res = runner.invoke(app, ["detect-pii", str(tmp_path), "--out", str(out)])
    assert res.exit_code == 2 and "De-identify" in res.output and "x@y.example" not in res.output
    assert runner.invoke(app, ["detect-pii", str(tmp_path / "no")]).exit_code == 1


# ------------------------------------------------------------------ builders and banner
def test_build_docx_structure_and_determinism(tmp_path: Path) -> None:
    md = (
        "# Overview\n\nPlain **bold** text.\n\n- one\n- two\n\n1. first\n\n"
        "| A | B |\n|---|---|\n| 1 | 2 |\n\n## Sub\n\nEnd.\n"
    )
    on = date(2025, 10, 1)
    out = tmp_path / "a" / "doc.docx"
    docx_path, md_path = builders.build_docx(md, out, title="My report", on=on)
    doc = Document(str(docx_path))
    assert has_banner(doc.sections[0].header.paragraphs[0].text)
    assert BANNER_REGEX.search(doc.paragraphs[0].text)
    heads = extract_headings(docx_path)
    assert heads[0] == "My report" and "Overview" in heads and "Sub" in heads
    assert docx_table_header_rows(docx_path) == [True]
    assert any(p.text == "Provenance" for p in doc.paragraphs)
    assert md_path is not None and has_banner(md_path.read_text())
    assert "## Provenance" in md_path.read_text()
    second = tmp_path / "b" / "doc.docx"
    builders.build_docx(md, second, title="My report", on=on)
    assert docx_path.read_bytes() == second.read_bytes()


def test_build_docx_from_blocks(tmp_path: Path) -> None:
    blocks = [
        {"type": "heading", "level": 1, "text": "Intro"},
        {"type": "paragraph", "text": "Hello"},
        {"type": "bullets", "items": ["a", "b"]},
        {"type": "numbered", "items": ["x", "y"]},
        {"type": "table", "header": ["H1", "H2"], "rows": [["1", "a|b"]]},
    ]
    md = builders.blocks_to_markdown(blocks)
    assert "| H1 | H2 |" in md and "1. x" in md and "a\\|b" in md
    p, _ = builders.build_docx(blocks, tmp_path / "b.docx", write_markdown=False)
    assert docx_table_header_rows(p) == [True]
    with pytest.raises(ValueError):
        builders.blocks_to_markdown([{"type": "nope"}])


def test_apply_banner_markdown_and_docx_idempotent(tmp_path: Path) -> None:
    md = tmp_path / "n.md"
    md.write_text("# Note\n\nBody\n")
    assert builders.apply_banner_markdown(md) is True
    once = md.read_text()
    assert has_banner(once) and "## Provenance" in once
    assert builders.apply_banner_markdown(md) is False
    assert md.read_text() == once
    d = Document()
    d.add_paragraph("Content")
    p = tmp_path / "n.docx"
    d.save(str(p))
    assert builders.apply_banner_docx(p) is True
    doc = Document(str(p))
    assert has_banner(doc.paragraphs[0].text)
    assert has_banner(doc.sections[0].header.paragraphs[0].text)
    first = p.read_bytes()
    assert builders.apply_banner_docx(p) is False
    assert p.read_bytes() == first
    empty = Document()
    ep = tmp_path / "e.docx"
    empty.save(str(ep))
    assert builders.apply_banner_docx(ep) is True


def test_cli_banner(tmp_path: Path) -> None:
    res = runner.invoke(app, ["banner"])
    assert res.exit_code == 0 and "DRAFT - generated with" in res.output
    md = tmp_path / "x.md"
    md.write_text("# X\n")
    res = runner.invoke(app, ["banner", "--apply", str(md), "--json"])
    assert res.exit_code == 0 and json.loads(res.output)["data"]["changed"] is True
    res = runner.invoke(app, ["banner", "--apply", str(md)])
    assert "unchanged" in res.output
    d = Document()
    d.add_paragraph("hi")
    dp = tmp_path / "x.docx"
    d.save(str(dp))
    assert runner.invoke(app, ["banner", "--apply", str(dp)]).exit_code == 0
    txt = tmp_path / "x.txt"
    txt.write_text("t")
    assert runner.invoke(app, ["banner", "--apply", str(txt)]).exit_code == 1
    assert runner.invoke(app, ["banner", "--apply", str(tmp_path / "no.md")]).exit_code == 1
    corrupt = tmp_path / "bad.docx"
    corrupt.write_text("not a zip")
    assert runner.invoke(app, ["banner", "--apply", str(corrupt)]).exit_code == 1


@pytest.mark.parametrize(
    "args",
    [
        ["check-structure", "{x}", "--standard", "ib"],
        ["trace-numbers", "{x}", "--tlf", "{x}"],
        ["check-icf", "{x}"],
        ["readability", "{x}"],
        ["detect-pii", "{x}"],
    ],
)
def test_cli_unsupported_or_missing_inputs_exit_1(tmp_path: Path, args: list[str]) -> None:
    missing = tmp_path / "nope.md"
    res = runner.invoke(app, [a.replace("{x}", str(missing)) for a in args])
    assert res.exit_code == 1


def test_cli_trace_unsupported_document_and_readability_unsupported(tmp_path: Path) -> None:
    x = tmp_path / "a.xlsx"
    x.write_text("a")
    assert runner.invoke(app, ["trace-numbers", str(x), "--tlf", str(FIX)]).exit_code == 1
    assert runner.invoke(app, ["readability", str(x)]).exit_code == 1
    assert runner.invoke(app, ["check-icf", str(x)]).exit_code == 1
