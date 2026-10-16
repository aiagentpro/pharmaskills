# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""SDTM mapper benchmark: CORE or native errors, spec accuracy, record match, run time."""

from __future__ import annotations

import tempfile
import time
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from pharmaskills.config import Settings
from pharmaskills.ct.loader import CTPackage
from pharmaskills.sdtm.spec import Spec, VarSpec, load_spec
from pharmaskills.sdtm.validate import load_xpt_datasets
from pharmaskills.util.hashing import sha256_tree


@dataclass
class StudyBenchmark:
    study: str
    errors: int
    warnings: int
    engine: str
    spec_accuracy: float
    spec_matched: int
    spec_total: int
    record_match: float
    records_gold: int
    seconds: float
    rebuild_identical: bool
    per_domain: dict[str, dict[str, float]]

    def to_dict(self) -> dict[str, Any]:
        return self.__dict__.copy()


def _norm_src(s: str | list[str] | None, source: str) -> tuple[str, ...]:
    if s is None:
        return ()
    items = [s] if isinstance(s, str) else list(s)
    return tuple(i.split(".", 1)[1] if i.startswith(f"{source}.") else i for i in items)


def _lower_map(m: dict[str, Any] | None) -> dict[str, str]:
    return {str(k).lower(): str(v) for k, v in (m or {}).items()}


def equivalent(a: VarSpec, b: VarSpec, source_a: str, source_b: str) -> bool:
    """Same operation with equivalent parameters (exact target variable is checked by caller)."""
    if a.op != b.op:
        return False
    op = a.op
    if op in ("direct", "concat", "iso8601", "unit_convert"):
        same = _norm_src(a.src, source_a) == _norm_src(b.src, source_b)
        if op == "concat":
            same = same and a.sep == b.sep
        return same
    if op == "constant":
        return str(a.value) == str(b.value)
    if op == "ct_map":
        # candidate may map extra raw values; every gold mapping must be present and equal
        ga, gb = _lower_map(a.values), _lower_map(b.values)
        return _norm_src(a.src, source_a) == _norm_src(b.src, source_b) and all(
            gb.get(k) == v for k, v in ga.items()
        )
    if op in ("study_day", "epoch"):
        return a.dtc == b.dtc
    if op == "seq":
        return list(a.by or []) == list(b.by or []) and list(a.sort or []) == list(b.sort or [])
    if op == "lookup":
        return a.from_ == b.from_ and a.agg == b.agg
    if op == "baseline_flag":
        return a.dtc == b.dtc
    if op == "expr":
        return "".join(str(a.value).split()) == "".join(str(b.value).split())
    return False


def spec_accuracy(gold: Spec, candidate: Spec) -> tuple[int, int, dict[str, dict[str, float]]]:
    matched = total = 0
    per: dict[str, dict[str, float]] = {}
    for dname, gdom in gold.domains.items():
        cdom = candidate.domains.get(dname)
        d_total = d_match = 0
        for var, gv in gdom.variables.items():
            if var.startswith("_"):
                continue
            d_total += 1
            if (
                cdom is not None
                and var in cdom.variables
                and equivalent(gv, cdom.variables[var], gdom.source, cdom.source)
            ):
                d_match += 1
        cq = {s.qnam: s for s in (cdom.supp if cdom else [])}
        for gs in gdom.supp:
            d_total += 1
            c = cq.get(gs.qnam)
            if c is not None and _norm_src(gs.src, gdom.source) == _norm_src(
                c.src, cdom.source if cdom else ""
            ):
                d_match += 1
        per[dname] = {
            "matched": d_match,
            "total": d_total,
            "accuracy": round(d_match / d_total, 4) if d_total else 1.0,
        }
        matched += d_match
        total += d_total
    return matched, total, per


def _row_counter(df: Any, cols: list[str]) -> Counter[tuple[Any, ...]]:
    rows: Counter[tuple[Any, ...]] = Counter()
    for r in df.select(cols).iter_rows():
        key = tuple(
            None
            if v is None or v == "" or (isinstance(v, float) and v != v)
            else (round(float(v), 5) if isinstance(v, int | float) else v)
            for v in r
        )
        rows[key] += 1
    return rows


def record_match(built_xpt: Path, gold_xpt: Path) -> tuple[int, int]:
    """(matched, gold total) over every dataset present in the gold folder."""
    built = load_xpt_datasets(built_xpt)
    gold = load_xpt_datasets(gold_xpt)
    matched = total = 0
    for name, g in gold.items():
        total += g.df.height
        b = built.get(name)
        if b is None:
            continue
        cols = [c for c in g.df.columns if c in b.df.columns]
        matched += sum((_row_counter(g.df, cols) & _row_counter(b.df, cols)).values())
    return matched, total


def benchmark_study(
    study_dir: Path,
    settings: Settings,
    ct: CTPackage | None,
    candidate_spec: Path | None = None,
    gold_spec: Path | None = None,
) -> StudyBenchmark:
    from pharmaskills.sdtm.run import run_study

    gold_spec = gold_spec or study_dir / "gold" / "spec.yaml"
    use_spec = candidate_spec or gold_spec
    with tempfile.TemporaryDirectory(prefix="psk-bench-") as tmp:
        work = Path(tmp) / study_dir.name
        import shutil

        shutil.copytree(study_dir, work, ignore=shutil.ignore_patterns("out", "gold"))
        shutil.copytree(study_dir / "gold", work / "gold")
        t0 = time.time()
        first = run_study(work, settings, ct, use_spec, max_iter=0, engine="auto")
        seconds = time.time() - t0
        h1 = sha256_tree(work / "out" / "sdtm")
        run_study(work, settings, ct, use_spec, max_iter=0, engine="auto")
        h2 = sha256_tree(work / "out" / "sdtm")
        m, t = record_match(work / "out" / "sdtm" / "xpt", work / "gold" / "sdtm")
        sm, st, per = spec_accuracy(load_spec(gold_spec), load_spec(use_spec))
        return StudyBenchmark(
            study=first.study,
            errors=first.validation_errors + first.build_errors,
            warnings=first.validation_warnings,
            engine=first.validation_engine,
            spec_accuracy=round(sm / st, 4) if st else 1.0,
            spec_matched=sm,
            spec_total=st,
            record_match=round(m / t, 4) if t else 1.0,
            records_gold=t,
            seconds=round(seconds, 2),
            rebuild_identical=h1 == h2,
            per_domain=per,
        )
