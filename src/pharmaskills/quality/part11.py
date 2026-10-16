# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""Part 11 and Annex 11 checklist generator and completeness check.

The requirement table is authored in ``data/part11_annex11.yaml``. Rigour scales with GxP impact;
a system with no GxP impact gets the core rows marked "not GxP: lower rigour".
"""

from __future__ import annotations

import csv
import io
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from pharmaskills.quality.capa import QualityInputError

SYSTEM_TYPES = ("standalone", "saas", "ai-agent")
GXP_IMPACTS = ("high", "medium", "low", "none")
COLUMNS = (
    "id",
    "framework",
    "citation",
    "topic",
    "requirement",
    "rigour",
    "expected_evidence",
    "status",
    "evidence_ref",
    "gap_note",
)
STATUSES = ("met", "partial", "gap", "not-applicable")
REQUIRED_TOPICS = ("audit_trail", "electronic_signature")
NON_GXP_RIGOUR = "not GxP: lower rigour"
RIGOUR_BY_IMPACT = {
    "high": "high: full documented evidence and independent quality review",
    "medium": "standard: documented evidence, risk-based depth",
    "low": "reduced: risk-based, leverage supplier documentation",
    "none": NON_GXP_RIGOUR,
}
_DATA = Path(__file__).parent / "data" / "part11_annex11.yaml"


def load_requirements(path: Path | None = None) -> list[dict[str, Any]]:
    try:
        data = yaml.safe_load((path or _DATA).read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        raise QualityInputError(f"cannot load requirement table: {exc}") from exc
    rows = data.get("requirements") if isinstance(data, dict) else None
    if not isinstance(rows, list) or not rows:
        raise QualityInputError("requirement table has no 'requirements' list")
    return [dict(r) for r in rows]


def build_checklist(system_type: str, gxp_impact: str) -> list[dict[str, str]]:
    if system_type not in SYSTEM_TYPES:
        raise QualityInputError(f"system type must be one of {', '.join(SYSTEM_TYPES)}")
    if gxp_impact not in GXP_IMPACTS:
        raise QualityInputError(f"GxP impact must be one of {', '.join(GXP_IMPACTS)}")
    core_only = gxp_impact in ("low", "none")
    rows: list[dict[str, str]] = []
    for req in load_requirements():
        if system_type not in req.get("systems", []):
            continue
        if core_only and not req.get("core", False):
            continue
        rows.append(
            {
                "id": str(req["id"]),
                "framework": str(req["framework"]),
                "citation": str(req["citation"]),
                "topic": str(req["topic"]),
                "requirement": str(req["requirement"]),
                "rigour": RIGOUR_BY_IMPACT[gxp_impact],
                "expected_evidence": str(req.get("evidence", "")),
                "status": "",
                "evidence_ref": "",
                "gap_note": "",
            }
        )
    return rows


def render_csv(rows: list[dict[str, str]]) -> str:
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=list(COLUMNS), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return buf.getvalue()


@dataclass
class ChecklistReport:
    rows: int = 0
    topic_counts: dict[str, int] = field(default_factory=dict)
    open_gaps: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errors

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "rows": self.rows,
            "topic_counts": self.topic_counts,
            "open_gaps": self.open_gaps,
            "errors": self.errors,
        }


def check_checklist(path: Path) -> ChecklistReport:
    """Verify audit trail and electronic signature items are present and have a status."""
    try:
        with path.open(newline="", encoding="utf-8") as fh:
            reader = csv.DictReader(fh)
            header = [h.strip() for h in (reader.fieldnames or [])]
            rows = [{(k or "").strip(): (v or "").strip() for k, v in r.items()} for r in reader]
    except (OSError, csv.Error, UnicodeDecodeError) as exc:
        raise QualityInputError(f"cannot read {path}: {exc}") from exc
    report = ChecklistReport(rows=len(rows))
    need = [c for c in ("id", "topic", "status") if c not in header]
    if need:
        report.errors.append(f"checklist is missing column(s): {', '.join(need)}")
        return report
    for row in rows:
        topic = row["topic"]
        report.topic_counts[topic] = report.topic_counts.get(topic, 0) + 1
        status = row["status"].lower()
        if status in ("gap", "partial"):
            report.open_gaps.append(f"{row['id']} ({status})")
    for topic in REQUIRED_TOPICS:
        items = [r for r in rows if r["topic"] == topic]
        if not items:
            report.errors.append(f"no {topic} items in the checklist")
            continue
        for r in items:
            st = r["status"].lower()
            if not st:
                report.errors.append(f"{r['id']}: {topic} item has no status")
            elif st not in STATUSES:
                report.errors.append(f"{r['id']}: status {st!r} not one of {', '.join(STATUSES)}")
            elif st == "not-applicable" and not r.get("gap_note"):
                report.errors.append(f"{r['id']}: not-applicable needs a justification in gap_note")
    return report
