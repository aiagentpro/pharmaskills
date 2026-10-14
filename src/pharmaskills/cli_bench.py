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
