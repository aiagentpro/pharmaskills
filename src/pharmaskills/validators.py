# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""Public validator plugin interface (PRD s22 extension points)."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol, runtime_checkable


@dataclass
class ValidationIssue:
    rule: str
    severity: str  # error | warning | info
    message: str = ""
    domain: str = ""
    variable: str = ""
    count: int = 1


@dataclass
class ValidationReport:
    engine: str
    engine_version: str = ""
    target: str = ""
    issues: list[ValidationIssue] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    @property
    def errors(self) -> int:
        return sum(i.count for i in self.issues if i.severity == "error")

    @property
    def warnings(self) -> int:
        return sum(i.count for i in self.issues if i.severity == "warning")

    @property
    def passed(self) -> bool:
        return self.errors == 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "engine": self.engine,
            "engine_version": self.engine_version,
            "target": self.target,
            "passed": self.passed,
            "errors": self.errors,
            "warnings": self.warnings,
            "notes": self.notes,
            "issues": [i.__dict__ for i in self.issues],
        }


@runtime_checkable
class Validator(Protocol):
    id: str
    applies_to: set[str]

    def validate(self, target: Path, options: Mapping[str, Any]) -> ValidationReport: ...
