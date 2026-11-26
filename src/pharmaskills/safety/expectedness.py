# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""Expectedness against a supplied label (reference safety information).

Matching is deterministic: lower-casing, punctuation removal, simple plural stripping and a
small synonym table. Without a label nothing is classified.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from pharmaskills.safety import SAFETY_NOTE
from pharmaskills.safety.case import Case, blank

LISTED = "listed"
NOT_LISTED = "not_listed"
CANNOT_DETERMINE = "cannot_determine"
UNKNOWN_NO_LABEL = "unknown, label not supplied"

SYNONYMS: dict[str, str] = {
    "tummy ache": "abdominal pain",
    "stomach ache": "abdominal pain",
    "stomach pain": "abdominal pain",
    "belly pain": "abdominal pain",
    "feeling sick": "nausea",
    "sick feeling": "nausea",
    "throwing up": "vomiting",
    "high blood pressure": "hypertension",
    "low blood pressure": "hypotension",
    "tiredness": "fatigue",
    "dizzy": "dizziness",
    "itching": "pruritus",
    "itchy skin": "pruritus",
    "loose stools": "diarrhoea",
    "diarrhea": "diarrhoea",
    "hives": "urticaria",
    "shortness of breath": "dyspnoea",
    "dyspnea": "dyspnoea",
    "sleeplessness": "insomnia",
    "pyrexia": "fever",
    "tachycardia": "rapid heart rate",
    "hair loss": "alopecia",
    "swelling of the face": "facial swelling",
}

_SPLIT = re.compile(r"[\n;,|•]+")


def normalise(term: str) -> str:
    """Normalise a term: case, punctuation, plurals and synonyms."""
    t = re.sub(r"[^a-z0-9 ]+", " ", term.lower())
    t = re.sub(r"\s+", " ", t).strip()
    t = SYNONYMS.get(t, t)
    words = [_singular(w) for w in t.split(" ") if w]
    return SYNONYMS.get(" ".join(words), " ".join(words))


def _singular(w: str) -> str:
    if len(w) > 4 and w.endswith("ies"):
        return w[:-3] + "y"
    if len(w) > 3 and w.endswith("s") and not w.endswith(("ss", "us", "is")):
        return w[:-1]
    return w


def parse_label_text(text: str) -> list[str]:
    """Split free label text into candidate listed reactions (one per line or comma item)."""
    items = [re.sub(r"^[\s\-*\d.)]+", "", p).strip() for p in _SPLIT.split(text)]
    return [i for i in items if i]


@dataclass
class EventExpectedness:
    index: int
    status: str
    evidence: str = ""


@dataclass
class ExpectednessResult:
    label_supplied: bool
    events: list[EventExpectedness] = field(default_factory=list)
    listed_reaction_count: int = 0
    note: str = SAFETY_NOTE

    def to_dict(self) -> dict[str, Any]:
        return {
            "label_supplied": self.label_supplied,
            "listed_reaction_count": self.listed_reaction_count,
            "events": [e.__dict__ for e in self.events],
            "note": self.note,
        }


def _match(event_term: str, listed: dict[str, str]) -> EventExpectedness | None:
    norm = normalise(event_term)
    if norm in listed:
        return EventExpectedness(
            -1, LISTED, f"exact normalised match with label term {listed[norm]!r}"
        )
    ev_tokens = set(norm.split())
    for key, original in listed.items():
        if set(key.split()) <= ev_tokens:
            return EventExpectedness(-1, LISTED, f"event contains label term {original!r}")
    for key, original in listed.items():
        if ev_tokens and ev_tokens < set(key.split()):
            return EventExpectedness(
                -1,
                CANNOT_DETERMINE,
                f"event term is less specific than label term {original!r}",
            )
    return None


def assess_expectedness(
    case: Case, label_text: str | None = None, listed_reactions: list[str] | None = None
) -> ExpectednessResult:
    """Classify each event; explicit arguments override the case's expectedness inputs."""
    reactions: list[str] = []
    text = label_text if label_text is not None else case.expectedness.label_text
    if text and not blank(text):
        reactions += parse_label_text(text)
    extra = listed_reactions if listed_reactions is not None else case.expectedness.listed_reactions
    reactions += [r for r in extra if not blank(r)]
    supplied = (text is not None and not blank(text)) or any(not blank(r) for r in extra)
    if not supplied:
        return ExpectednessResult(
            False,
            [
                EventExpectedness(i, UNKNOWN_NO_LABEL, "no label supplied")
                for i in range(len(case.events))
            ],
        )
    listed = {normalise(r): r for r in reactions if normalise(r)}
    out: list[EventExpectedness] = []
    for i, ev in enumerate(case.events):
        if blank(ev.verbatim):
            out.append(EventExpectedness(i, CANNOT_DETERMINE, "event term missing"))
            continue
        if not listed:
            out.append(EventExpectedness(i, CANNOT_DETERMINE, "label contains no usable terms"))
            continue
        m = _match(ev.verbatim or "", listed)
        if m is None:
            out.append(EventExpectedness(i, NOT_LISTED, "no matching term in supplied label"))
        else:
            out.append(EventExpectedness(i, m.status, m.evidence))
    return ExpectednessResult(True, out, len(listed))
