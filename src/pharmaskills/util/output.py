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


def emit(result: Result, json_mode: bool) -> None:
    """Print a result and exit with its code."""
    if json_mode:
        typer.echo(result.to_json())
    else:
        typer.echo(truncate_summary(result.summary))
        if result.report_path:
            typer.echo(f"report: {result.report_path}")
    raise typer.Exit(code=int(result.exit_code))
