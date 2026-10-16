# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""ICH Q3D(R2) permitted daily exposures (PDE) for elemental impurities.

PDEs in micrograms per day by route (Table A.2.1 of Q3D(R2)): oral, parenteral, inhalation.
Concentration limit (ug/g) = PDE (ug/day) / maximum daily dose (g/day), Option 1 style
calculation using the product's actual daily dose.

VERIFY against the current Q3D(R2) text: the R2 revision updated cutaneous values and some
inhalation PDEs; values here are the long-standing Table A.2.1 numbers.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass

__all__ = ["ElementalError", "ElementLimit", "ELEMENTS", "elemental_limits", "ROUTES"]

GUIDELINE = "ICH Q3D(R2) Table A.2.1"
ROUTES = ("oral", "parenteral", "inhalation")


class ElementalError(ValueError):
    """Invalid route, dose or element."""


@dataclass(frozen=True)
class ElementLimit:
    symbol: str
    name: str
    cls: str
    pde_ug_per_day: float
    concentration_ug_per_g: float
    risk_assessment: str

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


# symbol: (name, class, oral, parenteral, inhalation)
ELEMENTS: dict[str, tuple[str, str, float, float, float]] = {
    "Cd": ("Cadmium", "1", 5, 2, 3),
    "Pb": ("Lead", "1", 5, 5, 5),
    "As": ("Arsenic", "1", 15, 15, 2),
    "Hg": ("Mercury", "1", 30, 3, 1),
    "Co": ("Cobalt", "2A", 50, 5, 3),
    "V": ("Vanadium", "2A", 100, 10, 1),
    "Ni": ("Nickel", "2A", 200, 20, 6),
    "Tl": ("Thallium", "2B", 8, 8, 8),
    "Au": ("Gold", "2B", 300, 300, 3),
    "Pd": ("Palladium", "2B", 100, 10, 1),
    "Ir": ("Iridium", "2B", 100, 10, 1),
    "Os": ("Osmium", "2B", 100, 10, 1),
    "Rh": ("Rhodium", "2B", 100, 10, 1),
    "Ru": ("Ruthenium", "2B", 100, 10, 1),
    "Se": ("Selenium", "2B", 150, 80, 130),
    "Ag": ("Silver", "2B", 150, 15, 7),
    "Pt": ("Platinum", "2B", 100, 10, 1),
    "Li": ("Lithium", "3", 550, 250, 25),
    "Sb": ("Antimony", "3", 1200, 90, 20),
    "Ba": ("Barium", "3", 1400, 700, 300),
    "Mo": ("Molybdenum", "3", 3000, 1500, 10),
    "Cu": ("Copper", "3", 3000, 300, 30),
    "Sn": ("Tin", "3", 6000, 600, 60),
    "Cr": ("Chromium", "3", 11000, 1100, 3),
}

_NOTE_BASE = {
    "1": "Class 1: include in the risk assessment for all routes, whether or not added.",
    "2A": "Class 2A: include in the risk assessment for all routes (likely to occur).",
    "2B": "Class 2B: assess only if intentionally added (catalysts, reagents) or other source.",
}


def _note(cls: str, route: str) -> str:
    if cls in _NOTE_BASE:
        return _NOTE_BASE[cls]
    if route == "oral":
        return "Class 3 oral: assess only if intentionally added or other source."
    return "Class 3 parenteral/inhalation: include in the risk assessment."


def elemental_limits(
    route: str, dose_g_per_day: float, elements: list[str] | None = None
) -> list[ElementLimit]:
    """PDE and concentration limit (ug/g) per element, ordered by class then symbol."""
    if route not in ROUTES:
        raise ElementalError(f"route must be one of {', '.join(ROUTES)}; got {route!r}")
    if not dose_g_per_day > 0.0:
        raise ElementalError("dose must be a positive number (g/day)")
    idx = ROUTES.index(route) + 2
    wanted: list[str]
    if elements:
        by_lower = {s.lower(): s for s in ELEMENTS}
        wanted = []
        for e in elements:
            sym = by_lower.get(e.strip().lower())
            if sym is None:
                raise ElementalError(f"element {e!r} is not one of the 24 Q3D elements")
            if sym not in wanted:
                wanted.append(sym)
    else:
        wanted = list(ELEMENTS)
    out: list[ElementLimit] = []
    for sym in wanted:
        row = ELEMENTS[sym]
        pde = float(row[idx])
        out.append(
            ElementLimit(sym, row[0], row[1], pde, pde / dose_g_per_day, _note(row[1], route))
        )
    out.sort(key=lambda e: (e.cls, e.symbol))
    return out
