"""E1.S2: standards schema, loader and the ICH E3, M11 and M4 structure files."""

from __future__ import annotations

from pathlib import Path

import pytest

from pharmaskills.docs.structure import check_headings, heading_number, section_present
from pharmaskills.standards import (
    StandardError,
    list_standards,
    load_standard,
    load_standard_file,
)


@pytest.mark.parametrize("sid", ["ich-e3", "ich-m11", "ich-m4"])
def test_shipped_standards_load_and_are_cited(sid: str) -> None:
    std = load_standard(sid)
    assert std.sections
    assert all(std.effective_citation(s) for s in std.sections)
    assert sid in list_standards()


def test_e3_has_all_sixteen_top_level_sections() -> None:
    std = load_standard("ich-e3")
    assert [s.id for s in std.top_level()] == [str(i) for i in range(1, 17)]
    assert {"9.1", "12.2", "14.3.1", "16.1"} <= set(std.by_id())


def test_m11_and_m4_key_sections() -> None:
    m11 = load_standard("ich-m11")
    assert {"1", "3", "3.1", "9"} <= set(m11.by_id())
    m4 = load_standard("ich-m4")
    assert {"2.4", "2.6", "2.7", "3.2.P", "4.2.3", "5.3.5"} <= set(m4.by_id())


def test_m11_follows_the_final_step4_template() -> None:
    """D15: level-1 headings of the ICH M11 Step 4 template adopted 19 November 2025."""
    m11 = load_standard("ich-m11")
    top = {s.id: s.title.lower() for s in m11.top_level()}
    assert list(top) == ["0", *[str(i) for i in range(1, 15)]]
    assert top["9"].startswith("adverse events, serious adverse events, product complaints")
    assert top["10"] == "statistical considerations"
    assert top["11"] == "trial oversight and other general considerations"
    assert top["14"] == "appendix: references"
    ids = set(m11.by_id())
    assert {"4.4", "4.5", "5.6", "6.10", "8.8", "9.4", "10.9", "10.11", "11.12", "12.3"} <= ids
    # Step 4 template: level-1 and level-2 headings are never deleted ("Not applicable" instead).
    assert all(s.required for s in m11.sections)


def test_m11_numbered_headings_pass_including_suffix_titles() -> None:
    """Level-1 titles that end with a level-2 title (6 and 6.10, 9 and 9.4) still pass."""
    m11 = load_standard("ich-m11")
    heads = [f"{s.id} {s.title}" for s in m11.sections]
    rep = check_headings(heads, m11)
    assert rep.passed and not rep.out_of_order
    without_sample_size = [h for h in heads if not h.startswith("10.11 ")]
    assert check_headings(without_sample_size, m11).missing_required == ["10.11"]


def test_unknown_standard_lists_available() -> None:
    with pytest.raises(StandardError, match="available"):
        load_standard("ich-zzz")


def _write(tmp_path: Path, body: str) -> Path:
    p = tmp_path / "s.yaml"
    p.write_text(body)
    return p


def test_uncited_section_is_rejected(tmp_path: Path) -> None:
    p = _write(tmp_path, 'id: x\ntitle: X\nsections:\n  - {id: "1", title: One}\n')
    with pytest.raises(StandardError, match="no citation"):
        load_standard_file(p)


def test_section_level_citation_is_accepted(tmp_path: Path) -> None:
    p = _write(
        tmp_path, 'id: x\ntitle: X\nsections:\n  - {id: "1", title: One, citation: "X s1"}\n'
    )
    assert load_standard_file(p).sections[0].citation == "X s1"


def test_duplicate_and_orphan_sections_rejected(tmp_path: Path) -> None:
    dup = _write(
        tmp_path,
        "id: x\ntitle: X\ncitation_prefix: X\nsections:\n"
        '  - {id: "1", title: A}\n  - {id: "1", title: B}\n',
    )
    with pytest.raises(StandardError, match="duplicate"):
        load_standard_file(dup)
    orphan = _write(
        tmp_path,
        'id: x\ntitle: X\ncitation_prefix: X\nsections:\n  - {id: "1.1", title: A, parent: "1"}\n',
    )
    with pytest.raises(StandardError, match="unknown parent"):
        load_standard_file(orphan)


def test_malformed_file_is_a_standard_error(tmp_path: Path) -> None:
    with pytest.raises(StandardError):
        load_standard_file(_write(tmp_path, "- just\n- a list\n"))


def test_heading_number_parsing() -> None:
    assert heading_number("12.2 Adverse events") == "12.2"
    assert heading_number("Section 9.4.6: Blinding") == "9.4.6"
    assert heading_number("Module 3.2.P Drug product") == "3.2.P"
    assert heading_number("Synopsis") is None


def test_structure_check_reports_missing_required_section() -> None:
    std = load_standard("ich-e3")
    full = [f"{s.id} {s.title}" for s in std.sections]
    assert check_headings(full, std).passed
    broken = [h for h in full if not h.startswith("12.1 ")]
    rep = check_headings(broken, std)
    assert not rep.passed and "12.1" in rep.missing_required


def test_optional_section_missing_does_not_fail() -> None:
    std = load_standard("ich-e3")
    heads = [f"{s.id} {s.title}" for s in std.sections if s.required]
    rep = check_headings(heads, std)
    assert rep.passed and rep.missing_optional


def test_out_of_order_detected() -> None:
    std = load_standard("ich-e3")
    heads = [f"{s.id} {s.title}" for s in std.sections]
    i, j = heads.index("10 Study patients"), heads.index("11 Efficacy evaluation")
    heads[i], heads[j] = heads[j], heads[i]
    assert check_headings(heads, std).out_of_order


def test_section_present_by_title_without_number() -> None:
    std = load_standard("ich-e3")
    assert section_present(["Safety evaluation"], std.by_id()["12"])


def test_a_heading_satisfies_only_one_section() -> None:
    """Suffix title matches must not let one heading stand in for two sections."""
    from pharmaskills.standards.loader import Section, Standard

    std = Standard(
        id="x",
        title="X",
        citation_prefix="X",
        sections=[
            Section(id="H1", title="Indications and usage"),
            Section(id="1", title="Indications and usage"),
        ],
    )
    rep = check_headings(["Highlights: Indications and usage"], std)
    assert rep.present == ["H1"] and rep.missing_required == ["1"]
    both = check_headings(["Highlights: Indications and usage", "1 Indications and usage"], std)
    assert both.passed and both.present == ["H1", "1"]


def test_numbered_heading_wins_over_title_suffix() -> None:
    std = load_standard("us-pi")
    heads = [f"{s.id} {s.title}" for s in std.sections if s.required]
    assert check_headings(heads, std).passed
