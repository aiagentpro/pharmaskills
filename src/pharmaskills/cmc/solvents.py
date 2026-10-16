# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""ICH Q3C(R8) residual solvent limits.

Class 1 (avoid): concentration limits in ppm, Table 1. Class 2: PDE mg/day, Table 2. Class 3:
50 mg/day or less, Table 3 (no health-based exposure limit needed at that level).
Option 1 concentration = PDE (mg/day) * 1000 / 10 g/day, in ppm. Option 2 uses the actual
maximum daily dose of the product: PDE * 1000 / dose (g/day).

VERIFY: methylisobutylketone (class 2 at 45 mg/day in R8, class 3 in older revisions),
triethylamine (3.2 mg/day), 2-methyltetrahydrofuran, cyclopentyl methyl ether and tert-butyl
alcohol (PDEs added in R8 Appendix) should be checked against the current guideline text.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass

__all__ = ["SolventError", "SolventLimit", "solvent_limit", "known_solvents"]

GUIDELINE = "ICH Q3C(R8)"
OPTION1_DOSE_G = 10.0


class SolventError(ValueError):
    """Unknown solvent or invalid dose."""


@dataclass(frozen=True)
class SolventLimit:
    name: str
    solvent_class: int
    pde_mg_per_day: float | None
    option1_ppm: float
    option2_ppm: float | None
    dose_g_per_day: float | None
    avoid: bool
    guideline: str
    note: str

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


# name -> (class, PDE mg/day or None for class 1, class-1 ppm or None)
_CLASS1: dict[str, float] = {
    "benzene": 2.0,
    "carbon tetrachloride": 4.0,
    "1,2-dichloroethane": 5.0,
    "1,1-dichloroethene": 8.0,
    "1,1,1-trichloroethane": 1500.0,
}
_CLASS1_NOTE = {
    "benzene": "carcinogen",
    "carbon tetrachloride": "toxic and environmental hazard",
    "1,2-dichloroethane": "toxic",
    "1,1-dichloroethene": "toxic",
    "1,1,1-trichloroethane": "environmental hazard",
}

_CLASS2: dict[str, float] = {
    "acetonitrile": 4.1,
    "chlorobenzene": 3.6,
    "chloroform": 0.6,
    "cumene": 0.7,
    "cyclohexane": 38.8,
    "1,2-dichloroethene": 18.7,
    "dichloromethane": 6.0,
    "1,2-dimethoxyethane": 1.0,
    "n,n-dimethylacetamide": 10.9,
    "n,n-dimethylformamide": 8.8,
    "1,4-dioxane": 3.8,
    "2-ethoxyethanol": 1.6,
    "ethylene glycol": 6.2,
    "formamide": 2.2,
    "hexane": 2.9,
    "methanol": 30.0,
    "2-methoxyethanol": 0.5,
    "methylbutylketone": 0.5,
    "methylcyclohexane": 11.8,
    "methylisobutylketone": 45.0,
    "n-methylpyrrolidone": 5.3,
    "nitromethane": 0.5,
    "pyridine": 2.0,
    "sulfolane": 1.6,
    "tetralin": 1.0,
    "tetrahydrofuran": 7.2,
    "toluene": 8.9,
    "1,1,2-trichloroethene": 0.8,
    "triethylamine": 3.2,
    "xylene": 21.7,
}

_CLASS3: tuple[str, ...] = (
    "acetic acid",
    "acetone",
    "anisole",
    "1-butanol",
    "2-butanol",
    "butyl acetate",
    "tert-butyl methyl ether",
    "dimethyl sulfoxide",
    "ethanol",
    "ethyl acetate",
    "ethyl ether",
    "ethyl formate",
    "formic acid",
    "heptane",
    "isobutyl acetate",
    "isopropyl acetate",
    "methyl acetate",
    "3-methyl-1-butanol",
    "methylethylketone",
    "2-methyl-1-propanol",
    "pentane",
    "1-pentanol",
    "1-propanol",
    "2-propanol",
    "propyl acetate",
)
# Class 3 solvents with an individual (lower) PDE in the R8 appendix; flagged VERIFY above.
_CLASS3_OWN_PDE: dict[str, float] = {
    "2-methyltetrahydrofuran": 50.0,
    "cyclopentyl methyl ether": 15.0,
    "tert-butyl alcohol": 35.0,
}

_ALIASES = {
    "dcm": "dichloromethane",
    "methylene chloride": "dichloromethane",
    "dmso": "dimethyl sulfoxide",
    "dmf": "n,n-dimethylformamide",
    "dimethylformamide": "n,n-dimethylformamide",
    "dmac": "n,n-dimethylacetamide",
    "dimethylacetamide": "n,n-dimethylacetamide",
    "nmp": "n-methylpyrrolidone",
    "thf": "tetrahydrofuran",
    "mek": "methylethylketone",
    "methyl ethyl ketone": "methylethylketone",
    "mibk": "methylisobutylketone",
    "methyl isobutyl ketone": "methylisobutylketone",
    "isopropanol": "2-propanol",
    "isopropyl alcohol": "2-propanol",
    "ipa": "2-propanol",
    "etoh": "ethanol",
    "meoh": "methanol",
    "mecn": "acetonitrile",
    "acn": "acetonitrile",
    "etoac": "ethyl acetate",
    "ethyl alcohol": "ethanol",
    "mtbe": "tert-butyl methyl ether",
    "methyl tert-butyl ether": "tert-butyl methyl ether",
    "diethyl ether": "ethyl ether",
    "ether": "ethyl ether",
    "tce": "1,1,2-trichloroethene",
    "trichloroethylene": "1,1,2-trichloroethene",
    "dioxane": "1,4-dioxane",
    "dce": "1,2-dichloroethane",
    "ccl4": "carbon tetrachloride",
    "tetrachloromethane": "carbon tetrachloride",
    "n-heptane": "heptane",
    "n-hexane": "hexane",
    "n-propanol": "1-propanol",
    "n-butanol": "1-butanol",
    "dimethoxyethane": "1,2-dimethoxyethane",
    "dme": "1,2-dimethoxyethane",
    "2-methf": "2-methyltetrahydrofuran",
    "cpme": "cyclopentyl methyl ether",
    "tert-butanol": "tert-butyl alcohol",
    "t-butanol": "tert-butyl alcohol",
    "tert-butyl alcohol": "tert-butyl alcohol",
    "methyl butyl ketone": "methylbutylketone",
    "ethylene dichloride": "1,2-dichloroethane",
}


def _canon(name: str) -> str:
    key = " ".join(name.strip().lower().split())
    return _ALIASES.get(key, key)


def known_solvents() -> dict[int, list[str]]:
    return {
        1: sorted(_CLASS1),
        2: sorted(_CLASS2),
        3: sorted([*_CLASS3, *_CLASS3_OWN_PDE]),
    }


def solvent_limit(name: str, dose_g_per_day: float | None = None) -> SolventLimit:
    """Look up a solvent. Raises SolventError if unknown or the dose is not positive."""
    if dose_g_per_day is not None and not dose_g_per_day > 0.0:
        raise SolventError("dose must be a positive number (g/day)")
    key = _canon(name)
    if not key:
        raise SolventError("solvent name is empty")

    if key in _CLASS1:
        ppm = _CLASS1[key]
        return SolventLimit(
            key, 1, None, ppm, None, dose_g_per_day, True, f"{GUIDELINE} Table 1",
            f"Class 1: solvent to be avoided ({_CLASS1_NOTE[key]}). Limit applies only if use is "
            "unavoidable and justified by a risk-benefit assessment.",
        )  # fmt: skip

    pde: float | None = None
    cls = 0
    if key in _CLASS2:
        pde, cls = _CLASS2[key], 2
    elif key in _CLASS3_OWN_PDE:
        pde, cls = _CLASS3_OWN_PDE[key], 3
    elif key in _CLASS3:
        pde, cls = 50.0, 3
    if pde is None:
        raise SolventError(
            f"solvent {name!r} not found in the ICH Q3C(R8) tables held by this tool; "
            "check the name or the guideline Appendix 4 (not covered)"
        )
    opt1 = pde * 1000.0 / OPTION1_DOSE_G
    opt2 = pde * 1000.0 / dose_g_per_day if dose_g_per_day is not None else None
    table = "Table 2" if cls == 2 else "Table 3"
    note = (
        "Class 2: limit the amount in drug products." if cls == 2
        else "Class 3: low toxic potential; 50 mg/day or less is acceptable without justification."
    )  # fmt: skip
    return SolventLimit(
        key, cls, pde, opt1, opt2, dose_g_per_day, False, f"{GUIDELINE} {table}", note
    )
