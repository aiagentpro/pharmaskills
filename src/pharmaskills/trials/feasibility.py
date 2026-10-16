# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""Feasibility: enrolment per site-month (only where inputs exist), countries, exclusions."""

from __future__ import annotations

import csv
import re
import statistics
from collections import Counter
from pathlib import Path
from typing import Any

import yaml

from pharmaskills.trials.studies import DAYS_PER_MONTH, Study

CSV_COLUMNS = [
    "nct_id",
    "nct_link",
    "title",
    "sponsor",
    "phase",
    "status",
    "enrollment",
    "start_date",
    "completion_date",
    "sites",
    "countries",
    "months",
    "enrolment_per_site_month",
    "included",
    "exclusion_reason",
]

# Keyword themes for common exclusion criteria. Authored for this project; override with
# --themes (YAML mapping of label to a list of lower-case substrings or regular expressions).
DEFAULT_THEMES: dict[str, list[str]] = {
    "Pregnancy or breastfeeding": ["pregnan", "breast-feeding", "breastfeeding", "lactat"],
    "Malignancy": ["malignan", "cancer", "carcinoma", "neoplasm"],
    "Renal impairment": ["renal", "kidney", "egfr", "dialysis"],
    "Hepatic disease": ["hepatic", "liver", "cirrhosis", "alanine aminotransferase"],
    "Cardiovascular event or disease": [
        "myocardial infarction",
        "stroke",
        "heart failure",
        "cardiovascular",
        "coronary",
    ],
    "Hypersensitivity or allergy": ["hypersensitiv", "allerg", "anaphyla"],
    "Psychiatric disorder or suicidality": ["psychiatr", "depress", "suicid", "schizophren"],
    "Pancreatitis": ["pancreatitis"],
    "Thyroid cancer or MEN2": [
        "medullary thyroid",
        "multiple endocrine neoplasia",
        "men 2",
        "men2",
    ],
    "Diabetes status": ["diabetes", "hba1c", "hba 1c"],
    "Bariatric or weight-affecting treatment": [
        "bariatric",
        "weight loss surgery",
        "weight-loss surgery",
        "weight loss medication",
        "weight-loss medication",
    ],
    "Other investigational product or trial": [
        "investigational",
        "another clinical trial",
        "another trial",
        "other clinical trial",
    ],
    "Substance misuse": ["alcohol", "drug abuse", "substance abuse", "substance use"],
}

_SECTION = re.compile(r"(?im)^\s*(inclusion|exclusion)\s+criteria\s*:?\s*$")
_BULLET = re.compile(r"^\s*(?:[-*•]|\d+[.)])\s+")


def exclusion_lines(text: str) -> list[str]:
    """Lines of the exclusion section of an eligibility text, bullets stripped."""
    parts = _SECTION.split(text)
    # split() returns [pre, 'Inclusion', body, 'Exclusion', body, ...]
    lines: list[str] = []
    for i in range(1, len(parts) - 1, 2):
        if parts[i].lower() == "exclusion":
            for raw in parts[i + 1].splitlines():
                line = _BULLET.sub("", raw).strip()
                if line:
                    lines.append(line)
    return lines


def normalise_line(line: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]+", " ", line.lower())).strip()


def load_themes(path: Path | str | None) -> dict[str, list[str]]:
    if path is None:
        return DEFAULT_THEMES
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not all(isinstance(v, list) for v in data.values()):
        raise ValueError("themes file must map a label to a list of keywords")
    return {str(k): [str(x).lower() for x in v] for k, v in data.items()}


def study_rate(study: Study, completed_only: bool = True) -> tuple[float | None, float | None, str]:
    """Return (months, rate, reason). ``rate`` is None unless every input exists."""
    reasons: list[str] = []
    if completed_only and study.status_code != "COMPLETED":
        reasons.append(f"status is {study.status_code or 'unknown'}, not COMPLETED")
    if study.start_date is None:
        reasons.append("start date missing")
    if study.completion_date is None:
        reasons.append("completion date missing")
    if not study.enrollment or study.enrollment <= 0:
        reasons.append("enrolment count missing")
    if not study.site_count or study.site_count <= 0:
        reasons.append("site count missing")
    months: float | None = None
    if study.start_date and study.completion_date:
        months = (study.completion_date - study.start_date).days / DAYS_PER_MONTH
        if months <= 0:
            reasons.append("completion date not after start date")
    if reasons:
        return months, None, "; ".join(reasons)
    assert months is not None and study.enrollment and study.site_count
    return months, study.enrollment / study.site_count / months, ""


def _quantile(values: list[float], q: float) -> float:
    s = sorted(values)
    if len(s) == 1:
        return s[0]
    pos = (len(s) - 1) * q
    lo = int(pos)
    hi = min(lo + 1, len(s) - 1)
    return s[lo] + (s[hi] - s[lo]) * (pos - lo)


def build_feasibility(
    studies: list[Study],
    themes: dict[str, list[str]] | None = None,
    completed_only: bool = True,
    min_phrase_trials: int = 2,
) -> dict[str, Any]:
    themes = themes or DEFAULT_THEMES
    rows: list[dict[str, Any]] = []
    invalid = [s.nct_id for s in studies if not s.valid_nct]
    valid = [s for s in studies if s.valid_nct]
    for s in valid:
        months, rate, reason = study_rate(s, completed_only)
        rows.append(
            {
                "nct_id": s.nct_id,
                "nct_link": s.link,
                "title": s.title,
                "sponsor": s.sponsor or "Not stated",
                "phase": s.phase,
                "status": s.status_code or "UNKNOWN",
                "enrollment": s.enrollment if s.enrollment is not None else "",
                "start_date": s.start_raw,
                "completion_date": s.completion_raw,
                "sites": s.site_count if s.site_count is not None else "",
                "countries": "; ".join(sorted(set(s.countries))),
                "months": round(months, 1) if months is not None else "",
                "enrolment_per_site_month": round(rate, 3) if rate is not None else "",
                "included": "yes" if rate is not None else "no",
                "exclusion_reason": reason,
            }
        )
    rates = [float(r["enrolment_per_site_month"]) for r in rows if r["included"] == "yes"]
    excluded = [
        {"nct_id": r["nct_id"], "reason": r["exclusion_reason"]}
        for r in rows
        if r["included"] == "no"
    ]
    summary: dict[str, Any] = {"n": len(rates)}
    if rates:
        summary.update(
            median=round(statistics.median(rates), 3),
            q1=round(_quantile(rates, 0.25), 3),
            q3=round(_quantile(rates, 0.75), 3),
            minimum=round(min(rates), 3),
            maximum=round(max(rates), 3),
        )
    country_trials: Counter[str] = Counter()
    country_sites: Counter[str] = Counter()
    for s in valid:
        for c in set(s.countries):
            country_trials[c] += 1
        for c in s.countries:
            country_sites[c] += 1
    countries = [
        {"country": c, "trials": country_trials[c], "sites": country_sites[c]}
        for c in sorted(country_trials, key=lambda k: (-country_trials[k], -country_sites[k], k))
    ]
    with_text = [s for s in valid if exclusion_lines(s.eligibility)]
    theme_hits: Counter[str] = Counter()
    phrase_trials: dict[str, set[str]] = {}
    for s in with_text:
        lines = exclusion_lines(s.eligibility)
        low = " ".join(lines).lower()
        for label, words in themes.items():
            if any(w in low for w in words):
                theme_hits[label] += 1
        for line in lines:
            key = normalise_line(line)
            if 15 <= len(key) <= 160:
                phrase_trials.setdefault(key, set()).add(s.nct_id)
    phrases: list[dict[str, Any]] = [
        {"phrase": k, "trials": len(v)}
        for k, v in phrase_trials.items()
        if len(v) >= min_phrase_trials
    ]
    phrases.sort(key=lambda d: (-d["trials"], d["phrase"]))
    notes: list[str] = []
    if excluded:
        notes.append(
            f"{len(excluded)} of {len(rows)} trials excluded from the enrolment rate "
            "(missing start, completion, enrolment or site count, or not completed)"
        )
    if invalid:
        notes.append(f"{len(invalid)} record(s) with an invalid NCT id were dropped")
    notes.append(
        "months = start to completion date, so the rate is a lower bound on the true "
        "enrolment rate (the enrolment period alone is not published)"
    )
    return {
        "total_studies": len(rows),
        "evaluable_studies": len(rates),
        "excluded_studies": excluded,
        "invalid_nct_ids": invalid,
        "rate_unit": "participants per site per month",
        "rate_summary": summary,
        "countries": countries,
        "exclusion_themes": [
            {"theme": k, "trials": v, "of": len(with_text)}
            for k, v in sorted(theme_hits.items(), key=lambda kv: (-kv[1], kv[0]))
        ],
        "exclusion_phrases": phrases[:25],
        "trials_with_exclusion_text": len(with_text),
        "comparators": rows,
        "notes": notes,
    }


def write_comparators_csv(report: dict[str, Any], path: Path | str) -> Path:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=CSV_COLUMNS)
        w.writeheader()
        for row in report["comparators"]:
            w.writerow({k: row[k] for k in CSV_COLUMNS})
    return p
