# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""ICH E2D / EU GVP Module VI.B minimum criteria for a valid individual case."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from pharmaskills.safety import SAFETY_NOTE
from pharmaskills.safety.case import Case, blank


@dataclass
class Criterion:
    name: str
    met: bool
    reason: str


@dataclass
class CriteriaResult:
    valid: bool
    criteria: list[Criterion] = field(default_factory=list)
    message: str = ""
    note: str = SAFETY_NOTE

    @property
    def missing(self) -> list[str]:
        return [c.name for c in self.criteria if not c.met]

    def to_dict(self) -> dict[str, Any]:
        return {
            "valid": self.valid,
            "message": self.message,
            "missing": self.missing,
            "criteria": [c.__dict__ for c in self.criteria],
            "note": self.note,
        }


def check_minimum_criteria(case: Case) -> CriteriaResult:
    """Evaluate the four minimum criteria: reporter, patient, suspect product, event."""
    rep = case.reporter
    rep_ok = any(not blank(v) for v in (rep.name, rep.initials, rep.qualification, rep.country))
    pat = case.patient
    pat_ok = (
        not blank(pat.initials)
        or pat.age is not None
        or pat.year_of_birth is not None
        or pat.sex is not None
    )
    suspects = [p for p in case.products if p.role == "suspect" and not blank(p.name)]
    events = [e for e in case.events if not blank(e.verbatim)]

    criteria = [
        Criterion(
            "identifiable reporter",
            rep_ok,
            "reporter identified by name, initials, qualification or country"
            if rep_ok
            else "not valid case: no identifiable reporter (name, initials, qualification "
            "or country)",
        ),
        Criterion(
            "identifiable patient",
            pat_ok,
            "patient identified by initials, age, year of birth or sex"
            if pat_ok
            else "no patient identifier (initials, age, year of birth or sex)",
        ),
        Criterion(
            "suspect product",
            bool(suspects),
            f"{len(suspects)} suspect product(s)" if suspects else "no named suspect product",
        ),
        Criterion(
            "adverse event",
            bool(events),
            f"{len(events)} adverse event(s)" if events else "no adverse event term",
        ),
    ]
    valid = all(c.met for c in criteria)
    if valid:
        msg = "valid case: all four minimum criteria are met"
    else:
        msg = "not valid case: missing " + "; ".join(c.name for c in criteria if not c.met)
    return CriteriaResult(valid=valid, criteria=criteria, message=msg)
