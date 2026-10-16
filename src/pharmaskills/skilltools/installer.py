# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""Install skills into an agent's skills folder (copy, idempotent, never deletes others)."""

from __future__ import annotations

import json
import os
import re
import shutil
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import yaml

from pharmaskills._meta import NAME, VERSION
from pharmaskills.skilltools.registry import list_skill_dirs, load_registry

MARKER = ".pharmaskills-install.json"
# What ships to an agent. evals/ and examples/ are never installed.
INSTALL_ENTRIES = ("SKILL.md", "references", "templates", "scripts")
SCOPES = ("project", "user")
_ID = re.compile(r"^[a-z0-9][a-z0-9-]*$")


class InstallError(ValueError):
    """Invalid agent, scope or skill selection."""


@dataclass
class Action:
    skill: str
    status: str  # installed | updated | unchanged | removed | missing
    path: str = ""


@dataclass
class InstallReport:
    agent: str
    dest: str
    dry_run: bool
    actions: list[Action] = field(default_factory=list)
    marker: str = ""

    def as_dict(self) -> dict[str, Any]:
        return {
            "agent": self.agent,
            "dest": self.dest,
            "dry_run": self.dry_run,
            "marker": self.marker,
            "actions": [a.__dict__ for a in self.actions],
        }


def load_agents() -> dict[str, dict[str, str]]:
    path = Path(__file__).resolve().parents[1] / "data" / "agents.yaml"
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    return {str(k): {str(s): str(p) for s, p in v.items()} for k, v in raw["agents"].items()}


def resolve_dest(
    agent: str,
    scope: str = "project",
    dest: Path | None = None,
    cwd: Path | None = None,
    home: Path | None = None,
) -> Path:
    if dest is not None:
        return dest
    agents = load_agents()
    if agent not in agents:
        raise InstallError(f"unknown agent '{agent}'; choose one of: {', '.join(agents)}")
    if scope not in SCOPES:
        raise InstallError(f"unknown scope '{scope}'; choose project or user")
    rel = agents[agent][scope]
    if rel.startswith("~"):
        return (home or Path.home()) / rel[2:]
    return (cwd or Path.cwd()) / rel


def _source_ids(source: Path | None) -> dict[str, Path]:
    if source is not None:
        folders = sorted(p for p in source.iterdir() if p.is_dir() and not p.name.startswith("."))
    else:
        folders = list_skill_dirs()
    return {p.name: p for p in folders if (p / "SKILL.md").is_file()}


def _files(folder: Path) -> dict[str, Path]:
    out: dict[str, Path] = {}
    for entry in INSTALL_ENTRIES:
        item = folder / entry
        if item.is_file():
            out[entry] = item
        elif item.is_dir():
            for p in sorted(item.rglob("*")):
                if p.is_file() and "__pycache__" not in p.parts and not p.name.startswith("."):
                    out[p.relative_to(folder).as_posix()] = p
    return out


def _same(src: dict[str, Path], target: Path) -> bool:
    if not target.is_dir():
        return False
    have = {p.relative_to(target).as_posix(): p for p in target.rglob("*") if p.is_file()}
    if set(have) != set(src):
        return False
    return all(have[k].read_bytes() == src[k].read_bytes() for k in src)


def _date() -> str:
    epoch = os.environ.get("SOURCE_DATE_EPOCH", "").strip()
    if epoch.isdigit():
        return datetime.fromtimestamp(int(epoch), UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def read_marker(dest: Path) -> dict[str, Any] | None:
    path = dest / MARKER
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def _select(ids: list[str] | None, available: dict[str, Path]) -> list[str]:
    if not ids:
        return sorted(available)
    bad = [i for i in ids if not _ID.match(i) or i not in available]
    if bad:
        raise InstallError(f"unknown skill(s): {', '.join(bad)}")
    return sorted(set(ids))


def install_skills(
    agent: str,
    dest: Path,
    skills: list[str] | None = None,
    dry_run: bool = False,
    source: Path | None = None,
) -> InstallReport:
    available = _source_ids(source)
    if not available:
        raise InstallError("no skills found to install (source checkout or wheel _skills)")
    chosen = _select(skills, available)
    report = InstallReport(agent=agent, dest=str(dest), dry_run=dry_run)
    for sid in chosen:
        files = _files(available[sid])
        target = dest / sid
        if _same(files, target):
            report.actions.append(Action(sid, "unchanged", str(target)))
            continue
        status = "updated" if target.exists() else "installed"
        report.actions.append(Action(sid, status, str(target)))
        if dry_run:
            continue
        if target.exists():
            shutil.rmtree(target)
        for rel, src in files.items():
            out = target / rel
            out.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, out)
    if not dry_run:
        previous = read_marker(dest) or {}
        known = {str(s) for s in previous.get("skills", [])}
        marker = {
            NAME: VERSION,
            "skills": sorted(known | set(chosen)),
            "installed_at": _date(),
        }
        dest.mkdir(parents=True, exist_ok=True)
        (dest / MARKER).write_text(json.dumps(marker, indent=2, sort_keys=True) + "\n")
        report.marker = str(dest / MARKER)
    return report


def uninstall_skills(
    agent: str, dest: Path, skills: list[str] | None = None, dry_run: bool = False
) -> InstallReport:
    marker = read_marker(dest) or {}
    owned = [str(s) for s in marker.get("skills", [])]
    if skills:
        bad = [s for s in skills if not _ID.match(s)]
        if bad:
            raise InstallError(f"invalid skill id(s): {', '.join(bad)}")
        chosen = sorted(set(skills))
    else:
        chosen = sorted(owned)
    report = InstallReport(agent=agent, dest=str(dest), dry_run=dry_run)
    for sid in chosen:
        target = dest / sid
        if not (target / "SKILL.md").is_file():
            report.actions.append(Action(sid, "missing", str(target)))
            continue
        report.actions.append(Action(sid, "removed", str(target)))
        if not dry_run:
            shutil.rmtree(target)
    if not dry_run and marker:
        left = sorted(set(owned) - set(chosen))
        if left:
            marker["skills"] = left
            (dest / MARKER).write_text(json.dumps(marker, indent=2, sort_keys=True) + "\n")
        else:
            (dest / MARKER).unlink(missing_ok=True)
    return report


def parse_version(text: str) -> tuple[int, ...]:
    parts: list[int] = []
    for piece in text.strip().lstrip("v").split("."):
        m = re.match(r"\d+", piece)
        if not m:
            break
        parts.append(int(m.group()))
    return tuple(parts)


def check_skill_version(skill_id: str, installed: str = VERSION) -> tuple[bool, str, str]:
    """Return (ok, required, installed). Raises InstallError for an unknown skill."""
    reg = {s.id: s for s in load_registry()}
    if skill_id not in reg:
        raise InstallError(f"unknown skill: {skill_id}")
    required = reg[skill_id].min_version
    if not required:
        return True, "", installed
    have = parse_version(installed)
    need = parse_version(required)
    width = max(len(have), len(need))
    pad = (0,) * width
    return (have + pad)[:width] >= (need + pad)[:width], required, installed


def installed_summary(dest: Path) -> tuple[int, str] | None:
    """Number of installed skills and the marker version when ``dest`` holds skills."""
    if not dest.is_dir():
        return None
    count = sum(1 for p in dest.iterdir() if (p / "SKILL.md").is_file())
    if count == 0:
        return None
    marker = read_marker(dest) or {}
    return count, str(marker.get(NAME, "unknown"))
