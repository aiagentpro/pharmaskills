# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""ICH E2A seriousness assessment from structured flags and narrative keyword evidence.

Narrative evidence is keyword based and conservative; it must be confirmed by a reviewer.
The regulatory clock output is a hint only.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from pharmaskills.safety import SAFETY_NOTE
from pharmaskills.safety.case import Case, Event

CRITERIA: tuple[str, ...] = (
    "death",
    "life_threatening",
    "hospitalisation",
    "disability",
    "congenital_anomaly",
    "other_medically_important",
)

CRITERION_LABELS: dict[str, str] = {
    "death": "results in death",
    "life_threatening": "life-threatening",
    "hospitalisation": "requires inpatient hospitalisation or prolongation of existing "
    "hospitalisation",
    "disability": "results in persistent or significant disability or incapacity",
    "congenital_anomaly": "congenital anomaly or birth defect",
    "other_medically_important": "other medically important condition",
}

_KEYWORDS: dict[str, re.Pattern[str]] = {
    "death": re.compile(r"\b(died|death|fatal|fatality|deceased|passed away)\b", re.I),
    "life_threatening": re.compile(
        r"\b(life[- ]threatening|cardiac arrest|respiratory arrest|at immediate risk of death)\b",
        re.I,
    ),
    "hospitalisation": re.compile(
        r"\b(hospitali[sz]ed|hospitali[sz]ation|admitted to (the )?hospital|inpatient|"
        r"prolonged hospital)\b",
        re.I,
    ),
    "disability": re.compile(r"\b(disabilit\w*|incapacit\w*|paraly[sz]\w*)\b", re.I),
    "congenital_anomaly": re.compile(r"\b(congenital|birth defect|malformation)\b", re.I),
    "other_medically_important": re.compile(
        r"\b(medically important|important medical event|anaphyla\w*)\b", re.I
    ),
}
_NEGATION = re.compile(r"\b(no|not|without|denies|denied|negative for|nor)\b[^.;]{0,25}$", re.I)

HINT_STATEMENT = (
    "HINT ONLY: expedited reporting clocks depend on region, product type and expectedness. "
    + SAFETY_NOTE
)


@dataclass
class Evidence:
    criterion: str
    source: str  # structured | narrative-keyword | event-text
    snippet: str = ""


@dataclass
class EventSeriousness:
    index: int
    criteria: list[str] = field(default_factory=list)
    evidence: list[Evidence] = field(default_factory=list)

    @property
    def serious(self) -> bool:
        return bool(self.criteria)


@dataclass
class SeriousnessResult:
    serious: bool
    events: list[EventSeriousness] = field(default_factory=list)
    case_criteria: list[str] = field(default_factory=list)
    narrative_evidence: list[Evidence] = field(default_factory=list)
    regulatory_clock_hint: dict[str, Any] = field(default_factory=dict)
    note: str = SAFETY_NOTE

    def to_dict(self) -> dict[str, Any]:
        return {
            "serious": self.serious,
            "case_criteria": self.case_criteria,
            "events": [
                {
                    "index": e.index,
                    "serious": e.serious,
                    "criteria": e.criteria,
                    "evidence": [x.__dict__ for x in e.evidence],
                }
                for e in self.events
            ],
            "narrative_evidence": [x.__dict__ for x in self.narrative_evidence],
            "regulatory_clock_hint": self.regulatory_clock_hint,
            "note": self.note,
        }


def _scan(text: str, source: str) -> list[Evidence]:
    found: list[Evidence] = []
    for crit, pat in _KEYWORDS.items():
        for m in pat.finditer(text):
            if _NEGATION.search(text[max(0, m.start() - 30) : m.start()]):
                continue
            start = max(0, m.start() - 40)
            snippet = text[start : m.end() + 40].replace("\n", " ").strip()
            found.append(Evidence(crit, source, snippet))
            break
    return found


def _structured(ev: Event) -> list[str]:
    flags = {c: bool(getattr(ev, c)) for c in CRITERIA}
    if ev.outcome == "fatal":
        flags["death"] = True
    return [c for c in CRITERIA if flags[c]]


def _sentences(text: str) -> list[str]:
    return [s for s in re.split(r"(?<=[.!?])\s+|\n+", text) if s.strip()]


def regulatory_clock_hint(serious: bool, death_or_lt: bool) -> dict[str, Any]:
    if not serious:
        timeline = "no expedited clock indicated by seriousness; follow periodic reporting rules"
    elif death_or_lt:
        timeline = (
            "7 calendar days for fatal or life-threatening unexpected reactions in some regions "
            "(initial report), with follow-up information by day 15; otherwise 15 calendar days"
        )
    else:
        timeline = "15 calendar days from first awareness for serious unexpected reactions"
    return {"label": "hint", "timeline": timeline, "statement": HINT_STATEMENT}


def assess_seriousness(case: Case) -> SeriousnessResult:
    """Assess each event and the case against the ICH E2A criteria."""
    events: list[EventSeriousness] = []
    narrative = case.narrative or ""
    sentences = _sentences(narrative)
    for i, ev in enumerate(case.events):
        es = EventSeriousness(index=i)
        crits = set(_structured(ev))
        for c in crits:
            es.evidence.append(Evidence(c, "structured", ""))
        term = (ev.verbatim or "").strip().lower()
        for e in _scan(ev.verbatim or "", "event-text"):
            crits.add(e.criterion)
            es.evidence.append(e)
        if term:
            for sent in sentences:
                if term in sent.lower():
                    for e in _scan(sent, "narrative-keyword"):
                        crits.add(e.criterion)
                        es.evidence.append(e)
        es.criteria = [c for c in CRITERIA if c in crits]
        events.append(es)

    narrative_evidence = _scan_all(narrative)
    case_crits = {c for es in events for c in es.criteria}
    case_crits.update(e.criterion for e in narrative_evidence)
    ordered = [c for c in CRITERIA if c in case_crits]
    serious = bool(ordered)  # death or any other criterion marks the case serious
    hint = regulatory_clock_hint(serious, "death" in case_crits or "life_threatening" in case_crits)
    return SeriousnessResult(
        serious=serious,
        events=events,
        case_criteria=ordered,
        narrative_evidence=narrative_evidence,
        regulatory_clock_hint=hint,
    )


def _scan_all(text: str) -> list[Evidence]:
    out: list[Evidence] = []
    for sent in _sentences(text):
        out.extend(_scan(sent, "narrative-keyword"))
    return out
