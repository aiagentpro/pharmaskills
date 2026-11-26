# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""MedDRA hook: reads a user-supplied, licensed MedDRA ASCII release. Nothing is bundled.

Expected files in the directory (``$`` separated, trailing ``$``):

- ``llt.asc``: llt_code$llt_name$pt_code$...
- ``pt.asc``: pt_code$pt_name$null$primary_soc_code$...
- ``mdhier.asc`` (optional): pt_code$hlt_code$hlgt_code$soc_code$pt_name$hlt_name$hlgt_name$
  soc_name$soc_abbrev$null$pt_soc_code$primary_soc_fg$ - used for the primary SOC name.
- ``hlt_pt.asc`` (optional): hlt_code$pt_code$ - counted only.

Verify the column order against the MedDRA release you use (documented in the MedDRA
Distribution File Format Document).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from pharmaskills.config import Settings


class MeddraError(RuntimeError):
    pass


@dataclass(frozen=True)
class MeddraCoding:
    llt_code: str
    llt_name: str
    pt_code: str
    pt_name: str
    match: str  # exact | case-insensitive
    soc_name: str = ""


@dataclass
class MeddraDictionary:
    llts: dict[str, tuple[str, str]] = field(default_factory=dict)  # name -> (code, pt_code)
    pts: dict[str, str] = field(default_factory=dict)  # pt_code -> name
    pt_names: dict[str, str] = field(default_factory=dict)  # pt name -> pt_code
    soc: dict[str, str] = field(default_factory=dict)  # pt_code -> primary SOC name
    _folded: dict[str, str] = field(default_factory=dict)  # casefolded llt name -> llt name
    hlt_pt_links: int = 0

    def _finish(self) -> None:
        self._folded = {}
        for name in sorted(self.llts):
            self._folded.setdefault(name.casefold(), name)

    def code_term(self, verbatim: str) -> MeddraCoding | None:
        """Code a verbatim term to LLT and PT: exact match first, then case-insensitive."""
        text = verbatim.strip()
        if not text:
            return None
        name = text if text in self.llts else None
        match = "exact"
        if name is None:
            name = self._folded.get(text.casefold())
            match = "case-insensitive"
        if name is None:
            return None
        llt_code, pt_code = self.llts[name]
        pt_name = self.pts.get(pt_code)
        if pt_name is None:
            return None
        return MeddraCoding(llt_code, name, pt_code, pt_name, match, self.soc.get(pt_code, ""))


def _rows(path: Path) -> list[list[str]]:
    text = path.read_text(encoding="latin-1")
    return [ln.rstrip("\r\n").split("$") for ln in text.splitlines() if ln.strip()]


def load_meddra(path: Path | str) -> MeddraDictionary:
    """Load llt.asc and pt.asc (required) and mdhier.asc, hlt_pt.asc (optional)."""
    base = Path(path)
    llt_file, pt_file = base / "llt.asc", base / "pt.asc"
    if not llt_file.is_file() or not pt_file.is_file():
        raise MeddraError(f"llt.asc and pt.asc are required in {base}")
    d = MeddraDictionary()
    for row in _rows(pt_file):
        if len(row) >= 2:
            d.pts[row[0]] = row[1]
            d.pt_names[row[1]] = row[0]
    for row in _rows(llt_file):
        if len(row) >= 3:
            d.llts[row[1]] = (row[0], row[2])
    hier = base / "mdhier.asc"
    if hier.is_file():
        for row in _rows(hier):
            if len(row) >= 12 and row[11].strip().upper() == "Y":
                d.soc[row[0]] = row[7]
    hlt = base / "hlt_pt.asc"
    if hlt.is_file():
        d.hlt_pt_links = len(_rows(hlt))
    d._finish()
    return d


def load_configured(settings: Settings) -> MeddraDictionary | None:
    """Load the dictionary at ``settings.dictionaries.meddra_path``; None when not configured."""
    p = settings.dictionaries.meddra_path.strip()
    return load_meddra(p) if p else None
