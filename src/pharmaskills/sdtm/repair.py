# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""Bounded repair loop (pipeline step 9): spec changes only, never data edits.

Each iteration: build, validate, collect errors, ask a proposer for a spec patch, validate the
patched spec deterministically, rebuild. Maximum iterations from config (default 5). Circuit
breaker: stop early when the error count does not fall between two iterations.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, Protocol

import yaml

from pharmaskills.ct.loader import CTPackage
from pharmaskills.sdtm.models import ModelClient
from pharmaskills.sdtm.prompts import render
from pharmaskills.sdtm.propose import dsl_reference
from pharmaskills.sdtm.spec import Spec, VarSpec, dump_spec
from pharmaskills.sdtm.validate_spec import SpecReport

Issue = dict[str, Any]  # rule, domain, variable, severity, count, message
Change = dict[str, Any]  # domain, variable, action, mapping, rationale
BuildAndValidate = Callable[[Spec], tuple[list[Issue], int]]


class Proposer(Protocol):
    name: str

    def propose(self, spec: Spec, issues: list[Issue]) -> list[Change]: ...


@dataclass
class IterationLog:
    iteration: int
    errors_before: int
    changes: list[Change] = field(default_factory=list)
    rejected: list[str] = field(default_factory=list)
    errors_after: int | None = None
    verdict: str = ""

    def to_dict(self) -> dict[str, Any]:
        return self.__dict__.copy()


@dataclass
class RepairOutcome:
    spec: Spec
    iterations: list[IterationLog]
    converged: bool
    remaining: list[Issue]
    stopped_reason: str


def apply_changes(spec: Spec, changes: list[Change]) -> tuple[Spec, list[str]]:
    """Return a new spec with ``changes`` applied, plus a list of rejected change reasons."""
    new = spec.model_copy(deep=True)
    rejected: list[str] = []
    for ch in changes:
        dom = new.domains.get(str(ch.get("domain", "")))
        var = str(ch.get("variable", ""))
        action = str(ch.get("action", "set"))
        if dom is None:
            rejected.append(f"unknown domain in change: {ch.get('domain')!r}")
            continue
        try:
            if var.startswith("SUPP:"):
                qnam = var[5:]
                dom.supp = [s for s in dom.supp if s.qnam != qnam]
                if action == "set":
                    dom.supp.append(VarSpec.model_validate({**ch["mapping"], "op": "supp"}))
            elif action == "remove":
                dom.variables.pop(var, None)
            else:
                dom.variables[var] = VarSpec.model_validate(ch["mapping"])
        except Exception as exc:
            rejected.append(f"{ch.get('domain')}.{var}: invalid mapping ({exc})")
    return new, rejected


class HeuristicRepairer:
    """Fixes the issues that controlled terminology can resolve deterministically."""

    name = "heuristic"

    def __init__(self, ct: CTPackage | None) -> None:
        self.ct = ct

    def propose(self, spec: Spec, issues: list[Issue]) -> list[Change]:
        changes: dict[tuple[str, str], Change] = {}
        if self.ct is None:
            return []
        for issue in issues:
            dom, var = issue["domain"], issue["variable"]
            dspec = spec.domains.get(dom)
            if dspec is None or var not in dspec.variables:
                continue
            vs = dspec.variables[var]
            if vs.op != "ct_map" or not vs.codelist:
                continue
            key = (dom, var)
            current = changes.get(key)
            mapping = (
                VarSpec.model_validate(current["mapping"]) if current else vs.model_copy(deep=True)
            )
            values = dict(mapping.values or {})
            fixed: list[str] = []
            m = re.search(r"value '(.+?)' from .* has no mapping", issue["message"])
            if m:
                raw_value = m.group(1)
                hits = self.ct.lookup(raw_value, vs.codelist)
                if hits:
                    values[raw_value] = hits[0].submission_value
                    fixed.append(f"{raw_value} -> {hits[0].submission_value}")
                else:
                    cl = self.ct.codelist(vs.codelist)
                    cands = (
                        [x for x in cl.terms if x.lower().startswith(raw_value.lower())]
                        if cl is not None and len(raw_value) >= 3
                        else []
                    )
                    if len(cands) == 1:
                        values[raw_value] = cands[0]
                        fixed.append(f"{raw_value} -> {cands[0]} (unique prefix match, review)")
            m2 = re.search(r"value '(.+?)' is not a submission value", issue["message"])
            if m2:
                bad = m2.group(1)
                hits = self.ct.lookup(bad, vs.codelist)
                if hits and hits[0].submission_value != bad:
                    for k, tv in list(values.items()):
                        if str(tv) == bad:
                            values[k] = hits[0].submission_value
                            fixed.append(f"target {bad} -> {hits[0].submission_value}")
            if fixed:
                mapping.values = values
                changes[key] = {
                    "domain": dom,
                    "variable": var,
                    "action": "set",
                    "mapping": mapping.model_dump(by_alias=True, exclude_none=True),
                    "rationale": "controlled terminology lookup: " + "; ".join(fixed),
                }
        return list(changes.values())


class LLMRepairer:
    name = "model"

    def __init__(self, client: ModelClient, ct: CTPackage | None) -> None:
        self.client = client
        self.ct = ct
        self.name = f"model:{client.name}"

    def propose(self, spec: Spec, issues: list[Issue]) -> list[Change]:
        domains = sorted({i["domain"] for i in issues if i["domain"] in spec.domains})
        sub = spec.model_copy(deep=True)
        sub.domains = {d: sub.domains[d] for d in domains}
        codelists: dict[str, list[str]] = {}
        if self.ct is not None:
            for d in domains:
                for vs in spec.domains[d].variables.values():
                    if vs.codelist and (cl := self.ct.codelist(vs.codelist)):
                        codelists[cl.code] = cl.values()[:40]
        system, user = render(
            "repair",
            spec=dump_spec(sub),
            issues=json.dumps(
                [
                    {k: i[k] for k in ("rule", "domain", "variable", "count", "message")}
                    for i in issues[:40]
                ],
                indent=1,
            ),
            codelists=json.dumps(codelists, indent=1),
            dsl=dsl_reference(),
        )
        text = self.client.complete(system, user)
        m = re.search(r"```(?:yaml|yml)?\s*\n(.*?)```", text, re.S)
        data = yaml.safe_load(m.group(1) if m else text)
        changes = data.get("changes", []) if isinstance(data, dict) else []
        return [c for c in changes if isinstance(c, dict)]


def error_total(issues: list[Issue]) -> int:
    return sum(int(i.get("count", 1)) for i in issues if i.get("severity") == "error")


def repair_loop(
    spec: Spec,
    evaluate: BuildAndValidate,
    proposer: Proposer,
    check_spec: Callable[[Spec], SpecReport],
    max_iter: int = 5,
) -> RepairOutcome:
    """``evaluate(spec)`` returns (issues, error_count)."""
    log: list[IterationLog] = []
    issues, errors = evaluate(spec)
    if errors == 0:
        return RepairOutcome(spec, log, True, issues, "no errors")
    best_errors = errors
    for it in range(1, max_iter + 1):
        entry = IterationLog(it, errors)
        todo = [i for i in issues if i.get("severity") == "error"]
        try:
            changes = proposer.propose(spec, todo)
        except Exception as exc:
            entry.verdict = f"proposer failed: {exc}"
            log.append(entry)
            return RepairOutcome(spec, log, False, todo, "proposer failure")
        if not changes:
            entry.verdict = "no changes proposed"
            log.append(entry)
            return RepairOutcome(spec, log, False, todo, "no further proposals")
        candidate, rejected = apply_changes(spec, changes)
        entry.changes = changes
        entry.rejected = rejected
        report = check_spec(candidate)
        if not report.ok:
            entry.rejected += [f"{e.domain}.{e.variable}: {e.message}" for e in report.errors[:10]]
            entry.verdict = "patched spec failed deterministic validation; change discarded"
            log.append(entry)
            return RepairOutcome(spec, log, False, todo, "validator rejected the proposal")
        new_issues, new_errors = evaluate(candidate)
        entry.errors_after = new_errors
        if new_errors >= errors:
            entry.verdict = "error count did not fall; circuit breaker"
            log.append(entry)
            return RepairOutcome(spec, log, False, todo, "circuit breaker: errors did not fall")
        entry.verdict = "accepted"
        log.append(entry)
        spec, issues, errors = candidate, new_issues, new_errors
        best_errors = min(best_errors, errors)
        if errors == 0:
            return RepairOutcome(spec, log, True, issues, "converged")
    return RepairOutcome(
        spec,
        log,
        False,
        [i for i in issues if i.get("severity") == "error"],
        f"maximum iterations ({max_iter}) reached",
    )
