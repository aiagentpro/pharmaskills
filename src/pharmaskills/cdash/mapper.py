# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""Map collected field labels to CDASH variables and resolve codelist values with CT."""

from __future__ import annotations

import csv
import difflib
import re
from dataclasses import dataclass
from functools import lru_cache
from importlib import resources
from pathlib import Path
from typing import Any

import yaml

from pharmaskills.ct.loader import CTPackage

FUZZY_CUTOFF = 0.88


class CdashError(ValueError):
    """Unknown form, bad fields file or unreadable metadata."""


@dataclass(frozen=True)
class Variable:
    name: str
    label: str
    core: str
    codelist: str
    uncertain: bool
    note: str
    aliases: tuple[str, ...]


def norm(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9]+", " ", text.lower())).strip()


@lru_cache(maxsize=1)
def _raw_metadata() -> dict[str, Any]:
    text = resources.files("pharmaskills.cdash").joinpath("data/cdash.yaml").read_text("utf-8")
    data = yaml.safe_load(text)
    if not isinstance(data, dict) or "forms" not in data:
        raise CdashError("cdash.yaml is malformed")
    return data


def metadata() -> dict[str, Any]:
    """The authored CDASH metadata mapping (forms, procedure map)."""
    return _raw_metadata()


def forms() -> list[str]:
    return sorted(_raw_metadata()["forms"])


def metadata_version() -> str:
    return str(_raw_metadata().get("version", ""))


def form_variables(form: str) -> list[Variable]:
    meta = _raw_metadata()["forms"]
    key = form.upper()
    if key not in meta:
        raise CdashError(f"unknown form {form!r}; supported: {', '.join(forms())}")
    return [
        Variable(
            name=v["name"],
            label=v["label"],
            core=v["core"],
            codelist=v.get("codelist", ""),
            uncertain=bool(v.get("uncertain", False)),
            note=str(v.get("note", "")),
            aliases=tuple(v.get("aliases", [])),
        )
        for v in meta[key]["variables"]
    ]


def read_fields(path: Path | str) -> list[dict[str, str]]:
    """CSV with a ``label`` column and an optional ``values`` column (semicolon separated)."""
    p = Path(path)
    try:
        with p.open(newline="", encoding="utf-8") as fh:
            reader = csv.DictReader(fh)
            if not reader.fieldnames or "label" not in [f.strip() for f in reader.fieldnames]:
                raise CdashError("fields file needs a 'label' column")
            return [
                {k.strip(): (v or "").strip() for k, v in row.items() if k}
                for row in reader
                if (row.get("label") or "").strip()
            ]
    except OSError as exc:
        raise CdashError(f"cannot read {p}: {exc}") from exc


def _match(label: str, variables: list[Variable]) -> tuple[Variable | None, str, float]:
    key = norm(label)
    for v in variables:
        if key in (norm(v.label), norm(v.name)):
            return v, "exact", 1.0
    for v in variables:
        if key in {norm(a) for a in v.aliases}:
            return v, "alias", 1.0
    pool: dict[str, Variable] = {}
    for v in variables:
        for cand in (v.label, *v.aliases):
            pool.setdefault(norm(cand), v)
    close = difflib.get_close_matches(key, list(pool), n=1, cutoff=FUZZY_CUTOFF)
    if close:
        ratio = difflib.SequenceMatcher(None, key, close[0]).ratio()
        return pool[close[0]], "fuzzy", round(ratio, 2)
    return None, "none", 0.0


def _resolve_values(values: list[str], codelist: str, ct: CTPackage | None) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for val in values:
        entry: dict[str, Any] = {"value": val, "resolved": False}
        if ct is None:
            entry["note"] = "no CT package available (run `pharmaskills ct sync` or pass --ct-file)"
        elif ct.codelist(codelist) is None:
            entry["note"] = f"codelist {codelist} not in CT {ct.version}"
        else:
            cl = ct.codelist(codelist)
            hits = ct.lookup(val, codelist)
            if hits:
                h = hits[0]
                entry.update(
                    resolved=True,
                    submission_value=h.submission_value,
                    term_code=h.term_code,
                    codelist_code=h.codelist_code,
                    codelist=h.codelist_submission,
                    match=h.match,
                )
            else:
                extensible = bool(cl and cl.extensible)
                entry["note"] = "term not in codelist" + (
                    " (extensible: sponsor term possible, document it)" if extensible else ""
                )
        out.append(entry)
    return out


def map_fields(
    form: str, fields: list[dict[str, str]], ct: CTPackage | None = None
) -> dict[str, Any]:
    variables = form_variables(form)
    rows: list[dict[str, Any]] = []
    used: set[str] = set()
    for f in fields:
        var, kind, score = _match(f["label"], variables)
        values = [v.strip() for v in f.get("values", "").split(";") if v.strip()]
        row: dict[str, Any] = {
            "field_label": f["label"],
            "match": kind,
            "score": score,
            "variable": var.name if var else None,
            "cdash_label": var.label if var else None,
            "core": var.core if var else None,
            "codelist": (var.codelist or None) if var else None,
            "uncertain": bool(var.uncertain) if var else None,
            "flag": "",
            "values": [],
        }
        if var is None:
            row["flag"] = "unknown field: no CDASH variable matched; review, do not invent"
        else:
            if var.name in used:
                row["flag"] = f"duplicate mapping to {var.name}"
            used.add(var.name)
            if kind == "fuzzy":
                row["flag"] = (row["flag"] + "; " if row["flag"] else "") + "fuzzy match, confirm"
            if var.uncertain:
                row["flag"] = (row["flag"] + "; " if row["flag"] else "") + (
                    "variable metadata uncertain: " + (var.note or "verify against CDASHIG")
                )
            if values and var.codelist:
                row["values"] = _resolve_values(values, var.codelist, ct)
            elif values:
                row["values"] = [
                    {"value": v, "resolved": False, "note": "no codelist for this variable"}
                    for v in values
                ]
        rows.append(row)
    unknown = [r["field_label"] for r in rows if r["variable"] is None]
    unresolved = [
        {"field": r["field_label"], "value": v["value"], "note": v.get("note", "")}
        for r in rows
        for v in r["values"]
        if not v["resolved"]
    ]
    missing_hr = [v.name for v in variables if v.core == "HR" and v.name not in used]
    return {
        "form": form.upper(),
        "cdash_metadata": metadata_version(),
        "ct_version": ct.version if ct else None,
        "fields": rows,
        "unknown_fields": unknown,
        "unresolved_values": unresolved,
        "missing_highly_recommended": missing_hr,
        "mapped": len(rows) - len(unknown),
        "passed": not unknown and not unresolved,
    }
