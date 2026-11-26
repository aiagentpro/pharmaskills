# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""ICH Q3A(R2) and Q3B(R2) impurity thresholds from the maximum daily dose.

Tables are numeric limits only (Q3A(R2) Attachment 1, Q3B(R2) Attachment 1 and 2). Each band
carries a percentage limit and, where the guideline says "or X TDI, whichever is lower", a
total daily intake (TDI) limit in micrograms. The lower of the two, expressed as a percentage
of the dose, is the effective threshold.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass

__all__ = ["ThresholdError", "ThresholdSet", "Threshold", "impurity_thresholds"]

SUBSTANCE_GUIDELINE = "ICH Q3A(R2) Attachment 1"
PRODUCT_GUIDELINE = (
    "ICH Q3B(R2) Attachment 1 (reporting), Attachment 2 (identification, qualification)"
)


class ThresholdError(ValueError):
    """Invalid input for a threshold calculation."""


@dataclass(frozen=True)
class Threshold:
    name: str
    percent: float
    tdi_ug: float | None  # "or this TDI, whichever is lower"; None when only a percentage applies
    effective_percent: float
    effective_tdi_ug: float
    applies: str  # "percent", "tdi" or "percent_only"
    band: str


@dataclass(frozen=True)
class ThresholdSet:
    kind: str
    dose_g_per_day: float
    guideline: str
    reporting: Threshold
    identification: Threshold
    qualification: Threshold
    note: str

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


def _make(name: str, band: str, percent: float, tdi_ug: float | None, dose_g: float) -> Threshold:
    dose_ug = dose_g * 1_000_000.0
    pct_as_ug = percent / 100.0 * dose_ug
    if tdi_ug is None:
        return Threshold(name, percent, None, percent, pct_as_ug, "percent_only", band)
    tdi_pct = tdi_ug / dose_ug * 100.0
    if tdi_ug < pct_as_ug:
        return Threshold(name, percent, tdi_ug, tdi_pct, tdi_ug, "tdi", band)
    return Threshold(name, percent, tdi_ug, percent, pct_as_ug, "percent", band)


def _substance(dose_g: float) -> ThresholdSet:
    # Q3A(R2) Attachment 1. Identification and qualification: 0.10 % / 0.15 % or 1.0 mg TDI
    # (whichever is lower) up to 2 g/day; 0.05 % above 2 g/day.
    if dose_g <= 2.0:
        band = "maximum daily dose <= 2 g/day"
        rep = _make("reporting", band, 0.05, None, dose_g)
        ident = _make("identification", band, 0.10, 1000.0, dose_g)
        qual = _make("qualification", band, 0.15, 1000.0, dose_g)
    else:
        band = "maximum daily dose > 2 g/day"
        rep = _make("reporting", band, 0.03, None, dose_g)
        ident = _make("identification", band, 0.05, None, dose_g)
        qual = _make("qualification", band, 0.05, None, dose_g)
    return ThresholdSet(
        "substance",
        dose_g,
        SUBSTANCE_GUIDELINE,
        rep,
        ident,
        qual,
        "Lower thresholds can be appropriate for unusually toxic impurities (Q3A(R2) s.5.2).",
    )


# Q3B(R2) Attachment 2: (upper bound in mg, inclusive, band label, percent, TDI in ug).
_PRODUCT_IDENT = (
    (1.0, "< 1 mg", 1.0, 5.0, False),
    (10.0, "1 mg - 10 mg", 0.5, 20.0, True),
    (2000.0, "> 10 mg - 2 g", 0.2, 2000.0, True),
)
_PRODUCT_QUAL = (
    (10.0, "< 10 mg", 1.0, 50.0, False),
    (100.0, "10 mg - 100 mg", 0.5, 200.0, True),
    (2000.0, "> 100 mg - 2 g", 0.2, 3000.0, True),
)


def _band(
    table: tuple[tuple[float, str, float, float, bool], ...], dose_mg: float
) -> tuple[str, float, float | None]:
    for upper, label, pct, tdi, inclusive in table:
        # the "< X mg" bands are exclusive at X; "X - Y" bands are inclusive at Y
        if (dose_mg <= upper) if inclusive else (dose_mg < upper):
            return label, pct, tdi
    return "", 0.0, None


def _product(dose_g: float) -> ThresholdSet:
    dose_mg = dose_g * 1000.0
    rep_pct = 0.1 if dose_g <= 1.0 else 0.05
    rep_band = "maximum daily dose <= 1 g" if dose_g <= 1.0 else "maximum daily dose > 1 g"
    rep = _make("reporting", rep_band, rep_pct, None, dose_g)
    if dose_g > 2.0:
        ident = _make("identification", "> 2 g", 0.10, None, dose_g)
        qual = _make("qualification", "> 2 g", 0.15, None, dose_g)
    else:
        label, pct, tdi = _band(_PRODUCT_IDENT, dose_mg)
        ident = _make("identification", label, pct, tdi, dose_g)
        label, pct, tdi = _band(_PRODUCT_QUAL, dose_mg)
        qual = _make("qualification", label, pct, tdi, dose_g)
    return ThresholdSet(
        "product",
        dose_g,
        PRODUCT_GUIDELINE,
        rep,
        ident,
        qual,
        "Thresholds apply to degradation products in the drug product (Q3B(R2) s.2).",
    )


def impurity_thresholds(dose_g_per_day: float, kind: str = "substance") -> ThresholdSet:
    """Return reporting, identification and qualification thresholds for a daily dose."""
    if not dose_g_per_day > 0.0 or dose_g_per_day != dose_g_per_day:
        raise ThresholdError("dose must be a positive number (g/day)")
    if kind == "substance":
        return _substance(dose_g_per_day)
    if kind == "product":
        return _product(dose_g_per_day)
    raise ThresholdError(f"kind must be 'substance' or 'product', got {kind!r}")
