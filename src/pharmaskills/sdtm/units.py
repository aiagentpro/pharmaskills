# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""Laboratory unit conversion to standard (SI) units for the 30 most common analytes.

Each conversion is ``std = value * factor + offset``. Factors come from standard public
conversion references (molar masses and conventional SI conversion factors) and are covered by
unit tests against hand-computed values. Standard units use CDISC submission values.
"""

from __future__ import annotations

from dataclasses import dataclass

_UNIT_ALIASES = {
    "mg/dl": "mg/dL",
    "g/dl": "g/dL",
    "mmol/l": "mmol/L",
    "umol/l": "umol/L",
    "µmol/l": "umol/L",
    "μmol/l": "umol/L",
    "u/l": "U/L",
    "iu/l": "IU/L",
    "meq/l": "mEq/L",
    "g/l": "g/L",
    "mg/l": "mg/L",
    "ukat/l": "ukat/L",
    "10^9/l": "10^9/L",
    "10*9/l": "10^9/L",
    "10^3/ul": "10^3/uL",
    "10*3/ul": "10^3/uL",
    "10^12/l": "10^12/L",
    "10^6/ul": "10^6/uL",
    "10*6/ul": "10^6/uL",
    "mmol/mol": "mmol/mol",
    "%": "%",
    "l/l": "L/L",
    "fraction": "L/L",
}


def normalize_unit(unit: str | None) -> str | None:
    if unit is None:
        return None
    s = str(unit).strip()
    if not s:
        return None
    return _UNIT_ALIASES.get(s.lower(), s)


@dataclass(frozen=True)
class Analyte:
    code: str
    std_unit: str
    # original unit -> (factor, offset)
    conversions: dict[str, tuple[float, float]]


def _a(code: str, std: str, conv: dict[str, tuple[float, float]]) -> Analyte:
    merged = {std: (1.0, 0.0)}
    merged.update(conv)
    return Analyte(code, std, merged)


ANALYTES: dict[str, Analyte] = {
    a.code: a
    for a in [
        _a("GLUC", "mmol/L", {"mg/dL": (1 / 18.016, 0.0)}),
        _a("CHOL", "mmol/L", {"mg/dL": (1 / 38.67, 0.0)}),
        _a("HDL", "mmol/L", {"mg/dL": (1 / 38.67, 0.0)}),
        _a("LDL", "mmol/L", {"mg/dL": (1 / 38.67, 0.0)}),
        _a("TRIG", "mmol/L", {"mg/dL": (1 / 88.57, 0.0)}),
        _a("CREAT", "umol/L", {"mg/dL": (88.4, 0.0)}),
        _a("UREA", "mmol/L", {"mg/dL": (0.357, 0.0)}),
        _a("BILI", "umol/L", {"mg/dL": (17.104, 0.0)}),
        _a("ALB", "g/L", {"g/dL": (10.0, 0.0)}),
        _a("PROT", "g/L", {"g/dL": (10.0, 0.0)}),
        _a("HGB", "g/L", {"g/dL": (10.0, 0.0), "mmol/L": (16.114, 0.0)}),
        _a("HCT", "%", {"L/L": (100.0, 0.0)}),
        _a("WBC", "10^9/L", {"10^3/uL": (1.0, 0.0)}),
        _a("PLAT", "10^9/L", {"10^3/uL": (1.0, 0.0)}),
        _a("RBC", "10^12/L", {"10^6/uL": (1.0, 0.0)}),
        _a("SODIUM", "mmol/L", {"mEq/L": (1.0, 0.0)}),
        _a("K", "mmol/L", {"mEq/L": (1.0, 0.0)}),
        _a("CL", "mmol/L", {"mEq/L": (1.0, 0.0)}),
        _a("BICARB", "mmol/L", {"mEq/L": (1.0, 0.0)}),
        _a("CA", "mmol/L", {"mg/dL": (1 / 4.008, 0.0)}),
        _a("PHOS", "mmol/L", {"mg/dL": (1 / 3.097, 0.0)}),
        _a("MG", "mmol/L", {"mg/dL": (1 / 2.431, 0.0)}),
        _a("URATE", "umol/L", {"mg/dL": (59.48, 0.0)}),
        _a("ALT", "U/L", {"IU/L": (1.0, 0.0), "ukat/L": (60.0, 0.0)}),
        _a("AST", "U/L", {"IU/L": (1.0, 0.0), "ukat/L": (60.0, 0.0)}),
        _a("ALP", "U/L", {"IU/L": (1.0, 0.0), "ukat/L": (60.0, 0.0)}),
        _a("GGT", "U/L", {"IU/L": (1.0, 0.0), "ukat/L": (60.0, 0.0)}),
        _a("LDH", "U/L", {"IU/L": (1.0, 0.0), "ukat/L": (60.0, 0.0)}),
        _a("CRP", "mg/L", {"mg/dL": (10.0, 0.0)}),
        _a("HBA1C", "%", {"mmol/mol": (0.09148, 2.152)}),
        # vital signs (keyed by VSTESTCD)
        _a("SYSBP", "mmHg", {}),
        _a("DIABP", "mmHg", {}),
        _a("PULSE", "beats/min", {}),
        _a("TEMP", "C", {"F": (5 / 9, -160 / 9)}),
        _a("WEIGHT", "kg", {"LB": (0.45359237, 0.0), "lb": (0.45359237, 0.0)}),
        _a("HEIGHT", "cm", {"in": (2.54, 0.0), "IN": (2.54, 0.0)}),
    ]
}


class UnitConversionError(ValueError):
    pass


def standard_unit(test: str) -> str | None:
    a = ANALYTES.get(test.upper())
    return a.std_unit if a else None


def convert(test: str, value: float, unit: str | None) -> tuple[float, str]:
    """Convert to the standard unit; raises when the test or the unit is unknown."""
    analyte = ANALYTES.get(test.upper())
    if analyte is None:
        raise UnitConversionError(f"no conversion table for test {test!r}")
    norm = normalize_unit(unit)
    if norm is None:
        raise UnitConversionError(f"missing unit for {test}")
    if norm not in analyte.conversions:
        raise UnitConversionError(f"no conversion from {norm!r} to {analyte.std_unit!r} for {test}")
    factor, offset = analyte.conversions[norm]
    return float(f"{value * factor + offset:.6g}"), analyte.std_unit
