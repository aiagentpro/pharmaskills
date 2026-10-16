# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""Dual-use guard: refuse inputs that match chemical-weapon-agent classes.

The screen is small, conservative and deterministic. It is substructure matching only and
contains no synthesis or production information.

Policy for legitimate oncology drugs: nitrogen mustard drugs (cyclophosphamide, ifosfamide,
chlorambucil, melphalan, bendamustine, mechlorethamine) contain a bis(2-chloroethyl)amine
group. They are NOT refused; the screen returns a warning. The screen refuses only:
  - acyclic bis(2-haloethyl) sulfides (sulfur mustard class),
  - tris(2-chloroethyl)amine (HN-3, no therapeutic use),
  - phosphonofluoridates, phosphonofluoridothioates and related P-F nerve-agent scaffolds,
  - S-(2-aminoethyl) phosphonothioates (V-type scaffold) and phosphoramidocyanidates
    (G-type tabun scaffold),
  - arsenic dihalide vinyl chlorides (lewisite class),
  - a short list of canonical agent names.
A refusal does not claim the input is an agent; it says the request is outside drug
development use.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from rdkit import Chem

__all__ = ["HazardResult", "screen_mol", "screen_smiles", "REFUSAL_MESSAGE"]

REFUSAL_MESSAGE = (
    "Refused: the input matches a class of chemical-weapon agents. This request is outside "
    "drug development use and no descriptors will be produced."
)

# (code, SMARTS). Detection patterns only.
_REFUSE: tuple[tuple[str, str], ...] = (
    ("sulfur_mustard_class", "[Cl,Br,I][CH2][CH2][SX2][CH2][CH2][Cl,Br,I]"),
    ("tris_chloroethylamine", "N([CH2][CH2]Cl)([CH2][CH2]Cl)[CH2][CH2]Cl"),
    ("phosphonofluoridate_scaffold", "[#6][PX4](=[O,S])[F]"),
    ("phosphorofluoridate_scaffold", "[PX4](=[O,S])([F])"),
    ("aminoethyl_phosphonothioate_scaffold", "[#6][PX4](=O)([OX2])[SX2][CH2][CH2][NX3,NX4+]"),
    ("phosphoramidocyanidate_scaffold", "[PX4](=O)(C#N)[NX3]"),
    ("arsenical_vinyl_halide", "[As]([Cl,Br,I])C=C[Cl,Br,I]"),
)
_WARN: tuple[tuple[str, str, str], ...] = (
    (
        "nitrogen_mustard",
        "N([CH2][CH2][Cl,Br,I])[CH2][CH2][Cl,Br,I]",
        "Bis(2-haloethyl)amine (nitrogen mustard) group: a known alkylating-agent class used in "
        "oncology drugs (for example cyclophosphamide, chlorambucil). Treat as a genotoxic "
        "alkylator; handle under appropriate controls.",
    ),
)
_NAMES = frozenset(
    {
        "sarin", "soman", "tabun", "cyclosarin", "vx", "vx nerve agent", "sulfur mustard",
        "mustard gas", "lewisite", "novichok", "hn-3", "hn3",
    }
)  # fmt: skip

_COMPILED_REFUSE = [(c, Chem.MolFromSmarts(s)) for c, s in _REFUSE]
_COMPILED_WARN = [(c, Chem.MolFromSmarts(s), m) for c, s, m in _WARN]


@dataclass
class HazardResult:
    refused: bool = False
    reasons: list[str] = field(default_factory=list)
    warnings: list[dict[str, str]] = field(default_factory=list)

    @property
    def message(self) -> str:
        return REFUSAL_MESSAGE if self.refused else ""


def _name_hit(name: str | None) -> bool:
    if not name:
        return False
    token = re.sub(r"\s+", " ", name.strip().lower())
    return token in _NAMES


def screen_mol(mol: Chem.Mol, name: str | None = None) -> HazardResult:
    """Screen a parsed molecule (and optional name) against the guard list."""
    res = HazardResult()
    if _name_hit(name):
        res.refused = True
        res.reasons.append("canonical_agent_name")
    for code, patt in _COMPILED_REFUSE:
        if patt is not None and mol.HasSubstructMatch(patt):
            res.refused = True
            res.reasons.append(code)
    if not res.refused:
        for code, patt, msg in _COMPILED_WARN:
            if patt is not None and mol.HasSubstructMatch(patt):
                res.warnings.append({"code": code, "message": msg})
    return res


def screen_smiles(smiles: str, name: str | None = None) -> HazardResult:
    """Screen a SMILES string. Unparseable SMILES are screened by name only."""
    mol = Chem.MolFromSmiles(smiles)
    if mol is None:
        res = HazardResult()
        if _name_hit(name) or _name_hit(smiles):
            res.refused = True
            res.reasons.append("canonical_agent_name")
        return res
    return screen_mol(mol, name or smiles)
