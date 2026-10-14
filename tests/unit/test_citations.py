"""Tests for the citation presence and source-link checker."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from pharmaskills.cli import app
from pharmaskills.docs.citations import (
    CitationError,
    check_citations,
    default_domains_path,
    load_domains,
)

GOOD = """# Response

> DRAFT - banner line

## Restated question

Please justify the choice of the 10 mg dose in the pivotal study.

## Response

The 10 mg dose was selected on exposure data from the dose-ranging study [Study report PH-101].

Safety reporting follows the guideline structure [ICH E3 12.2] for the narrative.

Disposition counts are in the supplied table [Source: data/disposition.csv].

[DATA NEEDED: pharmacokinetic summary for the 20 mg dose]

## Commitments

- Submit the full study report within 30 days.

## Bibliography

- [ICH E3] ICH E3 Structure and Content of Clinical Study Reports
- [Study report PH-101] Receptor pharmacology report summary

## Provenance

- Skill: ha-query-response
"""


def _write(tmp_path: Path, text: str, name: str = "r.md") -> Path:
    p = tmp_path / name
    p.write_text(text, encoding="utf-8")
    return p


def test_good_document_passes(tmp_path: Path) -> None:
    doc = _write(tmp_path, GOOD)
    rep = check_citations(doc, ["data/disposition.csv"], require_commitments=True)
    assert rep.passed
    assert rep.paragraphs_checked == 3
    assert rep.commitments_section
    assert rep.commitment_items == 1
    assert rep.to_dict()["passed"] is True


def test_uncited_paragraph_fails(tmp_path: Path) -> None:
    doc = _write(tmp_path, GOOD.replace(" [Study report PH-101]", ""))
    rep = check_citations(doc, ["data/disposition.csv"])
    assert not rep.passed
    assert len(rep.uncited) == 1
    assert "10 mg dose" in rep.uncited[0]["text"]


def test_unresolved_marker_and_source(tmp_path: Path) -> None:
    doc = _write(tmp_path, GOOD)
    rep = check_citations(doc, [])  # source file not supplied
    assert [u["marker"] for u in rep.unresolved] == ["Source: data/disposition.csv"]
    assert not rep.passed
    doc2 = _write(tmp_path, GOOD.replace("[ICH E3 12.2]", "[FDA guidance 9.9]"), "r2.md")
    rep2 = check_citations(doc2, ["disposition.csv"])
    assert any(u["marker"] == "FDA guidance 9.9" for u in rep2.unresolved)


def test_commitment_outside_section(tmp_path: Path) -> None:
    text = GOOD.replace(
        "Disposition counts are in",
        "We commit to submitting the addendum [ICH E3]. Disposition counts are in",
    )
    rep = check_citations(_write(tmp_path, text), ["disposition.csv"], require_commitments=True)
    assert rep.commitments_outside
    assert not rep.passed
    assert any("outside" in m for m in rep.messages)
    no_section = GOOD.replace("## Commitments", "## Next steps")
    rep2 = check_citations(
        _write(tmp_path, no_section, "n.md"), ["disposition.csv"], require_commitments=True
    )
    assert not rep2.commitments_section and not rep2.passed


def test_official_links_and_effective_date(tmp_path: Path) -> None:
    ok = (
        "# Brief\n\n## Sources\n\n- https://www.fda.gov/drugs/guidance\n"
        "- https://www.ema.europa.eu/en/human-regulatory\n\n## Summary\n\n"
        "The agency published a revised guidance page [Source: https://www.fda.gov/drugs/guidance]."
        "\n\nEffective date: unknown\n"
    )
    rep = check_citations(
        _write(tmp_path, ok), [], require_official_links=True, require_effective_date=True
    )
    assert rep.passed, rep.to_dict()
    assert rep.effective_date == "unknown"
    bad = ok + "\nSee https://www.sciencedirect.com/x and https://blog.example.com/p\n"
    rep2 = check_citations(_write(tmp_path, bad, "b.md"), [], require_official_links=True)
    assert rep2.paywalled_links == ["https://www.sciencedirect.com/x"]
    assert rep2.unofficial_links == ["https://blog.example.com/p"]
    assert not rep2.passed
    nodate = ok.replace("Effective date: unknown", "Nothing else.")
    rep3 = check_citations(_write(tmp_path, nodate, "d.md"), [], require_effective_date=True)
    assert rep3.effective_date is None and not rep3.passed
    dated = ok.replace("unknown", "1 March 2026")
    rep4 = check_citations(_write(tmp_path, dated, "e.md"), [], require_effective_date=True)
    assert rep4.effective_date == "1 March 2026"


def test_no_links_fails_when_required(tmp_path: Path) -> None:
    rep = check_citations(
        _write(tmp_path, "# T\n\nNothing here at all.\n"), [], require_official_links=True
    )
    assert not rep.passed
    assert any("no source links" in m for m in rep.messages)


def test_domains_file(tmp_path: Path) -> None:
    assert "fda.gov" in load_domains().official
    assert default_domains_path().is_file()
    custom = _write(tmp_path, "official: [example.org]\npaywalled: []\n", "d.yaml")
    pol = load_domains(custom)
    doc = _write(tmp_path, "# T\n\nSee https://docs.example.org/a for details of it.\n")
    rep = check_citations(doc, [], require_official_links=True, domains=pol)
    assert rep.unofficial_links == []
    with pytest.raises(CitationError):
        load_domains(tmp_path / "missing.yaml")
    with pytest.raises(CitationError):
        load_domains(_write(tmp_path, "nothing: 1\n", "bad.yaml"))


def test_blocks_tables_quotes_and_short_lines(tmp_path: Path) -> None:
    text = (
        "# T\n\n| a | b |\n| - | - |\n\n> quoted words here are skipped entirely\n\n"
        "Short line.\n\n- [ ] checkbox item that has plenty of words but no citation\n"
    )
    rep = check_citations(_write(tmp_path, text), [])
    assert rep.paragraphs_checked == 1 and len(rep.uncited) == 1


def test_cli(tmp_path: Path) -> None:
    runner = CliRunner()
    doc = _write(tmp_path, GOOD)
    src = tmp_path / "disposition.csv"
    src.write_text("a,b\n")
    res = runner.invoke(
        app,
        [
            "docs",
            "check-citations",
            str(doc),
            "--source",
            str(src),
            "--require-commitments",
            "--out",
            str(tmp_path / "rep.json"),
            "--json",
        ],
    )
    assert res.exit_code == 0, res.output
    assert json.loads((tmp_path / "rep.json").read_text())["passed"] is True
    bad = _write(tmp_path, GOOD.replace(" [Study report PH-101]", ""), "bad.md")
    res = runner.invoke(
        app, ["docs", "check-citations", str(bad), "--out", str(tmp_path / "b.json")]
    )
    assert res.exit_code == 2
    assert "uncited line" in res.output
    res = runner.invoke(app, ["docs", "check-citations", str(tmp_path / "nope.md")])
    assert res.exit_code == 1
    res = runner.invoke(
        app,
        ["docs", "check-citations", str(doc), "--domains-file", str(tmp_path / "nope.yaml")],
    )
    assert res.exit_code == 1


def test_list_continuation_lines_join_item(tmp_path: Path) -> None:
    text = (
        "# T\n\n## Commitments\n\n- Provide the data by [DATA NEEDED: date\n"
        "  agreed with sponsor].\n- Second item\n\n## Findings\n\n"
        "- A finding that wraps onto\n  a second line [ICH E3 12.2].\n"
        "\n## Bibliography\n\n- [ICH E3] Structure and content of clinical\n  study reports.\n"
    )
    rep = check_citations(_write(tmp_path, text), [], require_commitments=True)
    assert rep.commitment_items == 2
    assert rep.paragraphs_checked == 1 and rep.passed
    assert rep.bibliography_entries == ["[ICH E3] Structure and content of clinical study reports."]
