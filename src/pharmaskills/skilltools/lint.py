# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""Skill lint: enforces the authoring contract of PRD s8 and the s17 skill-lint layer."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import yaml

from pharmaskills.qa.dashcheck import find_dashes
from pharmaskills.skilltools.frontmatter import FrontmatterError, parse_skill_file
from pharmaskills.skilltools.registry import MILESTONES, STAGES, list_skill_dirs

REQUIRED_SECTIONS = [
    "purpose",
    "when to use",
    "inputs",
    "workflow",
    "output contract",
    "verification",
    "guardrails",
    "references",
    "examples",
]
REQUIRED_META_KEYS = [
    "stage",
    "tier",
    "standards",
    "tools",
    "inputs",
    "outputs",
    "gxp_note",
    "min_pharmaskills",
    "lifecycle",
]
MAX_DESCRIPTION = 300
MAX_BODY_LINES = 400
MIN_EVAL_CASES = 3

_REF_PATH = re.compile(r"`((?:references|templates|scripts)/[A-Za-z0-9_./-]+)`")
_TEXT_SUFFIXES = {".md", ".yaml", ".yml", ".json", ".txt", ".py", ".csv", ".toml"}


@dataclass(frozen=True)
class LintIssue:
    skill: str
    code: str
    message: str

    def __str__(self) -> str:
        return f"{self.skill}: {self.code} {self.message}"


def _eval_cases(folder: Path) -> list[Path]:
    return sorted((folder / "evals" / "cases").glob("*.yaml"))


def _has_adversarial_or_edge(cases: list[Path]) -> bool:
    for case in cases:
        try:
            data = yaml.safe_load(case.read_text()) or {}
        except yaml.YAMLError:
            continue
        tags = {str(t).lower() for t in data.get("tags", []) or []}
        if tags & {"adversarial", "edge", "edge-case", "refusal"}:
            return True
        kinds = {str(c.get("type")) for c in data.get("checks", []) or [] if isinstance(c, dict)}
        if kinds & {"refusal", "no_fabrication"}:
            return True
    return False


def lint_skill(folder: Path, repo_root: Path) -> list[LintIssue]:
    sid = folder.name
    issues: list[LintIssue] = []

    def add(code: str, msg: str) -> None:
        issues.append(LintIssue(sid, code, msg))

    skill_md = folder / "SKILL.md"
    if not skill_md.is_file():
        add("SK001", "SKILL.md is missing")
        return issues
    try:
        doc = parse_skill_file(skill_md)
    except FrontmatterError as exc:
        add("SK002", str(exc))
        return issues

    meta = doc.meta
    if meta.get("name") != sid:
        add("SK004", f"frontmatter name {meta.get('name')!r} must equal folder name {sid!r}")
    desc = str(meta.get("description", ""))
    if not desc.strip():
        add("SK005", "description is empty")
    elif len(desc) >= MAX_DESCRIPTION:
        add("SK005", f"description is {len(desc)} characters; must be under {MAX_DESCRIPTION}")
    if not meta.get("license"):
        add("SK003", "frontmatter key 'license' is missing")
    md = meta.get("metadata")
    if not isinstance(md, dict):
        add("SK003", "frontmatter key 'metadata' must be a mapping")
        md = {}
    for key in REQUIRED_META_KEYS:
        if key not in md:
            add("SK003", f"metadata.{key} is missing")
    if md.get("stage") is not None and md.get("stage") not in STAGES:
        add("SK006", f"metadata.stage {md.get('stage')!r} not in {STAGES}")
    if md.get("tier") is not None and md.get("tier") not in (1, 2):
        add("SK006", f"metadata.tier {md.get('tier')!r} must be 1 or 2")
    span = md.get("lifecycle")
    if span is not None and not (
        isinstance(span, list)
        and len(span) == 2
        and all(m in MILESTONES for m in span)
        and MILESTONES.index(span[0]) <= MILESTONES.index(span[1])
    ):
        add("SK015", f"metadata.lifecycle {span!r} must be [start, end] in {MILESTONES} order")
    if md.get("tier") == 1 and not md.get("tools"):
        add("SK014", "Tier 1 skills must declare at least one deterministic tool in metadata.tools")

    heads = [h.lower() for h in doc.headings]
    cursor = 0
    for req in REQUIRED_SECTIONS:
        found = next((i for i in range(cursor, len(heads)) if heads[i].startswith(req)), None)
        if found is None:
            in_order = any(h.startswith(req) for h in heads)
            add(
                "SK007",
                f"required section '{req}' is " + ("out of order" if in_order else "missing"),
            )
        else:
            cursor = found + 1

    if doc.body_lines >= MAX_BODY_LINES:
        add("SK008", f"body is {doc.body_lines} lines; must be under {MAX_BODY_LINES}")
    if "draft banner" not in doc.body.lower():
        add("SK009", "body must instruct the agent to insert the draft banner")

    for ref in sorted(set(_REF_PATH.findall(doc.body))):
        if not (folder / ref).exists():
            add("SK010", f"referenced file {ref} does not exist")

    cases = _eval_cases(folder)
    if len(cases) < MIN_EVAL_CASES:
        add("SK011", f"{len(cases)} eval cases; at least {MIN_EVAL_CASES} required")
    elif not _has_adversarial_or_edge(cases):
        add("SK015", "no adversarial or edge case (tag adversarial or edge, or refusal check)")

    examples = list((repo_root / "examples").glob(f"*/{sid}")) + list(
        (repo_root / "examples").glob(sid)
    )
    if not any(p.is_dir() and any(p.iterdir()) for p in examples):
        add("SK012", f"no committed example under examples/<stage>/{sid}/")

    for path in sorted(folder.rglob("*")):
        if path.is_file() and path.suffix.lower() in _TEXT_SUFFIXES:
            for hit in find_dashes(path):
                add("SK013", f"{path.relative_to(folder)}:{hit.line} contains an em or en dash")
    return issues


def lint_all(repo_root: Path, only: str | None = None) -> list[LintIssue]:
    issues: list[LintIssue] = []
    for folder in list_skill_dirs(repo_root):
        if only and folder.name != only:
            continue
        issues.extend(lint_skill(folder, repo_root))
    return issues
