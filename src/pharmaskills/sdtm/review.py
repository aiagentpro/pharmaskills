# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""Human review gate for mapping specs (PRD pipeline step 5). Never mutates its inputs."""

from __future__ import annotations

import io
from dataclasses import dataclass
from pathlib import Path

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font
from openpyxl.worksheet.datavalidation import DataValidation

from pharmaskills.history import safe_write_bytes
from pharmaskills.sdtm.metadata import load_metadata
from pharmaskills.sdtm.spec import Spec, VarSpec

DERIVATION_OPS = frozenset(
    {"expr", "lookup", "study_day", "epoch", "seq", "baseline_flag", "unit_convert"}
)
APPROVED_STATUSES = ("approved", "auto_approved")
DECISIONS = ("approved", "rejected")
XLSX_COLUMNS = [
    "domain",
    "variable",
    "op",
    "confidence",
    "rationale",
    "reason",
    "decision",
    "notes",
]
SUPP_PREFIX = "SUPP:"
SHEET = "Mapping review"


@dataclass
class ReviewRow:
    domain: str
    variable: str
    op: str
    confidence: float
    rationale: str = ""
    reason: str = ""
    status: str = "proposed"
    decision: str = ""
    notes: str = ""


def _required_map(spec: Spec, required: dict[str, list[str]] | None) -> dict[str, set[str]]:
    if required is not None:
        return {d: set(v) for d, v in required.items()}
    md = load_metadata()
    out: dict[str, set[str]] = {}
    for d in spec.domains:
        dm = md.domain(d)
        out[d] = set(dm.required()) if dm else set()
    return out


def _is_required_derivation(domain: str, var: str, vs: VarSpec, req: dict[str, set[str]]) -> bool:
    return (
        not var.startswith(SUPP_PREFIX)
        and var in req.get(domain, set())
        and vs.op in DERIVATION_OPS
    )


def build_review_queue(
    spec: Spec, threshold: float = 0.8, required: dict[str, list[str]] | None = None
) -> list[ReviewRow]:
    """Rows a human must look at: low confidence, or Required variables set by a derivation."""
    req = _required_map(spec, required)
    rows: list[ReviewRow] = []
    for domain, var, vs in spec.all_rows():
        if vs.status in APPROVED_STATUSES:
            continue
        reasons: list[str] = []
        if vs.confidence < threshold:
            reasons.append(f"confidence {vs.confidence:.2f} below threshold {threshold:.2f}")
        if _is_required_derivation(domain, var, vs, req):
            reasons.append(f"required variable {var} mapped by derivation ({vs.op})")
        if reasons:
            rows.append(
                ReviewRow(
                    domain=domain,
                    variable=var,
                    op=vs.op,
                    confidence=vs.confidence,
                    rationale=vs.rationale,
                    reason="; ".join(reasons),
                    status=vs.status,
                )
            )
    return rows


def write_review_queue_xlsx(rows: list[ReviewRow], path: Path | str) -> Path:
    wb = Workbook()
    ws = wb.active
    assert ws is not None
    ws.title = SHEET
    ws.append(XLSX_COLUMNS)
    for c in ws[1]:
        c.font = Font(bold=True)
    ws.freeze_panes = "A2"
    for r in rows:
        ws.append(
            [r.domain, r.variable, r.op, r.confidence, r.rationale, r.reason, r.decision, r.notes]
        )
    last = max(len(rows) + 1, 2)
    dv = DataValidation(type="list", formula1='"approved,rejected"', allow_blank=True)
    ws.add_data_validation(dv)
    dv.add(f"G2:G{last}")
    for col, width in zip("ABCDEFGH", (8, 24, 14, 11, 50, 50, 12, 40), strict=True):
        ws.column_dimensions[col].width = width
    buf = io.BytesIO()
    wb.save(buf)
    return safe_write_bytes(path, buf.getvalue())


def read_review_decisions(path: Path | str) -> list[ReviewRow]:
    wb = load_workbook(str(path), read_only=True, data_only=True)
    ws = wb.active
    assert ws is not None
    it = ws.iter_rows(values_only=True)
    header = [str(h).strip().lower() if h is not None else "" for h in next(it, ())]
    idx = {name: header.index(name) for name in XLSX_COLUMNS if name in header}
    for needed in ("domain", "variable", "decision"):
        if needed not in idx:
            wb.close()
            raise ValueError(f"review workbook is missing the {needed!r} column")

    def cell(row: tuple[object, ...], name: str) -> str:
        i = idx.get(name)
        v = row[i] if i is not None and i < len(row) else None
        return "" if v is None else str(v).strip()

    out: list[ReviewRow] = []
    for row in it:
        domain, variable = cell(row, "domain"), cell(row, "variable")
        if not domain or not variable:
            continue
        decision = cell(row, "decision").lower()
        conf_txt = cell(row, "confidence")
        try:
            conf = float(conf_txt) if conf_txt else 0.0
        except ValueError:
            conf = 0.0
        out.append(
            ReviewRow(
                domain=domain,
                variable=variable,
                op=cell(row, "op"),
                confidence=conf,
                rationale=cell(row, "rationale"),
                reason=cell(row, "reason"),
                status=decision if decision in DECISIONS else "proposed",
                decision=decision,
                notes=cell(row, "notes"),
            )
        )
    wb.close()
    return out


def apply_decisions(spec: Spec, decisions: list[ReviewRow]) -> Spec:
    """Return a new Spec with approved/rejected statuses applied. Blank decisions are skipped."""
    new = spec.model_copy(deep=True)
    index: dict[tuple[str, str], VarSpec] = {}
    for dname, dom in new.domains.items():
        for v, vs in dom.variables.items():
            index[(dname, v)] = vs
        for s in dom.supp:
            index[(dname, f"{SUPP_PREFIX}{s.qnam}")] = s
    for d in decisions:
        dec = d.decision.strip().lower()
        if not dec:
            continue
        if dec not in DECISIONS:
            raise ValueError(f"{d.domain}.{d.variable}: decision must be approved or rejected")
        target = index.get((d.domain, d.variable))
        if target is None:
            raise ValueError(f"{d.domain}.{d.variable}: no such mapping row in the spec")
        target.status = dec
        if d.notes:
            target.justification = d.notes
    return new


def auto_approve(
    spec: Spec, threshold: float = 0.8, required: dict[str, list[str]] | None = None
) -> Spec:
    """Batch mode: proposed rows at or above threshold become auto_approved (new Spec)."""
    req = _required_map(spec, required)
    new = spec.model_copy(deep=True)
    for domain, var, vs in new.all_rows():
        if vs.status != "proposed" or vs.confidence < threshold:
            continue
        if _is_required_derivation(domain, var, vs, req):
            continue
        vs.status = "auto_approved"
    return new


def unapproved_rows(spec: Spec) -> list[tuple[str, str, VarSpec]]:
    return [r for r in spec.all_rows() if r[2].status not in APPROVED_STATUSES]
