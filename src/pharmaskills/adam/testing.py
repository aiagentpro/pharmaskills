# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""Derivation unit checks for ``adam test``.

The built-in checks recompute SAFFL and TRTEMFL with plain Python straight from the SDTM
records, a code path that shares nothing with ``derive.py`` other than the spec values, and
compare. An optional expected-values YAML pins known subjects and records.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import polars as pl
import yaml

from pharmaskills.adam.spec import AdamSpec


@dataclass
class TestResult:
    __test__ = False  # not a pytest class

    name: str
    passed: bool
    detail: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {"name": self.name, "passed": self.passed, "detail": self.detail}


def _day(text: Any, end_of_month: bool = False) -> date | None:
    """Independent ISO parser; partial dates impute the first (or last) day."""
    if not text:
        return None
    parts = str(text)[:10].split("-")
    try:
        y = int(parts[0])
        m = int(parts[1]) if len(parts) > 1 else (12 if end_of_month else 1)
        if len(parts) > 2:
            return date(y, m, int(parts[2]))
        if end_of_month:
            nxt = date(y + (m == 12), 1 if m == 12 else m + 1, 1)
            return nxt - timedelta(days=1)
        return date(y, m, 1)
    except (ValueError, IndexError):
        return None


def _expected_saffl(ex: pl.DataFrame, subjects: list[str], min_dose: float) -> dict[str, str]:
    treated: set[str] = set()
    for rec in ex.to_dicts():
        has_dose = rec["EXDOSE"] is not None and rec["EXDOSE"] >= min_dose
        if has_dose and len(str(rec["EXSTDTC"] or "")) >= 10:
            treated.add(rec["USUBJID"])
    return {u: ("Y" if u in treated else "N") for u in subjects}


def _expected_trtemfl(
    ae: pl.DataFrame, ex: pl.DataFrame, spec: AdamSpec
) -> dict[tuple[str, int], str | None]:
    starts: dict[str, list[date]] = {}
    ends: dict[str, list[date]] = {}
    for rec in ex.to_dicts():
        if rec["EXDOSE"] is None or rec["EXDOSE"] < spec.safety_min_dose:
            continue
        s = _day(rec["EXSTDTC"]) if len(str(rec["EXSTDTC"] or "")) >= 10 else None
        if s is None:
            continue
        e = _day(rec["EXENDTC"]) if len(str(rec["EXENDTC"] or "")) >= 10 else None
        starts.setdefault(rec["USUBJID"], []).append(s)
        ends.setdefault(rec["USUBJID"], []).append(e or s)
    out: dict[tuple[str, int], str | None] = {}
    for rec in ae.to_dicts():
        u = rec["USUBJID"]
        key = (u, int(rec["AESEQ"]))
        if u not in starts:
            out[key] = None
            continue
        text = str(rec["AESTDTC"] or "")
        start = _day(text, end_of_month=spec.ae.partial_start == "latest")
        if start is not None and len(text) < 10 and spec.ae.partial_start == "conservative":
            lo, hi = _day(text), _day(text, end_of_month=True)
            if lo is not None and hi is not None and lo <= min(starts[u]) <= hi:
                start = min(starts[u])
        if start is None:
            out[key] = "Y" if spec.ae.missing_start_is_emergent else None
            continue
        limit = max(ends[u]) + timedelta(days=spec.ae.followup_days)
        out[key] = "Y" if min(starts[u]) <= start <= limit else None
    return out


def _as_text(v: Any) -> str | None:
    if v is None:
        return None
    if isinstance(v, date):
        return v.isoformat()
    if isinstance(v, float) and v == int(v):
        return str(int(v))
    return str(v)


def _count(df: pl.DataFrame, col: str) -> dict[str, int]:
    out: dict[str, int] = {}
    for v in df[col].to_list():
        k = _as_text(v)
        if k is not None:
            out[k] = out.get(k, 0) + 1
    return out


def run_checks(
    adam: dict[str, pl.DataFrame],
    dm: pl.DataFrame,
    ex: pl.DataFrame,
    ae: pl.DataFrame,
    spec: AdamSpec,
    expected: dict[str, Any] | None = None,
) -> list[TestResult]:
    adsl, adae = adam["ADSL"], adam["ADAE"]
    results: list[TestResult] = []
    subjects = sorted(set(dm["USUBJID"].to_list()))

    ids = adsl["USUBJID"].to_list()
    one_row = len(ids) == len(set(ids)) and sorted(ids) == subjects
    results.append(
        TestResult(
            "adsl_one_row_per_subject",
            one_row,
            f"{len(ids)} ADSL rows, {len(set(ids))} unique, {len(subjects)} DM subjects",
        )
    )

    want = _expected_saffl(ex, subjects, spec.safety_min_dose)
    got = dict(zip(adsl["USUBJID"].to_list(), adsl["SAFFL"].to_list(), strict=True))
    bad = sorted(u for u in want if got.get(u) != want[u])
    results.append(
        TestResult("saffl_derived_from_exposure", not bad, f"{len(bad)} mismatches {bad[:5]}")
    )

    want_te = _expected_trtemfl(ae, ex, spec)
    got_te = {
        (u, int(s)): f
        for u, s, f in zip(
            adae["USUBJID"].to_list(),
            adae["AESEQ"].to_list(),
            adae["TRTEMFL"].to_list(),
            strict=True,
        )
    }
    bad_te = sorted(k for k in want_te if got_te.get(k, "missing") != want_te[k])
    results.append(
        TestResult(
            "trtemfl_matches_independent_derivation",
            not bad_te,
            f"{len(want_te)} records compared, {len(bad_te)} mismatches {bad_te[:5]}",
        )
    )
    results.append(
        TestResult(
            "adae_row_count_matches_ae",
            adae.height == ae.height,
            f"ADAE {adae.height}, AE {ae.height}",
        )
    )
    if expected:
        results.extend(_expected_checks(adsl, adae, expected))
    return results


def _expected_checks(
    adsl: pl.DataFrame, adae: pl.DataFrame, expected: dict[str, Any]
) -> list[TestResult]:
    results: list[TestResult] = []
    subj = {r["USUBJID"]: r for r in adsl.iter_rows(named=True)}
    for u, vals in sorted((expected.get("adsl", {}).get("subjects") or {}).items()):
        row = subj.get(u)
        if row is None:
            results.append(TestResult(f"adsl_subject_{u}", False, "subject not in ADSL"))
            continue
        diffs = [
            f"{k}={_as_text(row.get(k))!r} expected {_as_text(v)!r}"
            for k, v in vals.items()
            if _as_text(row.get(k)) != _as_text(v)
        ]
        results.append(TestResult(f"adsl_subject_{u}", not diffs, "; ".join(diffs)))
    for var, counts in sorted((expected.get("adsl", {}).get("counts") or {}).items()):
        have = _count(adsl, var)
        want = {str(k): int(v) for k, v in counts.items()}
        results.append(TestResult(f"adsl_counts_{var}", have == want, f"{have} expected {want}"))
    recs = {(r["USUBJID"], int(r["AESEQ"])): r for r in adae.iter_rows(named=True)}
    for item in expected.get("adae", {}).get("records") or []:
        key = (item["USUBJID"], int(item["AESEQ"]))
        row = recs.get(key)
        name = f"adae_record_{key[0]}_{key[1]}"
        if row is None:
            results.append(TestResult(name, False, "record not in ADAE"))
            continue
        diffs = [
            f"{k}={_as_text(row.get(k))!r} expected {_as_text(v)!r}"
            for k, v in item.items()
            if k not in ("USUBJID", "AESEQ") and _as_text(row.get(k)) != _as_text(v)
        ]
        results.append(TestResult(name, not diffs, "; ".join(diffs)))
    for var, counts in sorted((expected.get("adae", {}).get("counts") or {}).items()):
        have = _count(adae, var)
        want = {str(k): int(v) for k, v in counts.items()}
        results.append(TestResult(f"adae_counts_{var}", have == want, f"{have} expected {want}"))
    return results


def load_expected(path: Path | str) -> dict[str, Any]:
    p = Path(path)
    if not p.is_file():
        raise FileNotFoundError(f"expected-values file not found: {p}")
    data = yaml.safe_load(p.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{p.name}: expected-values file must be a mapping")
    return data
