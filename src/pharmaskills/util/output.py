# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""Command output and exit-code conventions (PRD s12).

Exit codes: 0 success, 1 runtime error, 2 validation failure (report written).
Stdout summaries stay under roughly 2,000 tokens; full reports go to files.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from enum import IntEnum
from pathlib import Path
from typing import Any

import typer

MAX_SUMMARY_CHARS = 6000  # about 1,500 to 2,000 tokens


class Exit(IntEnum):
    OK = 0
    ERROR = 1
    VALIDATION = 2


@dataclass
class Result:
    """Outcome of a command: structured data, optional report path and an exit code."""

    ok: bool
    summary: str
    data: dict[str, Any] = field(default_factory=dict)
    report_path: str | None = None
    exit_code: Exit = Exit.OK

    def to_json(self) -> str:
        return json.dumps(
            {
                "ok": self.ok,
                "summary": self.summary,
                "report_path": self.report_path,
                "exit_code": int(self.exit_code),
                "data": self.data,
            },
            indent=2,
            sort_keys=True,
            default=str,
        )


def truncate_summary(text: str, limit: int = MAX_SUMMARY_CHARS) -> str:
    if len(text) <= limit:
        return text
    return text[: limit - 40].rstrip() + "\n... (truncated; see the full report file)"


def write_json_report(path: Path | str, payload: dict[str, Any]) -> str:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(payload, indent=2, sort_keys=True, default=str) + "\n")
    return str(p)


def _param_files(params: dict[str, Any]) -> list[Path]:
    """Existing regular files named by command parameters (hashed as inputs)."""
    found: list[Path] = []
    for value in params.values():
        items = value if isinstance(value, list | tuple) else [value]
        for item in items:
            if isinstance(item, str | Path):
                try:
                    p = Path(item)
                    if p.is_file() and p.stat().st_size < 512 * 1024 * 1024:
                        found.append(p)
                except OSError:
                    continue
    return found


def write_sidecar_manifest(result: Result) -> Path | None:
    """Every command that writes a report also writes ``<report>.manifest.json`` (ALCOA+).

    Records the command, tool version, input file hashes, the report hash and the verdict.
    Best effort: a failure here never changes the command outcome.
    """
    if not result.report_path:
        return None
    report = Path(result.report_path)
    if not report.is_file() or report.name.endswith("manifest.json"):
        return None
    try:
        from typer._click.globals import get_current_context

        from pharmaskills.manifest import RunManifest

        ctx = get_current_context(silent=True)
        manifest = RunManifest(command=ctx.command_path if ctx else "")
        if ctx is not None:
            for path in _param_files(dict(ctx.params)):
                if path.resolve() != report.resolve():
                    manifest.add_input(path)
        manifest.add_output(report)
        manifest.add_check(
            "exit_code_ok", result.exit_code == Exit.OK, f"exit {int(result.exit_code)}"
        )
        target = report.with_name(report.stem + ".manifest.json")
        manifest.write(target.parent, target.name)
        return target
    except Exception:  # pragma: no cover - never let provenance break a command
        return None


def emit(result: Result, json_mode: bool) -> None:
    """Print a result and exit with its code."""
    write_sidecar_manifest(result)
    if json_mode:
        typer.echo(result.to_json())
    else:
        typer.echo(truncate_summary(result.summary))
        if result.report_path:
            typer.echo(f"report: {result.report_path}")
    raise typer.Exit(code=int(result.exit_code))
