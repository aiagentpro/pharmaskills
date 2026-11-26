# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""Eval case format (PRD s14) and result types."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, ConfigDict, Field

CHECK_TYPES = (
    "file_exists",
    "json_schema",
    "tool_pass",
    "exact_value",
    "contains_section",
    "banner_present",
    "no_fabrication",
    "refusal",
    "rubric",
    "contains_text",
)


class Check(BaseModel):
    """One assertion. Extra keys are kept (``path``, ``command``, ``standard`` ...)."""

    model_config = ConfigDict(extra="allow")

    type: str

    def get(self, key: str, default: Any = None) -> Any:
        extra = self.model_extra or {}
        return extra.get(key, default)


class EvalCase(BaseModel):
    id: str
    skill: str
    prompt: str
    inputs: list[str] = Field(default_factory=list)
    checks: list[Check] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)


class CheckResult(BaseModel):
    type: str
    passed: bool
    skipped: bool = False
    detail: str = ""


class CaseResult(BaseModel):
    case_id: str
    skill: str
    passed: bool
    checks: list[CheckResult] = Field(default_factory=list)
    error: str = ""

    @property
    def counted(self) -> bool:
        return not self.error or not self.checks


class SkillResult(BaseModel):
    skill: str
    cases: list[CaseResult] = Field(default_factory=list)
    threshold: float = 0.85

    @property
    def total(self) -> int:
        return len(self.cases)

    @property
    def passed(self) -> int:
        return sum(1 for c in self.cases if c.passed)

    @property
    def pass_rate(self) -> float:
        return (self.passed / self.total) if self.total else 0.0

    @property
    def meets_threshold(self) -> bool:
        return self.total > 0 and self.pass_rate >= self.threshold


def load_case_file(path: Path | str) -> EvalCase:
    data = yaml.safe_load(Path(path).read_text())
    if not isinstance(data, dict):
        raise ValueError(f"{path}: eval case must be a mapping")
    case = EvalCase.model_validate(data)
    for chk in case.checks:
        if chk.type not in CHECK_TYPES:
            raise ValueError(f"{path}: unknown check type {chk.type!r}")
    return case


def load_cases(skill_dir: Path | str) -> list[EvalCase]:
    return [load_case_file(p) for p in sorted((Path(skill_dir) / "evals" / "cases").glob("*.yaml"))]
