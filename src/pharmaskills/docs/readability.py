# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""Flesch-Kincaid grade level and Flesch reading ease with a documented syllable heuristic.

Words are runs of letters (apostrophes and hyphens inside words are kept). Sentences end at
``.``, ``!`` or ``?`` followed by space or end of line; a line without terminal punctuation
(heading, list item, table row) counts as its own sentence. Markdown markup, table separator
rows, the draft banner and the provenance block are ignored.

Syllables per word: count groups of vowels (a, e, i, o, u, y); subtract one for a trailing silent
``e`` (but not ``-le`` after a consonant) and for a trailing ``-ed`` that does not follow ``t`` or
``d``; minimum one. This is a heuristic and is within about 10 percent of dictionary counts on
English prose. Hyphenated words are counted as the sum of their parts.

    grade = 0.39 * words/sentences + 11.8 * syllables/words - 15.59
    ease  = 206.835 - 1.015 * words/sentences - 84.6 * syllables/words
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from pharmaskills.banners import BANNER_REGEX, PROVENANCE_HEADING

_WORD = re.compile(r"[A-Za-z]+(?:['’-][A-Za-z]+)*")
_VOWEL_GROUP = re.compile(r"[aeiouy]+")
_SENT_END = re.compile(r"(?<=[.!?])\s+")


class ReadabilityError(ValueError):
    pass


def count_syllables(word: str) -> int:
    total = 0
    for part in re.split(r"['’-]", word.lower()):
        if not part:
            continue
        n = len(_VOWEL_GROUP.findall(part))
        silent_e = len(part) > 2 and part.endswith("e") and not re.search(r"[^aeiouy]le$", part)
        silent_ed = len(part) > 3 and part.endswith("ed") and part[-3] not in "td"
        if silent_e or silent_ed:
            n -= 1
        total += max(1, n)
    return total


def clean_text(text: str) -> str:
    body = BANNER_REGEX.sub("", re.sub(r"(?m)^[ \t]*>[ \t]?", "", text))
    idx = body.find(f"## {PROVENANCE_HEADING}")
    if idx != -1:
        body = body[:idx]
    lines: list[str] = []
    for raw in body.splitlines():
        s = raw.strip()
        if re.fullmatch(r"[|\-:\s=+]*", s):
            continue
        s = re.sub(r"^#{1,6}\s+", "", s)
        s = re.sub(r"^[-*]\s+", "", s)
        s = s.replace("|", " ").replace("**", "").replace("`", "")
        lines.append(s)
    return "\n".join(lines)


@dataclass
class Readability:
    words: int
    sentences: int
    syllables: int
    grade: float
    ease: float
    target_grade: float

    @property
    def passed(self) -> bool:
        return self.grade <= self.target_grade

    def to_dict(self) -> dict[str, Any]:
        return {
            "words": self.words,
            "sentences": self.sentences,
            "syllables": self.syllables,
            "flesch_kincaid_grade": round(self.grade, 2),
            "flesch_reading_ease": round(self.ease, 2),
            "target_grade": self.target_grade,
            "result": "pass" if self.passed else "flag",
            "passed": self.passed,
            "method": "syllable heuristic: vowel groups with silent-e and -ed adjustments",
        }


def analyse(text: str, target_grade: float = 8.0) -> Readability:
    cleaned = clean_text(text)
    words = 0
    syllables = 0
    sentences = 0
    for line in cleaned.splitlines():
        if not line.strip():
            continue
        found = _WORD.findall(line)
        if not found:
            continue
        words += len(found)
        syllables += sum(count_syllables(w) for w in found)
        parts = [p for p in _SENT_END.split(line.strip()) if _WORD.search(p)]
        sentences += max(1, len(parts))
    if words == 0:
        raise ReadabilityError("no words found to analyse")
    wps = words / sentences
    spw = syllables / words
    return Readability(
        words,
        sentences,
        syllables,
        0.39 * wps + 11.8 * spw - 15.59,
        206.835 - 1.015 * wps - 84.6 * spw,
        target_grade,
    )
