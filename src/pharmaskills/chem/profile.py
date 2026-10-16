# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""Deterministic small-molecule profile: descriptors, rule filters and structural alerts.

Outputs are screening flags for human review. They are not claims of safety or efficacy.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from rdkit import Chem
from rdkit import RDLogger as _RDLogger
from rdkit.Chem import QED as _QED
from rdkit.Chem import Crippen as _Crippen
from rdkit.Chem import Descriptors as _Descriptors
from rdkit.Chem import Lipinski as _Lipinski
from rdkit.Chem import rdMolDescriptors
from rdkit.Chem.FilterCatalog import FilterCatalog, FilterCatalogParams

from pharmaskills.chem.hazard import HazardResult, screen_mol

__all__ = [
    "ChemError",
    "MolInput",
    "load_inputs",
    "parse_smiles",
    "structural_alerts",
    "profile_mol",
    "guard_and_profile",
]

# RDKit ships no type stubs; treat these modules as dynamic.
RDLogger: Any = _RDLogger
QED: Any = _QED
Crippen: Any = _Crippen
Descriptors: Any = _Descriptors
Lipinski: Any = _Lipinski
RDLogger.DisableLog("rdApp.*")

LIPINSKI = {"mw": 500.0, "logp": 5.0, "hbd": 5, "hba": 10}  # Lipinski 2001
VEBER = {"rotatable_bonds": 10, "tpsa": 140.0}  # Veber 2002


class ChemError(ValueError):
    """Invalid chemical input."""


@dataclass
class MolInput:
    index: int
    smiles: str
    name: str = ""
    mol: Any = None
    error: str = ""


_CATALOGS: dict[str, FilterCatalog] = {}


def _catalog(kind: str) -> FilterCatalog:
    if kind not in _CATALOGS:
        params = FilterCatalogParams()
        params.AddCatalog(getattr(FilterCatalogParams.FilterCatalogs, kind))
        _CATALOGS[kind] = FilterCatalog(params)
    return _CATALOGS[kind]


def parse_smiles(smiles: str) -> Any:
    """Parse a SMILES string, raising ChemError when empty or invalid."""
    text = smiles.strip()
    if not text:
        raise ChemError("empty SMILES")
    mol = Chem.MolFromSmiles(text)
    if mol is None:
        raise ChemError(f"invalid SMILES: {text!r}")
    return mol


def load_inputs(smiles: str | None, file: Path | None) -> list[MolInput]:
    """Collect molecules from --smiles or a .smi/.sdf file. Invalid entries carry an error."""
    out: list[MolInput] = []
    if smiles is not None and file is not None:
        raise ChemError("give either --smiles or --file, not both")
    if smiles is not None:
        mi = MolInput(0, smiles.strip())
        try:
            mi.mol = parse_smiles(smiles)
        except ChemError as exc:
            mi.error = str(exc)
        return [mi]
    if file is None:
        raise ChemError("one of --smiles or --file is required")
    if not file.exists():
        raise ChemError(f"file not found: {file}")
    suffix = file.suffix.lower()
    if suffix == ".sdf":
        sup = Chem.SDMolSupplier(str(file))
        for i, m in enumerate(sup):
            if m is None:
                out.append(MolInput(i, "", error=f"record {i + 1}: unreadable SDF record"))
            else:
                name = m.GetProp("_Name") if m.HasProp("_Name") else ""
                out.append(MolInput(i, Chem.MolToSmiles(m), name, m))
    elif suffix in (".smi", ".smiles", ".txt"):
        i = 0
        for line in file.read_text().splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split(None, 1)
            mi = MolInput(i, parts[0], parts[1].strip() if len(parts) > 1 else "")
            try:
                mi.mol = parse_smiles(parts[0])
            except ChemError as exc:
                mi.error = str(exc)
            out.append(mi)
            i += 1
    else:
        raise ChemError(f"unsupported file type {suffix!r}; use .smi or .sdf")
    if not out:
        raise ChemError(f"no molecules found in {file}")
    return out


def structural_alerts(mol: Any) -> list[dict[str, str]]:
    """PAINS A/B/C and Brenk alerts. Each hit: family, description."""
    hits: list[dict[str, str]] = []
    for family, attr in (
        ("PAINS_A", "PAINS_A"),
        ("PAINS_B", "PAINS_B"),
        ("PAINS_C", "PAINS_C"),
        ("BRENK", "BRENK"),
    ):
        seen: set[str] = set()
        for entry in _catalog(attr).GetMatches(mol):
            desc = str(entry.GetDescription())
            if desc not in seen:
                seen.add(desc)
                hits.append({"family": family, "description": desc})
    return hits


def profile_mol(mol: Any, with_qed: bool = True) -> dict[str, Any]:
    """Compute descriptors, rule results, alerts and developability flags."""
    mw = float(Descriptors.MolWt(mol))
    logp = float(Crippen.MolLogP(mol))
    tpsa = float(rdMolDescriptors.CalcTPSA(mol))
    hbd = int(Lipinski.NumHDonors(mol))
    hba = int(Lipinski.NumHAcceptors(mol))
    rot = int(rdMolDescriptors.CalcNumRotatableBonds(mol))
    violations: list[str] = []
    if mw > LIPINSKI["mw"]:
        violations.append("mw>500")
    if logp > LIPINSKI["logp"]:
        violations.append("clogp>5")
    if hbd > LIPINSKI["hbd"]:
        violations.append("hbd>5")
    if hba > LIPINSKI["hba"]:
        violations.append("hba>10")
    veber_ok = rot <= VEBER["rotatable_bonds"] and tpsa <= VEBER["tpsa"]
    alerts = structural_alerts(mol)
    charge = int(Chem.GetFormalCharge(mol))
    flags: list[dict[str, str]] = []
    if len(violations) >= 2:
        flags.append({"code": "LIPINSKI_2PLUS", "severity": "review",
                      "detail": f"{len(violations)} rule-of-five violations"})  # fmt: skip
    elif violations:
        flags.append({"code": "LIPINSKI_1", "severity": "info", "detail": violations[0]})
    if not veber_ok:
        flags.append({"code": "VEBER_FAIL", "severity": "review",
                      "detail": f"rotatable_bonds={rot}, tpsa={tpsa:.1f}"})  # fmt: skip
    pains = [a for a in alerts if a["family"].startswith("PAINS")]
    brenk = [a for a in alerts if a["family"] == "BRENK"]
    if pains:
        flags.append({"code": "PAINS_ALERT", "severity": "review",
                      "detail": "; ".join(a["description"] for a in pains)})  # fmt: skip
    if brenk:
        flags.append({"code": "BRENK_ALERT", "severity": "info",
                      "detail": "; ".join(a["description"] for a in brenk)})  # fmt: skip
    if charge != 0:
        flags.append(
            {"code": "NET_CHARGE", "severity": "info", "detail": f"formal charge {charge}"}
        )
    data: dict[str, Any] = {
        "mw": round(mw, 3),
        "clogp": round(logp, 3),
        "tpsa": round(tpsa, 2),
        "hbd": hbd,
        "hba": hba,
        "rotatable_bonds": rot,
        "heavy_atoms": int(mol.GetNumHeavyAtoms()),
        "rings": int(rdMolDescriptors.CalcNumRings(mol)),
        "formal_charge": charge,
        "lipinski_violations": len(violations),
        "lipinski_detail": violations,
        "veber_pass": veber_ok,
        "alerts": alerts,
        "flags": flags,
        "interpretation": "Screening flags for expert review; not a statement of safety.",
    }
    if with_qed:
        data["qed"] = round(float(QED.qed(mol)), 3)
    return data


def guard_and_profile(
    inputs: list[MolInput], alerts_only: bool = False
) -> tuple[bool, list[dict[str, Any]], HazardResult]:
    """Screen all inputs first. If any is refused, return (False, [], result) with no data."""
    combined = HazardResult()
    for mi in inputs:
        if mi.mol is None:
            continue
        res = screen_mol(mi.mol, mi.name)
        if res.refused:
            combined.refused = True
            combined.reasons.extend(res.reasons)
        combined.warnings.extend(res.warnings)
    if combined.refused:
        return False, [], combined
    rows: list[dict[str, Any]] = []
    for mi in inputs:
        row: dict[str, Any] = {"index": mi.index, "name": mi.name, "smiles": mi.smiles}
        if mi.mol is None:
            row["error"] = mi.error
        elif alerts_only:
            row["alerts"] = structural_alerts(mi.mol)
        else:
            row.update(profile_mol(mi.mol))
        rows.append(row)
    return True, rows, combined
