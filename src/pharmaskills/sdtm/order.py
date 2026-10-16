# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""Dependency ordering of the variables of a domain (spec authors need not order them).

Reference semantics (also used by the engine):

* ``file.COLUMN`` always means the raw column.
* ``@NAME`` (and ``v_NAME`` inside ``expr``) always means the derived variable ``NAME``.
* A plain name used as a *data source* (``src``, ``on`` left side is derived) means the raw
  column when one exists with that name, otherwise the derived variable.
* A plain name used as a *derived reference* (``dtc``, ``by``, ``sort``, ``test``, ``unit``,
  ``result``) means the derived variable when one exists, otherwise the raw column.
"""

from __future__ import annotations

from pharmaskills.sdtm.expr import ExprError, parse_expression
from pharmaskills.sdtm.spec import DomainSpec, VarSpec

REF_OPS = {"study_day", "epoch", "baseline_flag"}
REF_VARS = ("RFSTDTC", "RFXSTDTC")
DERIVED_PREFIXES = ("@", "v_")


class OrderError(ValueError):
    pass


def derived_name(ref: str) -> str | None:
    """The derived variable named by an explicit reference, if it is one."""
    if ref.startswith("@"):
        return ref[1:]
    return None


def _source_refs(vs: VarSpec) -> list[str]:
    refs = list(vs.sources())
    if vs.op == "unit_convert" and vs.src is not None:
        refs = list(vs.sources())
    return refs


def _derived_refs(vs: VarSpec) -> list[str]:
    refs: list[str] = []
    for single in (vs.dtc, vs.result, vs.test, vs.unit):
        if single:
            refs.append(single)
    refs.extend(vs.by or [])
    refs.extend(vs.sort or [])
    if vs.op == "lookup" and vs.on is not None:
        refs.extend([vs.on] if isinstance(vs.on, str) else list(vs.on))
    return refs


def dependencies(
    domain: str, dspec: DomainSpec, var: str, raw_cols: set[str] | None = None
) -> set[str]:
    vs = dspec.variables[var]
    raw = raw_cols or set()
    variables = dspec.variables
    deps: set[str] = set()

    def strip(ref: str) -> str:
        return ref.split(".", 1)[1] if ref.startswith(f"{dspec.source}.") else ref

    for ref in _source_refs(vs):
        d = derived_name(ref)
        if d is not None:
            if d in variables and d != var:
                deps.add(d)
            continue
        if "." in ref and not ref.startswith(f"{dspec.source}."):
            continue  # joined raw column
        name = strip(ref)
        if name in raw or ref.startswith(f"{dspec.source}."):
            continue
        if name in variables and name != var:
            deps.add(name)
    for ref in _derived_refs(vs):
        name = derived_name(ref) or strip(ref)
        if name in variables and name != var:
            deps.add(name)
    if vs.op == "expr" and isinstance(vs.value, str):
        try:
            names = parse_expression(vs.value).names
        except ExprError:
            names = set()
        for n in names:
            if n.startswith("v_") and n[2:] in variables and n[2:] != var:
                deps.add(n[2:])
            elif n in variables and n not in raw and n != var:
                deps.add(n)
    if vs.op in REF_OPS:
        if "USUBJID" in variables and var != "USUBJID":
            deps.add("USUBJID")
        if domain == "DM":
            deps.update(v for v in REF_VARS if v in variables and v != var)
    return deps


def order_variables(domain: str, dspec: DomainSpec, raw_cols: set[str] | None = None) -> list[str]:
    """Topological order that keeps the author's order wherever dependencies allow."""
    names = list(dspec.variables)
    deps = {v: dependencies(domain, dspec, v, raw_cols) for v in names}
    done: list[str] = []
    placed: set[str] = set()
    remaining = names[:]
    while remaining:
        progressed = False
        for v in list(remaining):
            if deps[v] <= placed:
                done.append(v)
                placed.add(v)
                remaining.remove(v)
                progressed = True
                break
        if not progressed:
            raise OrderError(f"{domain}: circular dependency among variables {sorted(remaining)}")
    return done
