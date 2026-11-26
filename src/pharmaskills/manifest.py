# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""Run manifest: inputs, hashes, versions, model, outputs, verification (ALCOA+, PRD s13)."""

from __future__ import annotations

import json
import platform
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

from pharmaskills._meta import NAME, VERSION
from pharmaskills.util.hashing import sha256_file

MANIFEST_NAME = "run_manifest.json"


class FileRecord(BaseModel):
    path: str
    sha256: str


class VerificationRecord(BaseModel):
    check: str
    passed: bool
    detail: str = ""


class RunManifest(BaseModel):
    tool: str = NAME
    tool_version: str = VERSION
    python: str = Field(default_factory=platform.python_version)
    command: str = ""
    started_at: str = Field(default_factory=lambda: datetime.now(UTC).isoformat(timespec="seconds"))
    model: str = ""
    versions: dict[str, str] = Field(default_factory=dict)
    inputs: list[FileRecord] = Field(default_factory=list)
    outputs: list[FileRecord] = Field(default_factory=list)
    verification: list[VerificationRecord] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)

    def add_input(self, path: Path | str) -> None:
        self.inputs.append(FileRecord(path=str(path), sha256=sha256_file(path)))

    def add_output(self, path: Path | str) -> None:
        self.outputs.append(FileRecord(path=str(path), sha256=sha256_file(path)))

    def add_check(self, check: str, passed: bool, detail: str = "") -> None:
        self.verification.append(VerificationRecord(check=check, passed=passed, detail=detail))

    @property
    def all_passed(self) -> bool:
        return all(v.passed for v in self.verification)

    def to_dict(self) -> dict[str, Any]:
        return self.model_dump()

    def write(self, directory: Path | str, name: str = MANIFEST_NAME) -> Path:
        out = Path(directory) / name
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(self.to_dict(), indent=2, sort_keys=True) + "\n")
        return out
