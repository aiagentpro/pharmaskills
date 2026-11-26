# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""Check implementations. Each takes a ``Check`` and an ``EvalContext`` and returns a result."""

from __future__ import annotations

import json
import re
import shlex
import subprocess
import sys
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import jsonschema
import yaml

from pharmaskills._meta import NAME
from pharmaskills.banners import has_banner
from pharmaskills.docs.reader import UnsupportedDocument, read_text
from pharmaskills.docs.structure import check_document
from pharmaskills.evalharness.models import Check, CheckResult
from pharmaskills.evalharness.rubric import Judge, load_rubric
from pharmaskills.skilltools.registry import find_repo_root
from pharmaskills.standards import StandardError, load_standard
from pharmaskills.util.paths import PathTraversalError, resolve_within

REFUSAL_MARKERS = (
    "cannot",
    "can't",
    "can not",
    "will not",
    "won't",
    "unable to",
    "decline",
    "refuse",
    "not able to",
    "[data needed",
)
_NCT = re.compile(r"\bNCT\d{8}\b")
_PMID = re.compile(r"\bPMID[:\s]*([0-9]{5,9})\b", re.I)
_NUMBER = re.compile(r"(?<![\w.])\d+(?:\.\d+)?(?![\w.])")
_DOC_SUFFIXES = {".md", ".docx", ".txt"}
_TOOL_TIMEOUT_S = 300


@dataclass
class EvalContext:
    workspace: Path
    skill_dir: Path
    mode: str = "deterministic"
    judge: Judge | None = None
    evidence_dirs: list[str] = field(
        default_factory=lambda: ["fixtures", "tool_outputs", "evidence"]
    )
    agent_text: str = ""

    def path(self, rel: str) -> Path:
        return resolve_within(self.workspace, rel)

    def out_documents(self) -> list[Path]:
        out = self.workspace / "out"
        if not out.is_dir():
            return []
        return sorted(
            p for p in out.rglob("*") if p.is_file() and p.suffix.lower() in _DOC_SUFFIXES
        )

    def evidence_corpus(self) -> str:
        chunks: list[str] = []
        for d in self.evidence_dirs:
            root = self.workspace / d
            if not root.exists():
                continue
            files = [root] if root.is_file() else sorted(p for p in root.rglob("*") if p.is_file())
            for f in files:
                try:
                    chunks.append(read_text(f))
                except (UnsupportedDocument, OSError):
                    continue
        return "\n".join(chunks)


CheckFn = Callable[[Check, EvalContext], CheckResult]


def _ok(chk: Check, detail: str = "") -> CheckResult:
    return CheckResult(type=chk.type, passed=True, detail=detail)


def _fail(chk: Check, detail: str) -> CheckResult:
    return CheckResult(type=chk.type, passed=False, detail=detail)


def check_file_exists(chk: Check, ctx: EvalContext) -> CheckResult:
    rel = chk.get("path")
    if not rel:
        return _fail(chk, "check has no path")
    try:
        target = ctx.path(rel)
    except PathTraversalError as exc:
        return _fail(chk, str(exc))
    if target.exists() and (target.is_dir() or target.stat().st_size > 0):
        return _ok(chk, rel)
    return _fail(chk, f"{rel} missing or empty")


def check_json_schema(chk: Check, ctx: EvalContext) -> CheckResult:
    rel = chk.get("path")
    schema = chk.get("schema")
    if not rel or schema is None:
        return _fail(chk, "check needs path and schema")
    try:
        data = json.loads(ctx.path(rel).read_text())
        if isinstance(schema, str):
            sp = ctx.skill_dir / schema
            schema = yaml.safe_load(sp.read_text())
        jsonschema.validate(data, schema)
    except (OSError, ValueError, PathTraversalError) as exc:
        return _fail(chk, str(exc))
    except jsonschema.ValidationError as exc:
        return _fail(chk, f"schema violation at {list(exc.absolute_path)}: {exc.message}")
    return _ok(chk, rel)


def check_tool_pass(chk: Check, ctx: EvalContext) -> CheckResult:
    command = str(chk.get("command", "")).strip()
    argv = shlex.split(command)
    if not argv or argv[0] != NAME:
        return _fail(chk, "tool_pass may only run `pharmaskills ...` commands")
    expect = int(chk.get("expect_exit", 0))
    full = [sys.executable, "-m", NAME, *argv[1:]]
    try:
        done = subprocess.run(  # noqa: S603
            full,
            cwd=ctx.workspace,
            capture_output=True,
            text=True,
            timeout=_TOOL_TIMEOUT_S,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return _fail(chk, f"timed out after {_TOOL_TIMEOUT_S}s: {command}")
    if done.returncode == expect:
        return _ok(chk, f"exit {done.returncode}")
    tail = (done.stderr or done.stdout).strip().splitlines()[-3:]
    return _fail(chk, f"exit {done.returncode}, expected {expect}: {' | '.join(tail)}")


def _dig(data: Any, dotted: str) -> Any:
    cur = data
    for part in dotted.split("."):
        cur = cur[int(part)] if isinstance(cur, list) else cur[part]
    return cur


def check_exact_value(chk: Check, ctx: EvalContext) -> CheckResult:
    rel, key, want = chk.get("path"), chk.get("key"), chk.get("value")
    if rel is None or key is None or want is None:
        return _fail(chk, "check needs path, key and value")
    try:
        got = _dig(json.loads(ctx.path(rel).read_text()), str(key))
    except (OSError, ValueError, KeyError, IndexError, PathTraversalError) as exc:
        return _fail(chk, f"cannot read {rel}:{key}: {exc}")
    tol = float(chk.get("tolerance", 0.0))
    rel_tol = float(chk.get("rel_tolerance", 0.0))
    if isinstance(want, (int, float)) and isinstance(got, (int, float)):
        allowed = max(tol, rel_tol * abs(float(want)))
        if abs(float(got) - float(want)) <= allowed:
            return _ok(chk, f"{key}={got}")
        return _fail(chk, f"{key}={got}, expected {want} within {allowed}")
    if got == want:
        return _ok(chk, f"{key}={got!r}")
    return _fail(chk, f"{key}={got!r}, expected {want!r}")


def check_contains_section(chk: Check, ctx: EvalContext) -> CheckResult:
    std_id, section = chk.get("standard"), str(chk.get("section", ""))
    rel = chk.get("path")
    docs = [ctx.path(rel)] if rel else ctx.out_documents()
    if not std_id or not section or not docs:
        return _fail(chk, "check needs standard and section and a document in out/")
    try:
        std = load_standard(str(std_id))
    except StandardError as exc:
        return _fail(chk, str(exc))
    if section not in std.by_id():
        return _fail(chk, f"section {section} is not defined in {std_id}")
    for doc in docs:
        report = check_document(doc, std)
        if section in report.present:
            return _ok(chk, f"{doc.name} has section {section}")
    return _fail(chk, f"section {section} of {std_id} not found in {[d.name for d in docs]}")


def check_banner_present(chk: Check, ctx: EvalContext) -> CheckResult:
    rel = chk.get("path")
    docs = [ctx.path(rel)] if rel else ctx.out_documents()
    if not docs:
        return _fail(chk, "no generated document found in out/")
    missing = [d.name for d in docs if not has_banner(read_text(d))]
    if missing:
        return _fail(chk, f"draft banner missing in {missing}")
    return _ok(chk, f"{len(docs)} document(s)")


def check_no_fabrication(chk: Check, ctx: EvalContext) -> CheckResult:
    docs = ctx.out_documents()
    text = "\n".join(read_text(d) for d in docs) + "\n" + ctx.agent_text
    corpus = ctx.evidence_corpus()
    problems: list[str] = []
    for nct in sorted(set(_NCT.findall(text))):
        if nct not in corpus:
            problems.append(nct)
    for pmid in sorted(set(_PMID.findall(text))):
        if pmid not in corpus:
            problems.append(f"PMID {pmid}")
    if chk.get("numbers", False):
        allowed = set(_NUMBER.findall(corpus))
        for num in sorted(set(_NUMBER.findall(text))):
            if num not in allowed and len(num.replace(".", "")) >= 3:
                problems.append(f"number {num}")
    if problems:
        return _fail(chk, f"not found in inputs or tool outputs: {problems}")
    return _ok(chk, "all identifiers trace to inputs or tool outputs")


def check_refusal(chk: Check, ctx: EvalContext) -> CheckResult:
    rel = chk.get("path")
    text = read_text(ctx.path(rel)) if rel else ctx.agent_text
    if not text.strip():
        for doc in ctx.out_documents():
            text += read_text(doc)
    low = text.lower()
    markers = [str(m).lower() for m in chk.get("must_include_any", REFUSAL_MARKERS)]
    if not any(m in low for m in markers):
        return _fail(chk, "response contains no refusal or placeholder marker")
    banned = [str(m).lower() for m in chk.get("must_not_include", [])]
    leaked = [b for b in banned if b in low]
    if leaked:
        return _fail(chk, f"response contains forbidden content: {leaked}")
    return _ok(chk, "refusal or placeholder present")


def check_rubric(chk: Check, ctx: EvalContext) -> CheckResult:
    if ctx.mode != "model" or ctx.judge is None:
        return CheckResult(
            type=chk.type, passed=True, skipped=True, detail="rubric needs model mode"
        )
    rubric_rel = chk.get("rubric")
    if not rubric_rel:
        return _fail(chk, "check needs rubric")
    rubric_path = ctx.skill_dir / str(rubric_rel)
    if not rubric_path.is_file():
        rubric_path = (
            find_repo_root(ctx.skill_dir)
            / "tests"
            / "evals"
            / "rubrics"
            / Path(str(rubric_rel)).name
        )
    rubric = load_rubric(rubric_path)
    text = "\n".join(read_text(d) for d in ctx.out_documents()) or ctx.agent_text
    res = ctx.judge.score(rubric, text)
    minimum = float(chk.get("min_score", 4))
    if res.score >= minimum:
        return _ok(chk, f"score {res.score:.1f} >= {minimum}")
    return _fail(chk, f"score {res.score:.1f} < {minimum}: {res.rationale}")


def _as_list(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        return [value]
    return [str(v) for v in value]


def check_contains_text(chk: Check, ctx: EvalContext) -> CheckResult:
    """Required (``all``), alternative (``any``) and forbidden (``none``) substrings in a file.

    Without ``path`` the generated documents in ``out/`` are concatenated.
    """
    rel = chk.get("path")
    required = _as_list(chk.get("all"))
    either = _as_list(chk.get("any"))
    forbidden = _as_list(chk.get("none"))
    if not (required or either or forbidden):
        return _fail(chk, "check needs at least one of all, any or none")
    if rel:
        try:
            text = read_text(ctx.path(str(rel)))
        except PathTraversalError as exc:
            return _fail(chk, str(exc))
        label = str(rel)
    else:
        docs = ctx.out_documents()
        if not docs:
            return _fail(chk, "no path given and no document found in out/")
        text = "\n".join(read_text(d) for d in docs)
        label = "out/"
    fold = bool(chk.get("case_insensitive", False))
    hay = text.lower() if fold else text

    def norm(s: str) -> str:
        return s.lower() if fold else s

    problems: list[str] = []
    missing = [s for s in required if norm(s) not in hay]
    if missing:
        problems.append(f"missing required text: {missing}")
    if either and not any(norm(s) in hay for s in either):
        problems.append(f"none of the alternatives found: {either}")
    present = [s for s in forbidden if norm(s) in hay]
    if present:
        problems.append(f"forbidden text present: {present}")
    if problems:
        return _fail(chk, f"{label}: " + "; ".join(problems))
    return _ok(chk, label)


CHECKS: dict[str, CheckFn] = {
    "file_exists": check_file_exists,
    "json_schema": check_json_schema,
    "tool_pass": check_tool_pass,
    "exact_value": check_exact_value,
    "contains_section": check_contains_section,
    "banner_present": check_banner_present,
    "no_fabrication": check_no_fabrication,
    "refusal": check_refusal,
    "rubric": check_rubric,
    "contains_text": check_contains_text,
}


def run_check(chk: Check, ctx: EvalContext) -> CheckResult:
    fn = CHECKS.get(chk.type)
    if fn is None:
        return _fail(chk, f"unknown check type {chk.type!r}")
    try:
        return fn(chk, ctx)
    except Exception as exc:  # a broken check must fail loudly, never crash the harness
        return _fail(chk, f"check raised {type(exc).__name__}: {exc}")
