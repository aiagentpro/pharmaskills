# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""ICH Q1A(R2) stability storage conditions and minimum time-point schedule.

Climatic zones: I temperate, II subtropical/Mediterranean, III hot dry, IVa hot humid,
IVb hot and very humid. Long-term conditions follow the WHO/ICH zone convention given in the
task brief: I and II 25 C/60 % RH, III and IVa 30 C/65 % RH, IVb 30 C/75 % RH.

"permeable" is interpreted as a semi-permeable container (for example aqueous-based products
in plastic) for which Q1A(R2) uses the low-humidity conditions; water loss is the concern.
VERIFY: the intermediate condition for zone III/IVa/IVb is not required (long-term is already
30 C), and the 25 C/40 % RH accelerated condition for refrigerated semi-permeable packs.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field

__all__ = ["StabilityError", "StabilityPlan", "Condition", "stability_conditions"]

GUIDELINE = "ICH Q1A(R2) s.2.2.7 (storage conditions), s.2.2.5 (testing frequency)"
ZONES = ("I", "II", "III", "IVa", "IVb")
PACKS = ("permeable", "impermeable", "refrigerated", "frozen")
STORAGES = ("general", "refrigerator", "freezer")


class StabilityError(ValueError):
    """Invalid zone, pack or storage combination."""


@dataclass(frozen=True)
class Condition:
    label: str
    temperature_c: float
    tolerance_c: float
    rh_percent: float | None
    rh_text: str
    rh_tolerance: float | None
    minimum_months: int
    time_points_months: tuple[int, ...]
    required: str  # "always", "conditional", "case-by-case"

    def text(self) -> str:
        rh = f" / {self.rh_text}" if self.rh_text else ""
        return f"{self.temperature_c:g} C +/- {self.tolerance_c:g} C{rh}"


@dataclass(frozen=True)
class StabilityPlan:
    zone: str
    pack: str
    storage: str
    long_term: Condition
    intermediate: Condition | None
    accelerated: Condition | None
    minimum_data_at_submission: str
    photostability: str
    guideline: str = GUIDELINE
    notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


_LONG_TIMES = (0, 3, 6, 9, 12, 18, 24)


def _rh(pct: float) -> tuple[float | None, str, float | None]:
    return pct, f"{pct:g} % RH +/- 5 % RH", 5.0


def _cond(
    label: str,
    temp: float,
    tol: float,
    rh: float | None,
    months: int,
    times: tuple[int, ...],
    required: str,
    rh_text: str | None = None,
) -> Condition:  # noqa: E501
    if rh is not None:
        p, t, tl = _rh(rh)
    else:
        p, t, tl = None, rh_text or "", None
    return Condition(label, temp, tol, p, t, tl, months, times, required)


def stability_conditions(
    zone: str, pack: str = "impermeable", storage: str = "general"
) -> StabilityPlan:
    """Select Q1A(R2) conditions. Raises StabilityError on unknown or conflicting inputs."""
    if zone not in ZONES:
        raise StabilityError(f"zone must be one of {', '.join(ZONES)}; got {zone!r}")
    if pack not in PACKS:
        raise StabilityError(f"pack must be one of {', '.join(PACKS)}; got {pack!r}")
    if storage not in STORAGES:
        raise StabilityError(f"storage must be one of {', '.join(STORAGES)}; got {storage!r}")
    implied = {"refrigerated": "refrigerator", "frozen": "freezer"}.get(pack)
    if implied is not None and storage not in ("general", implied):
        raise StabilityError(f"pack {pack!r} conflicts with storage {storage!r}")
    eff = implied or storage

    notes: list[str] = []
    inter: Condition | None = None
    accel: Condition | None = None
    hot = zone in ("III", "IVa", "IVb")

    if eff == "general":
        low = pack == "permeable"
        if low:
            lt_t, lt_rh = (30.0, 35.0) if hot else (25.0, 40.0)
            notes.append(
                "Semi-permeable container: low-humidity conditions apply; water loss should be "
                "assessed (Q1A(R2) s.2.2.7.1)."
            )
        else:
            lt_t, lt_rh = (25.0, 60.0) if zone in ("I", "II") else (30.0, 65.0)
            if zone == "IVb":
                lt_rh = 75.0
        long_term = _cond("long-term", lt_t, 2.0, lt_rh, 12, _LONG_TIMES, "always")
        if low:
            accel = _cond("accelerated", 40.0, 2.0, None, 6, (0, 3, 6), "always",
                          "not more than 25 % RH")  # fmt: skip
        else:
            accel = _cond("accelerated", 40.0, 2.0, 75.0, 6, (0, 3, 6), "always")
        if lt_t == 25.0:
            ih = 35.0 if low else 65.0
            inter = _cond("intermediate", 30.0, 2.0, ih, 12, (0, 6, 9, 12), "conditional")
            notes.append(
                "Intermediate testing is needed only if significant change occurs at "
                "accelerated conditions."
            )
        else:
            notes.append(
                "Long-term at 30 C already covers the intermediate condition; no separate "
                "intermediate study."
            )
    elif eff == "refrigerator":
        long_term = _cond("long-term", 5.0, 3.0, None, 12, _LONG_TIMES, "always", "ambient RH")
        if pack == "permeable":
            accel = _cond("accelerated", 25.0, 2.0, 40.0, 6, (0, 3, 6), "always")
        else:
            accel = _cond("accelerated", 25.0, 2.0, 60.0, 6, (0, 3, 6), "always")
        notes.append(
            "If significant change occurs between 3 and 6 months at accelerated conditions, "
            "propose the retest period or shelf life from long-term data and discuss the effect "
            "of short-term excursions."
        )
    else:
        long_term = _cond("long-term", -20.0, 5.0, None, 12, _LONG_TIMES, "always", "n/a")
        notes.append(
            "No accelerated condition is defined for freezer storage; a single batch held at an "
            "elevated temperature for an appropriate period is justified case by case."
        )

    minimum = (
        "At submission: at least 12 months of long-term data and 6 months of accelerated data "
        "on at least three primary batches (two at least pilot scale); for refrigerated and "
        "frozen products, 6 months of data may be accepted for some situations per Q1A(R2) "
        "s.2.2.6 and s.2.2.7."
    )
    photo = (
        "Photostability testing on at least one primary batch is part of the stress "
        "programme per ICH Q1B; protect from light in the pack if the product is photolabile."
    )
    return StabilityPlan(zone, pack, eff, long_term,
                         inter, accel, minimum, photo, notes=notes)  # fmt: skip
