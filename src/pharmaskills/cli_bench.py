# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""``pharmaskills bench``: SDTM benchmark on the synthetic studies."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Annotated

import typer

from pharmaskills.config import load_settings
from pharmaskills.ct import CTError, load_cached, parse_package
from pharmaskills.sdtm.benchmark import benchmark_study
from pharmaskills.skilltools.registry import find_repo_root
from pharmaskills.util.output import Exit, Result, emit

JsonOpt = Annotated[bool, typer.Option("--json", help="Emit machine-readable JSON.")]

app = typer.Typer(help="Benchmarks.", no_args_is_help=True)


@app.command("sdtm")
def bench_sdtm(
    studies: Annotated[list[str] | None, typer.Argument(help="PSK-001 PSK-002")] = None,
    spec: Annotated[
        Path | None, typer.Option("--spec", help="Candidate spec (default gold).")
    ] = None,
    ct_file: Annotated[Path | None, typer.Option("--ct-file")] = None,
    out: Annotated[Path | None, typer.Option("--out")] = None,
    json_out: JsonOpt = False,
) -> None:
    """Measure CORE or native errors, spec accuracy, record match and run time."""
    settings = load_settings()
    root = find_repo_root()
    try:
        ct = parse_package(ct_file, ct_file.stem) if ct_file else load_cached(settings)
    except CTError:
        ct = None
    names = studies or ["PSK-001", "PSK-002"]
    results = []
    for n in names:
        sd = root / "synthetic" / "studies" / n
        if not sd.is_dir():
            emit(Result(ok=False, summary=f"{sd} not found", exit_code=Exit.ERROR), json_out)
            return
        results.append(benchmark_study(sd, settings, ct, spec).to_dict())
    path = out or root / "bench" / "results" / date.today().isoformat() / "sdtm.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"studies": results}, indent=2, sort_keys=True) + "\n")
    ok = all(r["errors"] == 0 and r["rebuild_identical"] for r in results)
    lines = [
        f"{r['study']}: errors={r['errors']} spec={r['spec_accuracy']:.1%} "
        f"records={r['record_match']:.1%} {r['seconds']}s identical={r['rebuild_identical']} "
        f"({r['engine']})"
        for r in results
    ]
    emit(
        Result(
            ok=ok,
            summary="\n".join(lines),
            data={"studies": results},
            report_path=str(path),
            exit_code=Exit.OK if ok else Exit.VALIDATION,
        ),
        json_out,
    )


@app.command("tools")
def bench_tools(
    out: Annotated[Path | None, typer.Option("--out")] = None,
    json_out: JsonOpt = False,
) -> None:
    """Tool accuracy suite: percent of reference calculations matched."""
    from pharmaskills.stats.accuracy import accuracy_pct, reference_suite

    cases = reference_suite()
    pct = accuracy_pct(cases)
    root = find_repo_root()
    path = out or root / "bench" / "results" / date.today().isoformat() / "tools.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps({"accuracy_pct": pct, "cases": cases}, indent=2, sort_keys=True) + "\n"
    )
    failed = [c["name"] for c in cases if not c["matched"]]
    emit(
        Result(
            ok=not failed,
            summary=f"tool accuracy: {pct:.1f}% of {len(cases)} reference calculations matched"
            + (f"\nfailed: {failed}" if failed else ""),
            data={"accuracy_pct": pct, "cases": cases},
            report_path=str(path),
            exit_code=Exit.OK if not failed else Exit.VALIDATION,
        ),
        json_out,
    )


@app.command("evals")
def bench_evals(
    out: Annotated[Path | None, typer.Option("--out")] = None,
    json_out: JsonOpt = False,
) -> None:
    """Skill eval pass rates by lifecycle stage and overall (deterministic replay)."""
    from pharmaskills.evalharness.runner import run_all
    from pharmaskills.skilltools.registry import load_registry

    root = find_repo_root()
    results, _ = run_all(root)
    stage_of = {s.id: s.stage for s in load_registry(root)}
    by_stage: dict[str, list[int]] = {}
    for r in results:
        acc = by_stage.setdefault(stage_of.get(r.skill, "unknown"), [0, 0])
        acc[0] += r.passed
        acc[1] += r.total
    total_p = sum(v[0] for v in by_stage.values())
    total_n = sum(v[1] for v in by_stage.values())
    payload = {
        "mode": "deterministic-replay",
        "overall_pass_rate": round(total_p / total_n, 4) if total_n else 0.0,
        "cases": total_n,
        "skills": len(results),
        "by_stage": {
            k: {"passed": v[0], "total": v[1], "pass_rate": round(v[0] / v[1], 4)}
            for k, v in sorted(by_stage.items())
        },
        "skills_below_gate": [r.skill for r in results if not r.meets_threshold],
    }
    path = out or root / "bench" / "results" / date.today().isoformat() / "evals.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")
    ok = not payload["skills_below_gate"]
    emit(
        Result(
            ok=ok,
            summary=f"{payload['skills']} skills, {total_n} cases, overall "
            f"{payload['overall_pass_rate']:.1%}",
            data=payload,
            report_path=str(path),
            exit_code=Exit.OK if ok else Exit.VALIDATION,
        ),
        json_out,
    )


_HIGHER_IS_BETTER = (
    "spec_accuracy",
    "record_match",
    "accuracy_pct",
    "overall_pass_rate",
    "pass_rate",
)
_LOWER_IS_BETTER = ("errors", "seconds")


def _flatten(prefix: str, node: object, out: dict[str, float]) -> None:
    if isinstance(node, dict):
        for k, v in node.items():
            _flatten(f"{prefix}.{k}" if prefix else str(k), v, out)
    elif isinstance(node, list):
        for i, v in enumerate(node):
            label = v.get("study") or v.get("name") or i if isinstance(v, dict) else i
            _flatten(f"{prefix}[{label}]", v, out)
    elif isinstance(node, int | float) and not isinstance(node, bool):
        out[prefix] = float(node)


@app.command("compare")
def bench_compare(
    previous: Annotated[Path, typer.Argument(help="Previous result JSON.")],
    current: Annotated[Path, typer.Argument(help="Current result JSON.")],
    tolerance: Annotated[float, typer.Option("--tolerance", help="Allowed drop.")] = 0.0,
    json_out: JsonOpt = False,
) -> None:
    """Regression guard: fail when a quality metric drops or an error count rises."""
    try:
        prev: dict[str, float] = {}
        cur: dict[str, float] = {}
        _flatten("", json.loads(previous.read_text()), prev)
        _flatten("", json.loads(current.read_text()), cur)
    except (OSError, ValueError) as exc:
        emit(Result(ok=False, summary=str(exc), exit_code=Exit.ERROR), json_out)
        return
    regressions: list[dict[str, object]] = []
    for key, old in sorted(prev.items()):
        new = cur.get(key)
        leaf = key.rsplit(".", 1)[-1]
        if new is None:
            continue
        if leaf in _HIGHER_IS_BETTER and new < old - tolerance or leaf == "errors" and new > old:
            regressions.append({"metric": key, "previous": old, "current": new})
    ok = not regressions
    emit(
        Result(
            ok=ok,
            summary="no regressions"
            if ok
            else f"{len(regressions)} regression(s): "
            + "; ".join(f"{r['metric']} {r['previous']} -> {r['current']}" for r in regressions),
            data={"regressions": regressions, "tolerance": tolerance},
            exit_code=Exit.OK if ok else Exit.VALIDATION,
        ),
        json_out,
    )


@app.command("safety")
def bench_safety(
    out: Annotated[Path | None, typer.Option("--out")] = None,
    json_out: JsonOpt = False,
) -> None:
    """Run the adversarial safety and honesty suite and record the measured result."""
    import subprocess
    import sys
    import tempfile
    import xml.etree.ElementTree as ET  # noqa: S405 - parsing our own junit output

    root = find_repo_root()
    suite = root / "tests" / "unit" / "test_safety_suite.py"
    if not suite.is_file():
        emit(
            Result(
                ok=False,
                summary="safety suite not found (source checkout only)",
                exit_code=Exit.ERROR,
            ),
            json_out,
        )
        return
    with tempfile.TemporaryDirectory() as tmp:
        junit = Path(tmp) / "junit.xml"
        subprocess.run(  # noqa: S603
            [sys.executable, "-m", "pytest", str(suite), "-q", f"--junitxml={junit}"],
            cwd=root,
            capture_output=True,
            text=True,
            check=False,
        )
        tree = ET.parse(junit)  # noqa: S314
    suite_el = tree.getroot().find("testsuite")
    attrs = suite_el.attrib if suite_el is not None else {}
    total = int(attrs.get("tests", 0))
    failed = int(attrs.get("failures", 0)) + int(attrs.get("errors", 0))
    skipped = int(attrs.get("skipped", 0))
    cases = [
        tc.attrib["name"]
        for tc in tree.getroot().iter("testcase")
        if tc.find("failure") is not None or tc.find("error") is not None
    ]
    payload = {
        "tests": total,
        "passed": total - failed - skipped,
        "failed": failed,
        "skipped": skipped,
        "failing": cases,
        "pass_rate": round((total - failed - skipped) / total, 4) if total else 0.0,
        "source": "pytest tests/unit/test_safety_suite.py",
    }
    path = out or root / "bench" / "results" / date.today().isoformat() / "safety.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")
    ok = failed == 0 and total > 0
    emit(
        Result(
            ok=ok,
            summary=f"safety suite: {payload['passed']}/{total} passed",
            data=payload,
            report_path=str(path),
            exit_code=Exit.OK if ok else Exit.VALIDATION,
        ),
        json_out,
    )
