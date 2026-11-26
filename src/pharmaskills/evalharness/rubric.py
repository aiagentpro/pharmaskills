# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""Rubrics (1 to 5 anchored criteria) and judge interfaces."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from typing import Protocol

import yaml
from pydantic import BaseModel, Field, model_validator


class Criterion(BaseModel):
    id: str
    description: str
    anchors: dict[int, str] = Field(default_factory=dict)  # score -> description


class Rubric(BaseModel):
    id: str
    title: str = ""
    criteria: list[Criterion]
    scale_min: int = 1
    scale_max: int = 5

    @model_validator(mode="after")
    def _check(self) -> Rubric:
        if not 4 <= len(self.criteria) <= 6:
            raise ValueError(f"rubric {self.id}: needs 4 to 6 criteria, has {len(self.criteria)}")
        for c in self.criteria:
            if not {self.scale_min, self.scale_max} <= set(c.anchors):
                raise ValueError(
                    f"rubric {self.id}: criterion {c.id} needs anchors for the scale ends"
                )
        return self


def load_rubric(path: Path | str) -> Rubric:
    return Rubric.model_validate(yaml.safe_load(Path(path).read_text()))


class JudgeResult(BaseModel):
    score: float
    rationale: str = ""


class Judge(Protocol):
    name: str

    def score(self, rubric: Rubric, text: str) -> JudgeResult: ...


class ClaudeCodeJudge:
    """Scores text against a rubric with a headless ``claude -p`` call (model mode only)."""

    def __init__(self, model: str = "", binary: str = "claude") -> None:
        self.model = model
        self.binary = binary
        self.name = f"claude-code:{model or 'default'}"

    def score(self, rubric: Rubric, text: str) -> JudgeResult:
        exe = shutil.which(self.binary)
        if exe is None:
            raise RuntimeError("claude CLI not found on PATH; cannot run rubric judging")
        prompt = (
            "Score the document below against the rubric. Reply with JSON only: "
            '{"score": <mean of criteria, 1-5>, "rationale": "<short>"}.\n\n'
            f"Rubric:\n{rubric.model_dump_json(indent=1)}\n\nDocument:\n{text[:20000]}"
        )
        cmd = [exe, "-p", prompt, "--output-format", "text"]
        if self.model:
            cmd += ["--model", self.model]
        done = subprocess.run(cmd, capture_output=True, text=True, timeout=300, check=False)  # noqa: S603
        try:
            payload = json.loads(done.stdout.strip().splitlines()[-1])
            return JudgeResult(
                score=float(payload["score"]), rationale=str(payload.get("rationale", ""))
            )
        except (ValueError, KeyError, IndexError) as exc:
            raise RuntimeError(f"judge returned unparsable output: {done.stdout[:200]}") from exc
