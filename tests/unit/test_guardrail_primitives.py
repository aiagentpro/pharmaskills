"""E1.S2: banner, provenance, manifest and history primitives."""

from __future__ import annotations

import json
from datetime import UTC, date, datetime, tzinfo
from pathlib import Path

import pytest

from pharmaskills.banners import (
    BANNER_TEMPLATE,
    Provenance,
    banner_text,
    has_banner,
    inject_markdown,
)
from pharmaskills.history import HISTORY_DIR, archive_existing, safe_write_text
from pharmaskills.manifest import MANIFEST_NAME, RunManifest
from pharmaskills.util.hashing import sha256_bytes, sha256_file, sha256_tree

S13_BANNER = (
    "DRAFT - generated with PharmaSkills 1.2.3 on 2026-10-14. "
    "For review by qualified personnel only.\n"
    "Not validated GxP software output. Not medical, legal or regulatory advice. "
    "Verify all content against source data and current guidance before use."
)


def test_banner_equals_prd_s13_text_verbatim() -> None:
    assert banner_text("1.2.3", date(2026, 10, 14)) == S13_BANNER
    assert "{name}" in BANNER_TEMPLATE


def test_has_banner_detects_rendered_banner_only() -> None:
    assert has_banner("intro\n" + S13_BANNER + "\nbody")
    assert not has_banner("DRAFT - something else entirely")


def test_inject_markdown_adds_banner_and_provenance_once() -> None:
    prov = Provenance(skill="csr-e3", inputs=["protocol.docx"], verification="passed")
    once = inject_markdown("# Title\n\nBody", prov)
    twice = inject_markdown(once, prov)
    assert has_banner(once)
    assert once == twice
    assert once.count("## Provenance") == 1
    assert "Skill: csr-e3" in once and "Inputs: protocol.docx" in once


def test_provenance_defaults_are_explicit() -> None:
    lines = Provenance(skill="x").lines()
    assert "Model: unknown" in lines and "Inputs: none supplied" in lines


def test_manifest_records_hashes_and_verification(tmp_path: Path) -> None:
    f_in, f_out = tmp_path / "in.csv", tmp_path / "out.csv"
    f_in.write_text("a,b\n1,2\n")
    f_out.write_text("c\n3\n")
    m = RunManifest(command="sdtm build", model="m1", versions={"ct": "2025-09-26"})
    m.add_input(f_in)
    m.add_output(f_out)
    m.add_check("schema", True)
    m.add_check("terms", False, "2 unknown")
    assert not m.all_passed
    path = m.write(tmp_path)
    data = json.loads(path.read_text())
    assert path.name == MANIFEST_NAME
    assert data["inputs"][0]["sha256"] == sha256_file(f_in)
    assert data["verification"][1]["detail"] == "2 unknown"
    assert data["versions"]["ct"] == "2025-09-26"


def test_history_archives_previous_version(tmp_path: Path) -> None:
    target = tmp_path / "out" / "report.md"
    safe_write_text(target, "v1")
    assert archive_existing(tmp_path / "missing.md") is None
    safe_write_text(target, "v2")
    archived = list((tmp_path / "out" / HISTORY_DIR).glob("report.md.*"))
    assert len(archived) == 1
    assert archived[0].read_text() == "v1"
    assert target.read_text() == "v2"
    safe_write_text(target, "v3")
    assert len(list((tmp_path / "out" / HISTORY_DIR).glob("report.md.*"))) == 2


def test_history_keeps_every_version_when_the_clock_does_not_move(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Windows CI: two writes in one clock tick gave the same archive name and lost a version."""
    import pharmaskills.history as history

    frozen = datetime(2026, 11, 29, 9, 0, 0, 123456, tzinfo=UTC)

    class FrozenClock(datetime):
        @classmethod
        def now(cls, tz: tzinfo | None = None) -> datetime:  # type: ignore[override]
            return frozen

    monkeypatch.setattr(history, "datetime", FrozenClock)
    target = tmp_path / "report.md"
    for text in ("v1", "v2", "v3", "v4"):
        safe_write_text(target, text)
    archived = sorted((tmp_path / HISTORY_DIR).glob("report.md.*"))
    assert sorted(p.read_text() for p in archived) == ["v1", "v2", "v3"]
    assert target.read_text() == "v4"


def test_hash_helpers(tmp_path: Path) -> None:
    (tmp_path / "a.txt").write_text("a")
    (tmp_path / "sub").mkdir()
    (tmp_path / "sub" / "b.txt").write_text("b")
    tree = sha256_tree(tmp_path)
    assert list(tree) == ["a.txt", "sub/b.txt"]
    assert tree["a.txt"] == sha256_bytes(b"a")
