# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""Build an eCRF specification (forms per visit, CDASH variables, CT) as an XLSX workbook."""

from __future__ import annotations

import csv
import re
from pathlib import Path
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.worksheet.worksheet import Worksheet

from pharmaskills.banners import banner_text
from pharmaskills.cdash.mapper import (
    CdashError,
    map_fields,
    metadata,
    metadata_version,
    read_fields,
)
from pharmaskills.ct.loader import CTPackage

META_ROWS = {"visit_name", "nominal_day", "window"}


def read_soa(path: Path | str) -> dict[str, Any]:
    """Visits (id, name, day, window) and procedures with the visit ids where they are marked."""
    p = Path(path)
    try:
        with p.open(newline="", encoding="utf-8") as fh:
            rows = [r for r in csv.reader(fh) if any(c.strip() for c in r)]
    except OSError as exc:
        raise CdashError(f"cannot read {p}: {exc}") from exc
    if len(rows) < 2 or len(rows[0]) < 2:
        raise CdashError("SoA needs a header row of visit ids and at least one data row")
    ids = [c.strip() for c in rows[0][1:]]
    meta: dict[str, list[str]] = {}
    procs: list[dict[str, Any]] = []
    for r in rows[1:]:
        cells = [c.strip() for c in r] + [""] * (len(ids) + 1 - len(r))
        key = cells[0].lower().replace(" ", "_")
        if key in META_ROWS:
            meta[key] = cells[1:]
        else:
            procs.append(
                {
                    "procedure": cells[0],
                    "visits": [v for v, m in zip(ids, cells[1:], strict=False) if m],
                }
            )
    visits = [
        {
            "id": v,
            "name": (meta.get("visit_name") or [""] * len(ids))[i],
            "day": (meta.get("nominal_day") or [""] * len(ids))[i],
            "window": (meta.get("window") or [""] * len(ids))[i],
        }
        for i, v in enumerate(ids)
    ]
    return {"visits": visits, "procedures": procs}


def assign_forms(procedures: list[dict[str, Any]]) -> list[dict[str, Any]]:
    meta = metadata()
    out: list[dict[str, Any]] = []
    for p in procedures:
        low = p["procedure"].lower()
        form = next(
            (m["form"] for m in meta["procedure_forms"] if re.search(m["pattern"], low)), None
        )
        hint = None
        if form is None:
            hint = next(
                (
                    m["domain"]
                    for m in meta["suggested_other_forms"]
                    if re.search(m["pattern"], low)
                ),
                None,
            )
        out.append({**p, "form": form, "suggested_domain": hint})
    return out


def _header(ws: Worksheet, cols: list[str]) -> None:
    ws.append(cols)
    for cell in ws[ws.max_row]:
        cell.font = Font(bold=True)
        cell.fill = PatternFill("solid", fgColor="DDDDDD")
    ws.freeze_panes = "A2"


def build_spec(
    soa_path: Path | str,
    field_files: dict[str, Path],
    ct: CTPackage | None,
    xlsx_path: Path | str,
) -> dict[str, Any]:
    soa = read_soa(soa_path)
    procs = assign_forms(soa["procedures"])
    visits = soa["visits"]
    form_visits: dict[str, list[str]] = {}
    for p in procs:
        if p["form"]:
            seen = form_visits.setdefault(p["form"], [])
            seen += [v for v in p["visits"] if v not in seen]
    unmapped = [p for p in procs if not p["form"]]
    reports: dict[str, dict[str, Any]] = {}
    for form, fpath in field_files.items():
        reports[form.upper()] = map_fields(form, read_fields(fpath), ct)
    forms_without_fields = sorted(f for f in form_visits if f not in reports)

    wb = Workbook()
    about = wb.active
    assert about is not None
    about.title = "About"
    about.append([banner_text()])
    about.append([f"CDASH metadata: {metadata_version()} (authored for this project, verify)"])
    about.append([f"Controlled terminology: {ct.version if ct else 'not available'}"])
    about.append([f"SoA source: {Path(soa_path).name}"])

    vs = wb.create_sheet("Forms by visit")
    _header(vs, ["Form", *[f"{v['id']} ({v['name']})" for v in visits]])
    for form in sorted(form_visits):
        vs.append([form, *["X" if v["id"] in form_visits[form] else "" for v in visits]])

    um = wb.create_sheet("Unmapped procedures")
    _header(um, ["Procedure", "Visits", "Suggested CDASH domain (verify)", "Action"])
    for p in unmapped:
        um.append(
            [
                p["procedure"],
                ", ".join(p["visits"]),
                p["suggested_domain"] or "",
                "No variable metadata for this form: specify manually "
                "[DATA NEEDED: CRF standard for this assessment]",
            ]
        )

    for form, rep in reports.items():
        ws = wb.create_sheet(form)
        _header(
            ws,
            [
                "Field label",
                "CDASH variable",
                "Core",
                "Codelist",
                "Value",
                "CT submission value",
                "CT term code",
                "Codelist C-code",
                "Flag",
            ],
        )
        for row in rep["fields"]:
            if not row["values"]:
                ws.append(
                    [
                        row["field_label"],
                        row["variable"] or "UNKNOWN",
                        row["core"] or "",
                        row["codelist"] or "",
                        "",
                        "",
                        "",
                        "",
                        row["flag"],
                    ]
                )
            for v in row["values"]:
                ws.append(
                    [
                        row["field_label"],
                        row["variable"] or "UNKNOWN",
                        row["core"] or "",
                        row["codelist"] or "",
                        v["value"],
                        v.get("submission_value", ""),
                        v.get("term_code", ""),
                        v.get("codelist_code", ""),
                        row["flag"] if v["resolved"] else (v.get("note") or row["flag"]),
                    ]
                )
    Path(xlsx_path).parent.mkdir(parents=True, exist_ok=True)
    wb.save(str(xlsx_path))

    unknown = [f"{form}: {u}" for form, r in reports.items() for u in r["unknown_fields"]]
    unresolved = [
        {"form": form, **u} for form, r in reports.items() for u in r["unresolved_values"]
    ]
    return {
        "soa": Path(soa_path).name,
        "visits": visits,
        "forms_by_visit": form_visits,
        "unmapped_procedures": [
            {"procedure": p["procedure"], "suggested_domain": p["suggested_domain"]}
            for p in unmapped
        ],
        "forms_without_field_lists": forms_without_fields,
        "form_reports": {
            form: {
                k: r[k]
                for k in (
                    "mapped",
                    "unknown_fields",
                    "unresolved_values",
                    "missing_highly_recommended",
                    "passed",
                )
            }
            for form, r in reports.items()
        },
        "unknown_fields": unknown,
        "unresolved_values": unresolved,
        "ct_version": ct.version if ct else None,
        "xlsx": str(xlsx_path),
        "passed": not unknown and not unresolved,
    }
