#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""Pre-publish checks and guarded publishing for PyPI, TestPyPI and npm.

    uv run python scripts/publish.py check                 # read-only checks, no uploads
    uv run python scripts/publish.py check --full          # also lint, evals and the test suite
    uv run python scripts/publish.py testpypi --yes        # upload to TestPyPI, verify install
    uv run python scripts/publish.py pypi --yes            # upload to PyPI (irreversible)
    uv run python scripts/publish.py npm --yes             # publish the launcher to npm

Rules: tokens are read from the environment or a git-ignored ``.env`` and are passed to
subprocesses through their environment only. They are never printed, logged or written. Nothing
is uploaded without ``--yes``; ``pypi`` and ``npm`` re-run every check first and refuse on any
FAIL. PyPI must be published before npm because the launcher pins the exact PyPI version.
Provenance attestations are only produced by the CI release workflow.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"
NPM_DIR = DIST / "npm"
PYPI_TOKEN_NAMES = ("PYPI_API_TOKEN", "PYPI_TOKEN", "UV_PUBLISH_TOKEN")
TESTPYPI_TOKEN_NAMES = ("TEST_PYPI_API_TOKEN", "TESTPYPI_API_TOKEN", "TEST_PYPI_TOKEN")
NPM_TOKEN_NAMES = ("NPM_TOKEN", "NODE_AUTH_TOKEN")
EXPECTED_SKILLS = 36


@dataclass
class Report:
    rows: list[tuple[str, str, str]] = field(default_factory=list)

    def add(self, status: str, name: str, detail: str = "") -> None:
        self.rows.append((status, name, detail))
        print(f"{status:5s} {name}" + (f"  - {detail}" if detail else ""))

    @property
    def failed(self) -> bool:
        return any(s == "FAIL" for s, _, _ in self.rows)


def run(
    cmd: list[str], cwd: Path | None = None, env: dict[str, str] | None = None, timeout: int = 900
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(  # noqa: S603
        cmd, cwd=cwd or ROOT, env=env, capture_output=True, text=True, timeout=timeout, check=False
    )


# ------------------------------------------------------------------ secrets (never printed)
def _dotenv_values() -> dict[str, str]:
    path = ROOT / ".env"
    out: dict[str, str] = {}
    if path.is_file():
        for line in path.read_text(encoding="utf-8").splitlines():
            m = re.match(r"^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*?)\s*$", line)
            if m and not line.lstrip().startswith("#"):
                value = m.group(2).strip().strip('"').strip("'")
                if value:
                    out[m.group(1)] = value
    return out


def secret(names: tuple[str, ...]) -> tuple[str | None, str | None]:
    """Return (variable name, value) of the first non-empty token among ``names``."""
    env = {**_dotenv_values(), **{k: v for k, v in os.environ.items() if v}}
    for n in names:
        if env.get(n):
            return n, env[n]
    return None, None


def check_tokens(rep: Report) -> None:
    ignored = run(["git", "check-ignore", "-q", ".env"]).returncode == 0
    rep.add("PASS" if ignored else "FAIL", ".env is git-ignored")
    name, value = secret(PYPI_TOKEN_NAMES)
    if value is None:
        rep.add("WARN", "PyPI token", f"none of {PYPI_TOKEN_NAMES} set (needed for a local upload)")
    else:
        ok = value.startswith("pypi-")
        rep.add(
            "PASS" if ok else "WARN",
            "PyPI token present",
            f"{name}; prefix " + ("looks right" if ok else "is not pypi-"),
        )
    name, value = secret(TESTPYPI_TOKEN_NAMES)
    rep.add(
        "PASS" if value else "WARN",
        "TestPyPI token",
        f"{name} set" if value else f"none of {TESTPYPI_TOKEN_NAMES} set (needed for testpypi)",
    )
    name, value = secret(NPM_TOKEN_NAMES)
    if value is None:
        rep.add("WARN", "npm token", f"none of {NPM_TOKEN_NAMES} set")
    else:
        rep.add("PASS", "npm token present", name or "")


# ------------------------------------------------------------------ helpers
def meta_version() -> str:
    text = (ROOT / "src" / "pharmaskills" / "_meta.py").read_text(encoding="utf-8")
    m = re.search(r'^VERSION = "([^"]+)"', text, re.MULTILINE)
    if not m:
        raise SystemExit("VERSION not found")
    return m.group(1)


def http_status(url: str) -> int:
    try:
        with urllib.request.urlopen(url, timeout=20) as resp:  # noqa: S310
            return int(resp.status)
    except urllib.error.HTTPError as exc:
        return int(exc.code)
    except (urllib.error.URLError, TimeoutError):
        return -1


# ------------------------------------------------------------------ checks
def check_git(rep: Report, allow_dirty: bool) -> None:
    dirty = run(["git", "status", "--porcelain"]).stdout.strip()
    if dirty and not allow_dirty:
        rep.add("FAIL", "git working tree clean", f"{len(dirty.splitlines())} changed files")
    else:
        rep.add("PASS", "git working tree clean" if not dirty else "git tree dirty (allowed)")
    branch = run(["git", "rev-parse", "--abbrev-ref", "HEAD"]).stdout.strip()
    rep.add("INFO", "git branch", branch)


def check_versions(rep: Report, version: str) -> None:
    plugin = json.loads((ROOT / ".claude-plugin" / "plugin.json").read_text())["version"]
    rep.add("PASS" if plugin == version else "FAIL", "plugin.json version matches", plugin)
    code = run([sys.executable, "scripts/build_npm_package.py", "--out", str(NPM_DIR)]).returncode
    if code != 0:
        rep.add("FAIL", "npm package staged")
        return
    pkg = json.loads((NPM_DIR / "package.json").read_text())
    rep.add(
        "PASS" if pkg["version"] == version else "FAIL", "npm package.json version", pkg["version"]
    )
    rep.add("PASS" if pkg["name"] == "pharmaskills" else "FAIL", "npm package name", pkg["name"])
    clean = not pkg.get("dependencies") and not pkg.get("scripts")
    rep.add("PASS" if clean else "FAIL", "npm package has no dependencies or lifecycle scripts")
    launcher = (NPM_DIR / "bin" / "pharmaskills.js").read_text(encoding="utf-8")
    rep.add(
        "PASS" if f"pharmaskills=={version}" in launcher or version in launcher else "FAIL",
        "launcher pins the same version",
    )


def check_registries(rep: Report, version: str, target: str) -> None:
    for label, url in (
        ("PyPI", f"https://pypi.org/pypi/pharmaskills/{version}/json"),
        ("TestPyPI", f"https://test.pypi.org/pypi/pharmaskills/{version}/json"),
    ):
        code = http_status(url)
        if code == 404:
            rep.add("PASS", f"{label}: version {version} is not published yet")
        elif code == 200:
            level = "FAIL" if (label == "PyPI" and target in ("pypi", "all")) else "WARN"
            rep.add(level, f"{label}: version {version} already exists (uploads cannot overwrite)")
        else:
            rep.add("WARN", f"{label}: registry unreachable", f"HTTP {code}")
    if shutil.which("npm"):
        r = run(["npm", "view", f"pharmaskills@{version}", "version"])
        if r.returncode != 0 and "E404" in (r.stderr + r.stdout):
            rep.add("PASS", f"npm: version {version} is not published yet")
        elif r.returncode == 0:
            rep.add("WARN", f"npm: version {version} already exists")
        else:
            rep.add("WARN", "npm: registry unreachable or view failed")
    else:
        rep.add("WARN", "npm not installed; skipped registry check")


def check_prerelease_text(rep: Report, version: str) -> None:
    if version.startswith(("0.", "1.0.0rc", "1.0.0a", "1.0.0b")):
        rep.add("INFO", "pre-release version", "pre-release notes may stay in the README")
        return
    pages = [ROOT / "README.md", *sorted((ROOT / "docs").rglob("*.md"))]
    hits = [
        p.relative_to(ROOT).as_posix()
        for p in pages
        if p.name not in {"DECISIONS.md", "PROGRESS.md"}
        and re.search(r"not yet published|pre-release", p.read_text(encoding="utf-8"), re.I)
    ]
    rep.add(
        "WARN" if hits else "PASS", "pre-release notes removed for a final release", ", ".join(hits)
    )


def pypi_description_status(metadata: str) -> tuple[str, str, str]:
    """PyPI renders the README away from the repository: every image and link must be absolute."""
    body = re.sub(r"```.*?```", "", metadata.split("\n\n", 1)[-1], flags=re.S)
    rel = re.findall(r'(?:src|srcset|href)="(?![a-z][a-z0-9+.-]*:|#)([^"]+)"', body)
    rel += re.findall(r"\]\((?![a-z][a-z0-9+.-]*:|#)([^)\s]+)\)", body)
    name = "PyPI description has absolute images and links (D59)"
    return ("FAIL", name, ", ".join(sorted(set(rel))[:5])) if rel else ("PASS", name, "")


def check_build(rep: Report) -> list[Path]:
    if DIST.exists():
        for p in DIST.glob("pharmaskills-*"):
            p.unlink()
    r = run(["uv", "build", "--out-dir", str(DIST)])
    if r.returncode != 0:
        rep.add("FAIL", "wheel and sdist build", r.stderr.strip()[-200:])
        return []
    wheels = sorted(DIST.glob("pharmaskills-*.whl"))
    sdists = sorted(DIST.glob("pharmaskills-*.tar.gz"))
    rep.add("PASS" if wheels and sdists else "FAIL", "wheel and sdist build")
    if wheels:
        with zipfile.ZipFile(wheels[0]) as z:
            names = z.namelist()
        skills = [n for n in names if re.search(r"pharmaskills/_skills/[^/]+/SKILL\.md$", n)]
        rep.add(
            "PASS" if len(skills) == EXPECTED_SKILLS else "FAIL",
            "wheel bundles the skills",
            f"{len(skills)} SKILL.md",
        )
        bad = [n for n in names if "/evals/" in n or "/examples/" in n or n.endswith(".env")]
        rep.add("PASS" if not bad else "FAIL", "wheel has no evals, examples or .env")
        meta_name = next(n for n in names if n.endswith(".dist-info/METADATA"))
        with zipfile.ZipFile(wheels[0]) as z:
            meta = z.read(meta_name).decode("utf-8")
        rep.add(*pypi_description_status(meta))
    dist_files = [str(p) for p in (*wheels, *sdists)]
    tw = run(["uvx", "twine", "check", *dist_files])
    rep.add(
        "PASS" if tw.returncode == 0 else "FAIL",
        "twine check (metadata renders)",
        "" if tw.returncode == 0 else (tw.stdout + tw.stderr).strip()[-200:],
    )
    return wheels


def check_clean_install(rep: Report, wheels: list[Path], version: str) -> None:
    if not wheels:
        return
    with tempfile.TemporaryDirectory() as tmp:
        venv = Path(tmp) / "v"
        run(["uv", "venv", "--python", "3.12", str(venv)])
        py = venv / "bin" / "python"
        inst = run(["uv", "pip", "install", "--python", str(py), str(wheels[0])])
        if inst.returncode != 0:
            rep.add("FAIL", "clean-venv install", inst.stderr.strip()[-200:])
            return
        cli = str(venv / "bin" / "pharmaskills")
        ver = run([cli, "--version"], cwd=Path(tmp)).stdout.strip()
        rep.add("PASS" if ver.endswith(version) else "FAIL", "installed CLI version", ver)
        doc = run([cli, "doctor", "--no-network", "--json"], cwd=Path(tmp))
        rep.add("PASS" if doc.returncode == 0 else "FAIL", "doctor is not red in a clean venv")
        sl = run([cli, "skills", "list", "--json"], cwd=Path(tmp))
        n = len(re.findall(r'"id"', sl.stdout))
        rep.add("PASS" if n == EXPECTED_SKILLS else "FAIL", "skills listed from the wheel", str(n))
        # The MCP server builds its tool schemas from the CLI; a new Typer release broke this once
        # (D57) while every other check passed, so the installed server is exercised directly.
        mt = run([cli, "mcp", "tools", "--json"], cwd=Path(tmp))
        tools = len(re.findall(r'"name"', mt.stdout)) if mt.returncode == 0 else 0
        rep.add(
            "PASS" if tools else "FAIL",
            "MCP server lists its tools from the wheel",
            str(tools) if tools else (mt.stderr.strip().splitlines() or ["no output"])[-1][-200:],
        )
        for cmd in (
            [
                "stats",
                "sample-size",
                "--design",
                "two-means",
                "--delta",
                "0.5",
                "--sd",
                "1",
                "--power",
                "0.9",
                "--out",
                str(Path(tmp) / "ss.json"),
                "--json",
            ],
        ):
            r = run([cli, *cmd], cwd=Path(tmp))
            ok = r.returncode == 0 and '"n_group1": 86' in (Path(tmp) / "ss.json").read_text()
            rep.add(
                "PASS" if ok else "FAIL", "installed tool gives the reference value (86 per arm)"
            )


def check_npm_pack(rep: Report) -> None:
    if not (NPM_DIR / "package.json").is_file():
        return
    if not shutil.which("npm"):
        rep.add("WARN", "npm pack --dry-run skipped (npm not installed)")
        return
    r = run(["npm", "pack", "--dry-run", "--json"], cwd=NPM_DIR)
    if r.returncode != 0:
        rep.add("FAIL", "npm pack --dry-run", r.stderr.strip()[-200:])
        return
    info = json.loads(r.stdout)[0]
    files = [f["path"] for f in info.get("files", [])]
    leaks = [f for f in files if "/evals/" in f or f.endswith(".env")]
    rep.add("PASS" if not leaks else "FAIL", "npm package packs", f"{len(files)} files")
    node = shutil.which("node")
    if node:
        env = {**os.environ, "PHARMASKILLS_LAUNCHER_DRY_RUN": "1"}
        d = run([node, str(NPM_DIR / "bin" / "pharmaskills.js"), "--version"], env=env)
        ok = d.returncode in (0, 1) and "pharmaskills" in (d.stdout + d.stderr)
        rep.add("PASS" if ok else "FAIL", "npm launcher dry run prints a command")


def check_quality(rep: Report, full: bool) -> None:
    for label, cmd in (
        ("skill lint", ["uv", "run", "pharmaskills", "skills", "lint"]),
        ("dash check", ["uv", "run", "pharmaskills", "qa", "dash-check", "."]),
        ("licence guard", ["uv", "run", "pharmaskills", "qa", "license-guard", ".", "--deps"]),
    ):
        r = run(cmd)
        rep.add("PASS" if r.returncode == 0 else "FAIL", label)
    if full:
        for label, cmd in (
            ("ruff", ["uv", "run", "ruff", "check", "src", "tests", "scripts"]),
            ("mypy", ["uv", "run", "mypy"]),
            (
                "skill evals (replay)",
                [
                    "uv",
                    "run",
                    "pharmaskills",
                    "eval",
                    "run",
                    "--results-dir",
                    str(Path(tempfile.gettempdir()) / "psk-ev"),
                ],
            ),
            ("test suite", ["uv", "run", "pytest", "-q", "-x"]),
        ):
            r = run(cmd, timeout=3000)
            rep.add("PASS" if r.returncode == 0 else "FAIL", label)


def checks(target: str, full: bool, allow_dirty: bool) -> Report:
    rep = Report()
    version = meta_version()
    rep.add("INFO", "version under test", version)
    check_git(rep, allow_dirty)
    check_tokens(rep)
    check_versions(rep, version)
    check_registries(rep, version, target)
    check_prerelease_text(rep, version)
    check_quality(rep, full)
    wheels = check_build(rep)
    check_clean_install(rep, wheels, version)
    check_npm_pack(rep)
    verdict = "READY" if not rep.failed else "NOT READY"
    warns = sum(1 for s, _, _ in rep.rows if s == "WARN")
    print(f"\nverdict: {verdict} ({warns} warning(s))")
    return rep


# ------------------------------------------------------------------ publishing
def _need(names: tuple[str, ...], what: str) -> str:
    _, value = secret(names)
    if not value:
        raise SystemExit(f"no {what} token found in the environment or .env ({', '.join(names)})")
    return value


def publish_pypi(testpypi: bool) -> int:
    token = _need(
        TESTPYPI_TOKEN_NAMES if testpypi else PYPI_TOKEN_NAMES, "TestPyPI" if testpypi else "PyPI"
    )
    files = [
        str(p)
        for p in sorted(DIST.glob("pharmaskills-*.whl"))
        + sorted(DIST.glob("pharmaskills-*.tar.gz"))
    ]
    if not files:
        raise SystemExit("nothing built; run `check` first")
    cmd = ["uv", "publish", "--token", token]
    if testpypi:
        cmd += ["--publish-url", "https://test.pypi.org/legacy/"]
    r = run([*cmd, *files])
    out = (r.stdout + r.stderr).replace(token, "***")
    print(out.strip()[-1500:])
    return r.returncode


def publish_npm() -> int:
    token = _need(NPM_TOKEN_NAMES, "npm")
    rc = Path(tempfile.mkdtemp()) / ".npmrc"
    rc.write_text("//registry.npmjs.org/:_authToken=${NODE_AUTH_TOKEN}\n", encoding="utf-8")
    rc.chmod(0o600)
    env = {**os.environ, "NODE_AUTH_TOKEN": token, "NPM_CONFIG_USERCONFIG": str(rc)}
    # provenance needs a supported CI provider; the package.json default asks for it, so a local
    # publish must switch it off explicitly (the CI release workflow keeps it on)
    r = run(["npm", "publish", "--access", "public", "--provenance=false"], cwd=NPM_DIR, env=env)
    shutil.rmtree(rc.parent, ignore_errors=True)
    print((r.stdout + r.stderr).replace(token, "***").strip()[-1500:])
    return r.returncode


def verify_testpypi(version: str) -> int:
    with tempfile.TemporaryDirectory() as tmp:
        venv = Path(tmp) / "v"
        run(["uv", "venv", "--python", "3.12", str(venv)])
        r = run(
            [
                "uv",
                "pip",
                "install",
                "--python",
                str(venv / "bin" / "python"),
                "--index-url",
                "https://test.pypi.org/simple/",
                "--extra-index-url",
                "https://pypi.org/simple/",
                "--index-strategy",
                "unsafe-best-match",
                f"pharmaskills=={version}",
            ]
        )
        if r.returncode != 0:
            print("FAIL  install from TestPyPI:", r.stderr.strip()[-300:])
            return 1
        v = run([str(venv / "bin" / "pharmaskills"), "--version"]).stdout.strip()
        print("PASS  installed from TestPyPI:", v)
        return 0 if v.endswith(version) else 1


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("command", choices=["check", "testpypi", "pypi", "npm"])
    ap.add_argument("--full", action="store_true", help="also run lint, mypy, evals and tests")
    ap.add_argument("--allow-dirty", action="store_true", help="permit uncommitted changes")
    ap.add_argument("--yes", action="store_true", help="really upload (otherwise dry run)")
    ns = ap.parse_args()
    target = {"check": "check", "testpypi": "testpypi", "pypi": "pypi", "npm": "npm"}[ns.command]
    rep = checks(target, ns.full, ns.allow_dirty)
    if ns.command == "check":
        return 1 if rep.failed else 0
    if rep.failed:
        print("refusing to publish: fix the FAIL items above")
        return 1
    if not ns.yes:
        print(f"dry run only: re-run with --yes to upload to {ns.command}")
        return 0
    version = meta_version()
    if ns.command == "testpypi":
        rc = publish_pypi(testpypi=True)
        return rc or verify_testpypi(version)
    if ns.command == "pypi":
        return publish_pypi(testpypi=False)
    pypi_ok = http_status(f"https://pypi.org/pypi/pharmaskills/{version}/json") == 200
    if not pypi_ok:
        print("refusing to publish npm: the same version is not on PyPI yet (publish pypi first)")
        return 1
    return publish_npm()


if __name__ == "__main__":
    sys.exit(main())
