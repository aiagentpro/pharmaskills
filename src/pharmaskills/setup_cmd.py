# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""``pharmaskills setup``: one command that makes a machine ready to use PharmaSkills.

Steps, in order, each reported on its own line and none of them destructive:

1. make the CLI a persistent tool on PATH (skills and the MCP server call the bare command),
2. copy the bundled skills into each agent's skills folder,
3. register the MCP server with each agent,
4. run ``doctor`` without the network probe.

Every step is idempotent, so running ``setup`` again after an upgrade is the update path.
"""

from __future__ import annotations

import re
import shutil
import subprocess
from collections.abc import Callable, Sequence
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from pharmaskills import doctor
from pharmaskills._meta import NAME, VERSION

Runner = Callable[[Sequence[str]], "subprocess.CompletedProcess[str]"]

UV_INSTALL_HINT = "curl -LsSf https://astral.sh/uv/install.sh | sh"
TOOL_TIMEOUT_S = 600


@dataclass
class Step:
    name: str
    status: str  # ok | warn | fail | skipped
    detail: str = ""


def _run(cmd: Sequence[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(  # noqa: S603 - argument list, no shell
        list(cmd), capture_output=True, text=True, timeout=TOOL_TIMEOUT_S, check=False
    )


def detect_agents(home: Path | None = None) -> list[str]:
    """Agents whose binary is on PATH or whose config folder exists, in table order."""
    return [agent for agent, found in doctor.find_agents(home).items() if found]


def tool_version(
    run: Runner | None = None, which: Callable[[str], str | None] | None = None
) -> str | None:
    """Version of ``pharmaskills`` installed as a uv tool, or None."""
    run, which = run or _run, which or shutil.which
    uv = which("uv")
    if not uv:
        return None
    res = run([uv, "tool", "list"])
    if res.returncode != 0:
        return None
    m = re.search(rf"^{re.escape(NAME)} v(\S+)", res.stdout, re.MULTILINE)
    return m.group(1) if m else None


def persist_tool(
    dry_run: bool,
    run: Runner | None = None,
    which: Callable[[str], str | None] | None = None,
) -> Step:
    """Install the pinned version as a persistent tool so the bare command is on PATH."""
    run, which = run or _run, which or shutil.which
    spec = f"{NAME}=={VERSION}"
    if tool_version(run, which) == VERSION:
        return Step("tool", "ok", f"{spec} already installed as a tool")
    uv, pipx = which("uv"), which("pipx")
    if uv:
        cmd = [uv, "tool", "install", "--force", spec]
    elif pipx:
        cmd = [pipx, "install", "--force", spec]
    else:
        return Step(
            "tool",
            "fail",
            f"neither uv nor pipx found. Install uv with `{UV_INSTALL_HINT}` and run setup again",
        )
    if dry_run:
        return Step("tool", "ok", f"would run: {' '.join(cmd)}")
    res = run(cmd)
    if res.returncode != 0:
        tail = (res.stderr or res.stdout).strip().splitlines()[-1:] or ["unknown error"]
        return Step("tool", "fail", f"`{' '.join(cmd)}` failed: {tail[0]}")
    return Step("tool", "ok", f"installed {spec} with {Path(cmd[0]).name}")


def skills_source() -> Path:
    """Skills bundled with this install, never whatever repository the cwd happens to be in."""
    from pharmaskills.skilltools.registry import find_repo_root, packaged_skills_dir

    packaged = packaged_skills_dir()
    if packaged.is_dir():
        return packaged
    return find_repo_root(Path(__file__).resolve().parent) / "skills"


def install_skills_step(agent: str, scope: str, dry_run: bool) -> Step:
    from pharmaskills.skilltools import installer

    try:
        dest = installer.resolve_dest(agent, scope)
        report = installer.install_skills(agent, dest, None, dry_run, source=skills_source())
    except installer.InstallError as exc:
        return Step(f"skills[{agent}]", "fail", str(exc))
    counts: dict[str, int] = {}
    for action in report.actions:
        counts[action.status] = counts.get(action.status, 0) + 1
    summary = ", ".join(f"{n} {s}" for s, n in sorted(counts.items())) or "no skills"
    prefix = "would change: " if dry_run else ""
    return Step(f"skills[{agent}]", "ok", f"{prefix}{summary} in {report.dest}")


def install_mcp_step(agent: str, scope: str, dry_run: bool) -> Step:
    from pharmaskills import cli_mcp

    try:
        info = cli_mcp.install(agent, scope, Path.cwd(), Path.home(), dry_run)
    except (cli_mcp.InstallError, OSError) as exc:
        return Step(f"mcp[{agent}]", "warn", f"not registered: {exc}")
    if dry_run:
        verb = "would write" if info["changed"] else "already up to date"
    else:
        verb = "wrote" if info["written"] else "already up to date"
    return Step(f"mcp[{agent}]", "ok", f"{verb} {info['path']}")


def doctor_step() -> Step:
    checks = doctor.run_doctor(network=False)
    failed = [c for c in checks if c.status == "fail"]
    warned = [c for c in checks if c.status == "warn"]
    if failed:
        return Step("doctor", "fail", "; ".join(f"{c.name}: {c.detail}" for c in failed))
    if warned:
        return Step("doctor", "warn", "; ".join(c.name for c in warned) + " (see `doctor`)")
    return Step("doctor", "ok", "all checks passed")


def run_setup(
    agents: list[str],
    scope: str,
    *,
    dry_run: bool = False,
    with_tool: bool = True,
    with_mcp: bool = True,
) -> list[Step]:
    steps: list[Step] = []
    if with_tool:
        steps.append(persist_tool(dry_run))
    else:
        steps.append(Step("tool", "skipped", "--no-tool"))
    for agent in agents:
        steps.append(install_skills_step(agent, scope, dry_run))
    for agent in agents:
        if with_mcp:
            steps.append(install_mcp_step(agent, scope, dry_run))
        else:
            steps.append(Step(f"mcp[{agent}]", "skipped", "--no-mcp"))
    steps.append(doctor_step())
    return steps


def render(steps: list[Step], dry_run: bool) -> str:
    sym = {"ok": "OK  ", "warn": "WARN", "fail": "FAIL", "skipped": "SKIP"}
    width = max(len(s.name) for s in steps)
    lines = [f"{sym[s.status]} {s.name.ljust(width)}  {s.detail}" for s in steps]
    failed = any(s.status == "fail" for s in steps)
    if failed:
        verdict = "setup: incomplete, fix the FAIL lines and run setup again"
    elif dry_run:
        verdict = "setup: dry run, nothing was changed"
    else:
        verdict = "setup: done. Restart your agent so it picks up the skills and the MCP server"
    return "\n".join(lines) + f"\n\n{verdict}"


def as_dicts(steps: list[Step]) -> list[dict[str, Any]]:
    return [asdict(s) for s in steps]
