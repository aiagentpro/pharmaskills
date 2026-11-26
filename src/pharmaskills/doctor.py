# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""Environment check: Python, CORE, CT cache, network, installed agents."""

from __future__ import annotations

import shutil
import sys
from dataclasses import asdict, dataclass
from importlib import metadata
from pathlib import Path

import httpx

from pharmaskills._meta import NAME, USER_AGENT, VERSION
from pharmaskills.config import Settings, load_settings

SUPPORTED_PYTHON = ((3, 11), (3, 14))
NETWORK_PROBE_URL = "https://clinicaltrials.gov/api/v2/version"

AGENTS: dict[str, tuple[str, ...]] = {
    "claude-code": ("claude",),
    "codex": ("codex",),
    "cursor": ("cursor", "cursor-agent"),
    "gemini-cli": ("gemini",),
    "opencode": ("opencode",),
}
AGENT_DIRS: dict[str, str] = {
    "claude-code": ".claude",
    "codex": ".codex",
    "cursor": ".cursor",
    "gemini-cli": ".gemini",
    "opencode": ".config/opencode",
}


@dataclass
class DoctorCheck:
    name: str
    status: str  # ok | warn | fail
    detail: str = ""


def check_python() -> DoctorCheck:
    v = sys.version_info[:2]
    low, high = SUPPORTED_PYTHON
    if low <= v <= high:
        return DoctorCheck("python", "ok", f"{v[0]}.{v[1]}")
    return DoctorCheck("python", "fail", f"{v[0]}.{v[1]} is outside supported 3.11 to 3.14")


def check_core() -> DoctorCheck:
    try:
        ver = metadata.version("cdisc-rules-engine")
    except metadata.PackageNotFoundError:
        if sys.version_info[:2] != (3, 12):
            return DoctorCheck(
                "cdisc-core",
                "warn",
                "cdisc-rules-engine supports Python 3.12 only; the native conformance engine "
                "or an external CORE executable (config) will be used",
            )
        return DoctorCheck("cdisc-core", "fail", "cdisc-rules-engine is not installed")
    return DoctorCheck("cdisc-core", "ok", f"cdisc-rules-engine {ver}")


def check_ct_cache(settings: Settings) -> DoctorCheck:
    ct_dir = settings.resolved_cache_dir() / "ct"
    if ct_dir.is_dir() and any(ct_dir.iterdir()):
        versions = sorted(p.name for p in ct_dir.iterdir())
        return DoctorCheck("ct-cache", "ok", f"cached: {', '.join(versions)}")
    return DoctorCheck("ct-cache", "warn", "no CDISC CT cached; run `pharmaskills ct sync`")


def check_network(timeout_s: float = 3.0) -> DoctorCheck:
    try:
        resp = httpx.get(NETWORK_PROBE_URL, timeout=timeout_s, headers={"User-Agent": USER_AGENT})
        return DoctorCheck("network", "ok", f"HTTP {resp.status_code} from ClinicalTrials.gov")
    except httpx.HTTPError as exc:
        return DoctorCheck("network", "warn", f"offline or blocked ({type(exc).__name__})")


def find_agents(home: Path | None = None) -> dict[str, bool]:
    base = home or Path.home()
    found: dict[str, bool] = {}
    for agent, binaries in AGENTS.items():
        has_bin = any(shutil.which(b) for b in binaries)
        has_dir = (base / AGENT_DIRS[agent]).is_dir()
        found[agent] = has_bin or has_dir
    return found


def check_agents(home: Path | None = None) -> DoctorCheck:
    found = find_agents(home)
    names = [a for a, ok in found.items() if ok]
    if names:
        return DoctorCheck("agents", "ok", ", ".join(names))
    return DoctorCheck(
        "agents", "warn", "no supported agent found (Claude Code, Codex, Cursor, ...)"
    )


def check_skill_folders(cwd: Path | None = None, home: Path | None = None) -> DoctorCheck:
    """Report installed skills folders per agent (project and user scope)."""
    from pharmaskills.skilltools.installer import installed_summary, load_agents, resolve_dest

    found: list[str] = []
    for agent in load_agents():
        for scope in ("project", "user"):
            dest = resolve_dest(agent, scope, cwd=cwd, home=home)
            info = installed_summary(dest)
            if info:
                found.append(f"{agent}[{scope}] {dest} ({info[0]} skills, v{info[1]})")
    if found:
        return DoctorCheck("skills-installed", "ok", "; ".join(found))
    return DoctorCheck(
        "skills-installed",
        "warn",
        f"no installed skills folder found; run `{NAME} skills install --agent <name>`",
    )


def run_doctor(settings: Settings | None = None, network: bool = True) -> list[DoctorCheck]:
    cfg = settings or load_settings()
    checks = [
        DoctorCheck(NAME, "ok", VERSION),
        check_python(),
        check_core(),
        check_ct_cache(cfg),
    ]
    if network:
        checks.append(check_network())
    else:
        checks.append(DoctorCheck("network", "warn", "skipped (--no-network)"))
    checks.append(check_agents())
    checks.append(check_skill_folders())
    return checks


def summarize(checks: list[DoctorCheck]) -> str:
    width = max(len(c.name) for c in checks)
    sym = {"ok": "OK  ", "warn": "WARN", "fail": "FAIL"}
    lines = [f"{sym[c.status]} {c.name.ljust(width)}  {c.detail}" for c in checks]
    verdict = "green" if all(c.status != "fail" for c in checks) else "RED"
    return "\n".join(lines) + f"\n\ndoctor: {verdict}"


def as_dicts(checks: list[DoctorCheck]) -> list[dict[str, str]]:
    return [asdict(c) for c in checks]
