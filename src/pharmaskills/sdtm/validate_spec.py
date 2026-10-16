# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""Deterministic validation of a mapping spec (pipeline step 4)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import polars as pl

from pharmaskills.ct.loader import CTPackage
from pharmaskills.sdtm.expr import ExprError, parse_expression
from pharmaskills.sdtm.metadata import SdtmigMetadata, load_metadata
from pharmaskills.sdtm.order import OrderError, order_variables
from pharmaskills.sdtm.spec import OPS, DomainSpec, Spec, VarSpec

REQUIRED_PARAMS: dict[str, tuple[str, ...]] = {
    "direct": ("src",),
    "constant": ("value",),
    "concat": ("src",),
    "ct_map": ("src", "values"),
    "iso8601": ("src", "formats"),
    "study_day": ("dtc",),
    "seq": (),
    "epoch": ("dtc",),
    "lookup": ("from_", "on"),
    "unit_convert": ("test", "src", "unit"),
    "baseline_flag": ("dtc",),
    "expr": ("value",),
    "supp": ("qnam", "src"),
}


@dataclass
class SpecIssue:
    domain: str
    variable: str
    severity: str  # error | warning
    code: str
    message: str

    def to_dict(self) -> dict[str, Any]:
        return self.__dict__.copy()


@dataclass
class SpecReport:
    issues: list[SpecIssue]

    @property
    def errors(self) -> list[SpecIssue]:
        return [i for i in self.issues if i.severity == "error"]

    @property
    def ok(self) -> bool:
        return not self.errors

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "errors": len(self.errors),
            "warnings": len([i for i in self.issues if i.severity == "warning"]),
            "issues": [i.to_dict() for i in self.issues],
        }


def _source_columns(
    d: DomainSpec, raw_columns: dict[str, list[str]], derived: set[str]
) -> set[str]:
    cols: set[str] = set(derived)
    if d.source in raw_columns:
        cols |= set(raw_columns[d.source])
        cols |= {f"{d.source}.{c}" for c in raw_columns[d.source]}
    for j in d.joins:
        for c in raw_columns.get(j.file, []):
            cols.add(f"{j.file}.{c}")
    if d.transpose is not None:
        cols = (
            set(derived)
            | set(d.transpose.id)
            | {d.transpose.value_column, d.transpose.source_column_name}
        )
        for consts in d.transpose.columns.values():
            cols |= set(consts)
        for c in list(d.transpose.id):
            if "." not in c:
                cols.add(f"{d.source}.{c}")
        cols |= {c for c in set(d.transpose.id) if "." in c}
    return cols


def validate_spec(
    spec: Spec,
    raw_columns: dict[str, list[str]] | None = None,
    ct: CTPackage | None = None,
    metadata: SdtmigMetadata | None = None,
    extra_files: dict[str, list[str]] | None = None,
) -> SpecReport:
    md = metadata or load_metadata()
    issues: list[SpecIssue] = []

    def add(domain: str, var: str, sev: str, code: str, msg: str) -> None:
        issues.append(SpecIssue(domain, var, sev, code, msg))

    files = dict(raw_columns or {})
    files.update(extra_files or {})
    files.setdefault(
        "study.trial_summary",
        ["TSPARMCD", "TSPARM", "TSVAL", "TSVALCD", "TSVCDREF", "TSVCDVER", "TSGRPID"],
    )
    for dname, dom in spec.domains.items():
        meta = md.domain(dname)
        if meta is None:
            add(dname, "", "error", "S001", f"domain {dname} is not in SDTMIG {md.version}")
            continue
        if (
            raw_columns is not None
            and dom.source not in raw_columns
            and dom.source != "study.trial_summary"
        ):
            add(dname, "", "error", "S002", f"source file {dom.source!r} not found")
        for j in dom.joins:
            if raw_columns is not None and j.file not in raw_columns:
                add(dname, j.file, "error", "S002", f"join file {j.file!r} not found")
        derived: set[str] = set()
        try:
            ordered = order_variables(
                dname, dom, _source_columns(dom, files, set()) if raw_columns is not None else None
            )
        except OrderError as exc:
            add(dname, "", "error", "S033", str(exc))
            ordered = list(dom.variables)
        for var in ordered:
            _check_var(
                dname, var, dom.variables[var], dom, meta, derived, files, raw_columns, ct, add
            )
            derived.add(var)
        for s in dom.supp:
            _check_var(dname, f"SUPP:{s.qnam}", s, dom, meta, derived, files, raw_columns, ct, add)
        defined = set(dom.variables)
        for req in meta.required():
            if req not in defined:
                add(dname, req, "error", "S010", f"Required variable {req} is not mapped")
        for exp in meta.expected():
            if exp not in defined and exp not in dom.omit:
                add(
                    dname,
                    exp,
                    "warning",
                    "S011",
                    f"Expected variable {exp} is neither mapped nor justified in 'omit'",
                )
        for var in dom.omit:
            if meta.var(var) is None:
                add(dname, var, "warning", "S012", f"omit lists unknown variable {var}")
        if dom.omit and any(not str(reason).strip() for reason in dom.omit.values()):
            add(dname, "", "warning", "S013", "omit entries need a reason")
    return SpecReport(issues)


def _check_var(
    dname: str,
    var: str,
    vs: VarSpec,
    dom: DomainSpec,
    meta: Any,
    derived: set[str],
    files: dict[str, list[str]],
    raw_columns: dict[str, list[str]] | None,
    ct: CTPackage | None,
    add: Any,
) -> None:
    is_supp = var.startswith("SUPP:")
    if vs.op not in OPS:
        add(dname, var, "error", "S020", f"unknown operation {vs.op!r}")
        return
    if is_supp and vs.op != "supp":
        add(dname, var, "error", "S021", "entries in 'supp' must use op: supp")
    if not is_supp:
        if vs.op == "supp":
            add(dname, var, "error", "S021", "op 'supp' belongs in the domain 'supp' list")
        if meta.var(var) is None and not var.startswith("_"):
            add(
                dname,
                var,
                "error",
                "S022",
                f"{var} is not an SDTMIG variable of {dname}; route it with a 'supp' entry",
            )
    for need in REQUIRED_PARAMS.get(vs.op, ()):
        if getattr(vs, need) in (None, "", []):
            add(dname, var, "error", "S023", f"{vs.op} requires '{need.rstrip('_')}'")
    if vs.op == "expr" and isinstance(vs.value, str):
        try:
            expr = parse_expression(vs.value)
        except ExprError as exc:
            add(dname, var, "error", "S024", f"expression does not parse: {exc}")
        else:
            known = _source_columns(dom, files, derived)
            known_alias = known | {k.replace(".", "__") for k in known}
            for name in sorted(expr.names - known_alias):
                add(dname, var, "error", "S025", f"expression refers to unknown name {name!r}")
    if vs.op in ("direct", "concat", "ct_map", "iso8601", "unit_convert") or is_supp:
        known = _source_columns(dom, files, derived)
        for src in vs.sources():
            if raw_columns is not None and src not in known:
                add(dname, var, "error", "S026", f"source column {src!r} does not exist")
    if vs.op in ("study_day", "epoch", "baseline_flag") and vs.dtc and vs.dtc not in derived:
        add(dname, var, "error", "S027", f"{vs.op} uses {vs.dtc!r} which is not derived earlier")
    if vs.op == "seq":
        for c in [*(vs.by or []), *(vs.sort or [])]:
            known = _source_columns(dom, files, derived)
            if raw_columns is not None and c not in known:
                add(dname, var, "error", "S028", f"seq refers to unknown column {c!r}")
    if vs.op == "lookup" and vs.from_ and raw_columns is not None:
        file, _, col = vs.from_.partition(".")
        if file not in files or col not in files.get(file, []):
            add(dname, var, "error", "S029", f"lookup source {vs.from_!r} does not exist")
    if vs.op == "ct_map" and vs.codelist and ct is not None and ct.codelist(vs.codelist) is None:
        add(dname, var, "error", "S030", f"codelist {vs.codelist} not found in CT {ct.version}")
    if vs.op == "ct_map" and vs.codelist and ct is not None and vs.values:
        cl = ct.codelist(vs.codelist)
        if cl is not None and not cl.extensible and not vs.passthrough:
            bad = sorted(
                {str(v) for v in vs.values.values() if v is not None and str(v) not in cl.terms}
            )
            for b in bad:
                add(
                    dname,
                    var,
                    "error",
                    "S031",
                    f"target value {b!r} is not in non-extensible codelist {cl.code}",
                )
    if not (0.0 <= vs.confidence <= 1.0):
        add(dname, var, "error", "S032", "confidence must be between 0 and 1")


def raw_columns_of(raw: dict[str, pl.DataFrame]) -> dict[str, list[str]]:
    return {k: [c for c in v.columns if not c.startswith("__")] for k, v in raw.items()}
