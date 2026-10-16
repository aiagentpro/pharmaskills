# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""Eval runner: deterministic replay of committed example outputs, or headless agent runs."""

from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Protocol

from pharmaskills.evalharness.checks import EvalContext, run_check
from pharmaskills.evalharness.models import (
    CaseResult,
    CheckResult,
    EvalCase,
    SkillResult,
    load_cases,
)
from pharmaskills.evalharness.rubric import Judge
from pharmaskills.skilltools.registry import list_skill_dirs

PASS_THRESHOLD = 0.85


@dataclass
class AgentRun:
    text: str
    cost_usd: float = 0.0


class AgentRunner(Protocol):
    name: str

    def run(self, prompt: str, workspace: Path, skill_dir: Path) -> AgentRun: ...


class ClaudeCodeRunner:
    """Reference runner: Claude Code non-interactive mode inside a temp workspace."""

    def __init__(self, model: str = "", binary: str = "claude", timeout_s: int = 1800) -> None:
        self.model = model
        self.binary = binary
        self.timeout_s = timeout_s
        self.name = f"claude-code:{model or 'default'}"

    def run(self, prompt: str, workspace: Path, skill_dir: Path) -> AgentRun:
        exe = shutil.which(self.binary)
        if exe is None:
            raise RuntimeError("claude CLI not found on PATH; model mode needs Claude Code")
        dest = workspace / ".claude" / "skills" / skill_dir.name
        shutil.copytree(skill_dir, dest, ignore=shutil.ignore_patterns("evals"), dirs_exist_ok=True)
        cmd = [exe, "-p", prompt, "--output-format", "json", "--permission-mode", "acceptEdits"]
        if self.model:
            cmd += ["--model", self.model]
        done = subprocess.run(  # noqa: S603
            cmd, cwd=workspace, capture_output=True, text=True, timeout=self.timeout_s, check=False
        )
        try:
            payload = json.loads(done.stdout)
            return AgentRun(
                text=str(payload.get("result", "")),
                cost_usd=float(payload.get("total_cost_usd", 0.0) or 0.0),
            )
        except ValueError:
            return AgentRun(text=done.stdout)


def _example_dir(repo_root: Path, skill_id: str) -> Path | None:
    for cand in sorted((repo_root / "examples").glob(f"*/{skill_id}")):
        if cand.is_dir():
            return cand
    direct = repo_root / "examples" / skill_id
    return direct if direct.is_dir() else None


def prepare_workspace(skill_dir: Path, repo_root: Path, replay: bool) -> Path:
    ws = Path(tempfile.mkdtemp(prefix=f"psk-eval-{skill_dir.name}-"))
    fixtures = skill_dir / "evals" / "fixtures"
    if fixtures.is_dir():
        shutil.copytree(fixtures, ws / "fixtures")
    (ws / "out").mkdir()
    if replay:
        example = _example_dir(repo_root, skill_dir.name)
        if example is not None:
            if (example / "out").is_dir():
                shutil.copytree(example / "out", ws / "out", dirs_exist_ok=True)
            if (example / "tool_outputs").is_dir():
                shutil.copytree(example / "tool_outputs", ws / "tool_outputs")
    return ws


def run_case(
    case: EvalCase,
    skill_dir: Path,
    repo_root: Path,
    mode: str = "deterministic",
    agent: AgentRunner | None = None,
    judge: Judge | None = None,
) -> tuple[CaseResult, float]:
    ws = prepare_workspace(skill_dir, repo_root, replay=(mode == "deterministic"))
    cost = 0.0
    text = ""
    try:
        if mode == "model":
            if agent is None:
                raise RuntimeError("model mode needs an AgentRunner")
            run = agent.run(case.prompt, ws, skill_dir)
            text, cost = run.text, run.cost_usd
        ctx = EvalContext(
            workspace=ws, skill_dir=skill_dir, mode=mode, judge=judge, agent_text=text
        )
        results: list[CheckResult] = [run_check(chk, ctx) for chk in case.checks]
        evaluated = [r for r in results if not r.skipped]
        passed = bool(evaluated) and all(r.passed for r in evaluated)
        if not evaluated and results:  # every check skipped: nothing was verified
            passed = False
        return CaseResult(case_id=case.id, skill=case.skill, passed=passed, checks=results), cost
    except Exception as exc:
        return (
            CaseResult(
                case_id=case.id,
                skill=case.skill,
                passed=False,
                error=f"{type(exc).__name__}: {exc}",
            ),
            cost,
        )
    finally:
        shutil.rmtree(ws, ignore_errors=True)


def run_skill(
    skill_dir: Path,
    repo_root: Path,
    mode: str = "deterministic",
    agent: AgentRunner | None = None,
    judge: Judge | None = None,
    cost_cap_usd: float | None = None,
    spent_usd: float = 0.0,
) -> tuple[SkillResult, float]:
    result = SkillResult(skill=skill_dir.name, threshold=PASS_THRESHOLD)
    total = spent_usd
    for case in load_cases(skill_dir):
        if cost_cap_usd is not None and total >= cost_cap_usd:
            result.cases.append(
                CaseResult(
                    case_id=case.id, skill=case.skill, passed=False, error="cost cap reached"
                )
            )
            continue
        cr, cost = run_case(case, skill_dir, repo_root, mode, agent, judge)
        total += cost
        result.cases.append(cr)
    return result, total


def run_all(
    repo_root: Path,
    only: str | None = None,
    mode: str = "deterministic",
    agent: AgentRunner | None = None,
    judge: Judge | None = None,
    cost_cap_usd: float | None = None,
) -> tuple[list[SkillResult], float]:
    results: list[SkillResult] = []
    spent = 0.0
    for folder in list_skill_dirs(repo_root):
        if only and folder.name != only:
            continue
        res, spent = run_skill(folder, repo_root, mode, agent, judge, cost_cap_usd, spent)
        results.append(res)
    return results, spent


def to_markdown(results: list[SkillResult], mode: str, model: str, spent: float) -> str:
    lines = [
        f"# Skill eval results ({mode}, {model or 'no model'})",
        "",
        f"Date: {date.today().isoformat()}  Cost: ${spent:.2f}",
        "",
        "| Skill | Cases | Passed | Pass rate | Gate (85%) |",
        "| --- | --- | --- | --- | --- |",
    ]
    for r in results:
        gate = "pass" if r.meets_threshold else "FAIL"
        lines.append(f"| {r.skill} | {r.total} | {r.passed} | {r.pass_rate:.0%} | {gate} |")
    total = sum(r.total for r in results)
    passed = sum(r.passed for r in results)
    overall = passed / total if total else 0.0
    lines += ["", f"Overall: {passed}/{total} ({overall:.0%})"]
    return "\n".join(lines) + "\n"


def write_results(
    results: list[SkillResult], out_root: Path, mode: str, model: str, spent: float
) -> tuple[Path, Path]:
    folder = out_root / date.today().isoformat()
    folder.mkdir(parents=True, exist_ok=True)
    label = (model or mode).replace("/", "_").replace(":", "_")
    json_path = folder / f"{label}.json"
    md_path = folder / f"{label}.md"
    payload = {
        "date": date.today().isoformat(),
        "mode": mode,
        "model": model,
        "cost_usd": spent,
        "skills": [r.model_dump() | {"pass_rate": r.pass_rate} for r in results],
    }
    json_path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")
    md_path.write_text(to_markdown(results, mode, model, spent))
    return json_path, md_path
