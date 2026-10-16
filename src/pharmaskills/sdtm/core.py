# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""CDISC CORE integration.

CORE (the CDISC Open Rules Engine) is used unmodified. The PyPI library ``cdisc-rules-engine``
does not ship the rules or the metadata cache, so conformance runs through a configured CORE
executable (``PHARMASKILLS_CORE_PATH``). When none is configured, the PharmaSkills native checks
run instead and the report states plainly that CORE did not run (docs/DECISIONS.md D18).
"""

from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
from importlib import metadata
from pathlib import Path
from typing import Any

from pharmaskills.config import CoreSettings
from pharmaskills.validators import ValidationIssue, ValidationReport

ENGINE = "cdisc-core"


class CoreUnavailable(RuntimeError):
    pass


def core_library_version() -> str | None:
    try:
        return metadata.version("cdisc-rules-engine")
    except metadata.PackageNotFoundError:
        return None


def find_executable(cfg: CoreSettings) -> str | None:
    if cfg.executable:
        path = shutil.which(cfg.executable) or (
            cfg.executable if Path(cfg.executable).is_file() else None
        )
        return path
    return None


def parse_core_report(path: Path | str) -> ValidationReport:
    """Parse a CORE JSON report (``Conformance_Details``, ``Issue_Summary``, ``Rules_Report``)."""
    data: dict[str, Any] = json.loads(Path(path).read_text(encoding="utf-8"))
    details = data.get("Conformance_Details", {}) or {}
    version = str(details.get("CORE_Engine_Version") or details.get("Version") or "")
    report = ValidationReport(engine=ENGINE, engine_version=version, target=str(path))
    severity_by_rule: dict[str, str] = {}
    skipped = 0
    errored = 0
    for rule in data.get("Rules_Report", []) or []:
        rid = str(rule.get("core_id") or rule.get("id") or "")
        status = str(rule.get("status", "")).upper()
        if "SKIPPED" in status:
            skipped += 1
        if "ERROR" in status and "ISSUE" not in status:
            errored += 1
        sev = rule.get("severity") or rule.get("Severity")
        if rid and sev:
            severity_by_rule[rid] = str(sev).lower()
    for item in data.get("Issue_Summary", []) or []:
        rid = str(item.get("core_id") or item.get("rule") or "")
        dataset = str(item.get("dataset", "")).replace(".xpt", "").replace(".json", "").upper()
        sev = str(item.get("severity") or severity_by_rule.get(rid) or "error").lower()
        sev = (
            "warning" if sev.startswith("warn") else ("info" if sev.startswith("info") else "error")
        )
        report.issues.append(
            ValidationIssue(
                rule=rid,
                severity=sev,
                message=str(item.get("message", "")),
                domain=dataset,
                variable=str(item.get("variables", "") or ""),
                count=int(item.get("issues", 1) or 1),
            )
        )
    for key in ("CT_Version", "Standard", "Version"):
        if details.get(key):
            report.notes.append(f"{key}: {details[key]}")
    if skipped:
        report.notes.append(f"{skipped} rules were skipped by CORE (not executable on this data)")
    if errored:
        report.notes.append(f"{errored} rules had execution errors in CORE")
    return report


def run_core(
    cfg: CoreSettings, datasets_dir: Path, ct_package: str = "", work_dir: Path | None = None
) -> ValidationReport:
    """Run the configured CORE executable over a folder of XPT or Dataset-JSON files."""
    exe = find_executable(cfg)
    if exe is None:
        raise CoreUnavailable(
            "no CDISC CORE executable configured; set PHARMASKILLS_CORE_PATH "
            "(the cdisc-rules-engine PyPI package does not include rules or cache)"
        )
    base = work_dir or Path(tempfile.mkdtemp(prefix="psk-core-"))
    base.mkdir(parents=True, exist_ok=True)
    out = base / "core_report"
    cmd = [
        exe,
        "validate",
        "-s",
        cfg.standard,
        "-v",
        cfg.version,
        "-d",
        str(datasets_dir),
        "-of",
        "JSON",
        "-o",
        str(out),
    ]
    if ct_package:
        cmd += ["-ct", ct_package]
    try:
        done = subprocess.run(  # noqa: S603
            cmd, capture_output=True, text=True, timeout=cfg.timeout_s, check=False
        )
    except subprocess.TimeoutExpired as exc:
        raise CoreUnavailable(f"CORE timed out after {cfg.timeout_s}s") from exc
    report_path = out.with_suffix(".json") if out.with_suffix(".json").exists() else out
    if not report_path.exists():
        tail = (done.stderr or done.stdout).strip()[-400:]
        raise CoreUnavailable(f"CORE produced no report (exit {done.returncode}): {tail}")
    return parse_core_report(report_path)
