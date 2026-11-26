# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""PRISMA 2020 flow-count reconciliation for ``prisma.json``.

Schema (all counts are non-negative integers)::

    {
      "identification": {
        "databases": [{"name": "PubMed", "records": 120}],   # optional, must sum to identified
        "records_identified": 120,
        "duplicates_removed": 20
      },
      "screening": {
        "records_screened": 100, "records_excluded": 80,
        "reports_sought": 20, "reports_not_retrieved": 2
      },
      "eligibility": {
        "reports_assessed": 18, "reports_excluded": 8,
        "exclusion_reasons": {"wrong population": 5, "wrong design": 3}
      },
      "included": {"studies_included": 10}
    }

Reconciliation rules (PRISMA 2020 flow diagram, Page et al. BMJ 2021;372:n71):
identified = screened + duplicates removed; screened = excluded + sought;
sought = not retrieved + assessed; assessed = excluded with reasons + included.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


class LitInputError(ValueError):
    """The input file is unreadable or not shaped like the documented schema."""


_FIELDS: dict[str, tuple[str, ...]] = {
    "identification": ("records_identified", "duplicates_removed"),
    "screening": (
        "records_screened",
        "records_excluded",
        "reports_sought",
        "reports_not_retrieved",
    ),
    "eligibility": ("reports_assessed", "reports_excluded"),
    "included": ("studies_included",),
}


@dataclass
class PrismaReport:
    ok: bool
    empty: bool = False
    errors: list[str] = field(default_factory=list)
    equations: list[dict[str, Any]] = field(default_factory=list)
    message: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "empty": self.empty,
            "errors": self.errors,
            "equations": self.equations,
            "message": self.message,
        }


def load_prisma(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise LitInputError(f"cannot read {path}: {exc}") from exc
    except ValueError as exc:
        raise LitInputError(f"{path} is not valid JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise LitInputError("prisma.json must be a JSON object")
    return data


def _count(section: dict[str, Any], key: str, where: str, errors: list[str]) -> int | None:
    value = section.get(key)
    if value is None:
        errors.append(f"{where}.{key} is missing")
        return None
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        errors.append(f"{where}.{key} must be a non-negative integer, got {value!r}")
        return None
    return value


def check_prisma(data: dict[str, Any]) -> PrismaReport:
    errors: list[str] = []
    vals: dict[str, int] = {}
    for sec, keys in _FIELDS.items():
        section = data.get(sec)
        if not isinstance(section, dict):
            errors.append(f"section '{sec}' is missing or not an object")
            continue
        for key in keys:
            v = _count(section, key, sec, errors)
            if v is not None:
                vals[key] = v
    if errors:
        return PrismaReport(ok=False, errors=errors, message="prisma.json is incomplete")

    equations: list[dict[str, Any]] = []

    def eq(name: str, left: int, parts: list[tuple[str, int]]) -> None:
        total = sum(v for _, v in parts)
        passed = left == total
        equations.append(
            {
                "name": name,
                "left": left,
                "right": total,
                "terms": {k: v for k, v in parts},
                "passed": passed,
            }
        )
        if not passed:
            terms = " + ".join(f"{k} ({v})" for k, v in parts)
            errors.append(f"{name}: {left} != {total} = {terms}")

    eq(
        "identified = screened + duplicates removed",
        vals["records_identified"],
        [
            ("records_screened", vals["records_screened"]),
            ("duplicates_removed", vals["duplicates_removed"]),
        ],
    )
    eq(
        "screened = excluded + sought",
        vals["records_screened"],
        [
            ("records_excluded", vals["records_excluded"]),
            ("reports_sought", vals["reports_sought"]),
        ],
    )
    eq(
        "sought = not retrieved + assessed",
        vals["reports_sought"],
        [
            ("reports_not_retrieved", vals["reports_not_retrieved"]),
            ("reports_assessed", vals["reports_assessed"]),
        ],
    )
    eq(
        "assessed = excluded with reasons + included",
        vals["reports_assessed"],
        [
            ("reports_excluded", vals["reports_excluded"]),
            ("studies_included", vals["studies_included"]),
        ],
    )

    reasons = data["eligibility"].get("exclusion_reasons")
    if vals["reports_excluded"] > 0:
        if not isinstance(reasons, dict) or not reasons:
            errors.append("eligibility.exclusion_reasons is required when reports are excluded")
        else:
            bad = [k for k, v in reasons.items() if isinstance(v, bool) or not isinstance(v, int)]
            if bad:
                errors.append(f"exclusion_reasons counts must be integers: {bad}")
            elif sum(reasons.values()) != vals["reports_excluded"]:
                errors.append(
                    f"exclusion_reasons sum to {sum(reasons.values())}, "
                    f"expected reports_excluded {vals['reports_excluded']}"
                )
    dbs = data["identification"].get("databases")
    if isinstance(dbs, list) and dbs:
        total = sum(int(d.get("records", 0)) for d in dbs if isinstance(d, dict))
        if total != vals["records_identified"]:
            errors.append(
                f"databases records sum to {total}, expected records_identified "
                f"{vals['records_identified']}"
            )
    empty = vals["records_identified"] == 0
    if empty:
        if any(vals[k] for k in vals):
            errors.append("records_identified is 0 but other counts are non-zero")
        message = "no records were identified; all counts are zero and reconcile"
    else:
        message = "counts reconcile" if not errors else "counts do not reconcile"
    ok = not errors
    return PrismaReport(
        ok=ok, empty=empty and ok, errors=errors, equations=equations, message=message
    )
