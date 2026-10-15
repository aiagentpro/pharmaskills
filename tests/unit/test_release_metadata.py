"""Version sync and packaging guards for the PyPI wheel and the npm launcher (E6.S1)."""

from __future__ import annotations

import importlib.util
import json
import os
import re
import shutil
import stat
import subprocess
import sys
from pathlib import Path
from types import ModuleType

import pytest

from pharmaskills import _meta

ROOT = Path(__file__).resolve().parents[2]
POSIX = sys.platform != "win32"


def _load_builder() -> ModuleType:
    spec = importlib.util.spec_from_file_location(
        "build_npm_package", ROOT / "scripts" / "build_npm_package.py"
    )
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def staged(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return Path(_load_builder().build(tmp_path_factory.mktemp("npm") / "pkg"))


def test_versions_agree(staged: Path) -> None:
    plugin = json.loads((ROOT / ".claude-plugin" / "plugin.json").read_text())
    pkg = json.loads((staged / "package.json").read_text())
    launcher = (staged / "bin" / "pharmaskills.js").read_text()
    pin = re.search(r'const PINNED_VERSION = "([^"]+)";', launcher)
    assert pin is not None
    assert _meta.VERSION == plugin["version"] == pkg["version"] == pin.group(1), (
        "version drift between _meta.py, plugin.json, package.json and the launcher pin"
    )


def test_marketplace_version_if_present() -> None:
    market = json.loads((ROOT / ".claude-plugin" / "marketplace.json").read_text())
    versions = {p["version"] for p in market.get("plugins", []) if "version" in p}
    assert versions <= {_meta.VERSION}


def test_name_is_identical_everywhere(staged: Path) -> None:
    pkg = json.loads((staged / "package.json").read_text())
    plugin = json.loads((ROOT / ".claude-plugin" / "plugin.json").read_text())
    pyproject = (ROOT / "pyproject.toml").read_text()
    m = re.search(r'^name = "([^"]+)"', pyproject, re.MULTILINE)
    assert m is not None
    assert {_meta.NAME, pkg["name"], plugin["name"], m.group(1), *pkg["bin"]} == {"pharmaskills"}


def test_launcher_has_no_placeholders_and_agents_match_table(staged: Path) -> None:
    launcher = (staged / "bin" / "pharmaskills.js").read_text()
    assert "__PHARMASKILLS_" not in launcher.split("*/", 1)[1]
    from pharmaskills.skilltools.installer import load_agents

    for agent, scopes in load_agents().items():
        assert f'"{agent}"' in launcher
        for path in scopes.values():
            assert f'"{path}"' in launcher


def test_npm_package_is_a_pure_launcher(staged: Path) -> None:
    pkg = json.loads((staged / "package.json").read_text())
    for key in ("dependencies", "devDependencies", "optionalDependencies", "peerDependencies"):
        assert key not in pkg
    lifecycle = {"preinstall", "install", "postinstall", "prepare", "prepublish", "prepack"}
    assert not lifecycle & set(pkg.get("scripts", {}))
    assert pkg["license"] == "Apache-2.0"
    assert pkg["engines"]["node"] == ">=18"
    assert pkg["bin"] == {"pharmaskills": "bin/pharmaskills.js"}
    assert pkg["repository"]["url"].endswith("aiagentpro/pharmaskills.git")


def test_staged_package_contents(staged: Path) -> None:
    files = [p for p in staged.rglob("*") if p.is_file()]
    rels = [p.relative_to(staged).as_posix() for p in files]
    assert not [r for r in rels if "/evals/" in r or "/examples/" in r or "/fixtures/" in r]
    bad_ext = {".xpt", ".sas7bdat", ".csv", ".parquet", ".xlsx", ".zip", ".db", ".env"}
    # CSV files are only allowed as small authored templates, never as data.
    offenders = [
        r
        for r in rels
        if Path(r).suffix.lower() in bad_ext
        and not (r.endswith(".csv") and "/templates/" in r and (staged / r).stat().st_size < 4096)
    ]
    assert not offenders
    assert {"package.json", "README.md", "LICENSE", "NOTICE", "bin/pharmaskills.js"} <= set(rels)
    assert ".claude-plugin/plugin.json" in rels
    assert len([r for r in rels if r.endswith("/SKILL.md")]) == 36


def test_wheel_hook_skips_evals_and_examples() -> None:
    hook = (ROOT / "scripts" / "hatch_build.py").read_text()
    assert 'ENTRIES = ("SKILL.md", "references", "templates", "scripts")' in hook
    assert "evals" not in hook.split("ENTRIES")[1].split("\n")[0]


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
class TestLauncherDryRun:
    def run(
        self, staged: Path, tmp_path: Path, tools: list[str], args: list[str]
    ) -> subprocess.CompletedProcess[str]:
        bindir = tmp_path / "bin"
        bindir.mkdir(exist_ok=True)
        for tool in tools:
            exe = bindir / tool
            if tool.startswith("python"):
                exe.write_text("#!/bin/sh\necho 3.12\n")
            else:
                exe.write_text("#!/bin/sh\nexit 0\n")
            exe.chmod(exe.stat().st_mode | stat.S_IXUSR)
        env = {
            "PATH": str(bindir),
            "PHARMASKILLS_LAUNCHER_DRY_RUN": "1",
            "HOME": str(tmp_path),
        }
        if os.environ.get("SYSTEMROOT"):  # Node cannot start on Windows without it
            env["SYSTEMROOT"] = os.environ["SYSTEMROOT"]
        node = shutil.which("node")
        assert node
        return subprocess.run(
            [node, str(staged / "bin" / "pharmaskills.js"), *args],
            capture_output=True,
            text=True,
            env=env,
            check=False,
        )

    @pytest.mark.skipif(not POSIX, reason="fake executables are POSIX shell scripts")
    def test_prefers_uvx_and_pins_version(self, staged: Path, tmp_path: Path) -> None:
        res = self.run(staged, tmp_path, ["uvx", "pipx", "python3"], ["mcp", "serve"])
        assert res.returncode == 0, res.stderr
        out = json.loads(res.stdout)
        assert out["runner"] == "uvx"
        assert out["args"] == [
            "--from",
            f"pharmaskills=={_meta.VERSION}",
            "pharmaskills",
            "mcp",
            "serve",
        ]

    @pytest.mark.skipif(not POSIX, reason="fake executables are POSIX shell scripts")
    def test_falls_back_to_pipx(self, staged: Path, tmp_path: Path) -> None:
        res = self.run(staged, tmp_path, ["pipx"], ["doctor", "--no-network"])
        out = json.loads(res.stdout)
        assert out["runner"] == "pipx"
        assert out["args"][:3] == ["run", "--spec", f"pharmaskills=={_meta.VERSION}"]
        assert out["args"][-2:] == ["doctor", "--no-network"]

    @pytest.mark.skipif(not POSIX, reason="fake executables are POSIX shell scripts")
    def test_python_only_prints_uv_install_and_exits_1(self, staged: Path, tmp_path: Path) -> None:
        res = self.run(staged, tmp_path, ["python3"], ["--version"])
        assert res.returncode == 1
        out = json.loads(res.stdout)
        assert out["runner"] is None and "astral.sh/uv/install" in out["install"]
        assert out["python"]

    @pytest.mark.skipif(not POSIX, reason="fake executables are POSIX shell scripts")
    def test_python_only_message_without_dry_run(self, staged: Path, tmp_path: Path) -> None:
        bindir = tmp_path / "b2"
        bindir.mkdir()
        node = shutil.which("node")
        assert node
        res = subprocess.run(
            [node, str(staged / "bin" / "pharmaskills.js"), "doctor"],
            capture_output=True,
            text=True,
            env={"PATH": str(bindir), "HOME": str(tmp_path)},
            check=False,
        )
        assert res.returncode == 1
        assert "install uv" in res.stderr.lower() or "uv with" in res.stderr

    def test_native_skills_install_needs_no_python(self, staged: Path, tmp_path: Path) -> None:
        dest = tmp_path / "out"
        res = self.run(
            staged,
            tmp_path,
            [],
            [
                "skills",
                "install",
                "--agent",
                "claude-code",
                "--skill",
                "sdtm-mapper",
                "--dest",
                str(dest),
                "--json",
            ],
        )
        assert res.returncode == 0, res.stderr
        assert [a["skill"] for a in json.loads(res.stdout)["actions"]] == ["sdtm-mapper"]
        assert (dest / "sdtm-mapper" / "SKILL.md").is_file()
        assert not (dest / "sdtm-mapper" / "evals").exists()
        marker = json.loads((dest / ".pharmaskills-install.json").read_text())
        assert marker["pharmaskills"] == _meta.VERSION
        assert marker["skills"] == ["sdtm-mapper"]
        again = self.run(
            staged,
            tmp_path,
            [],
            [
                "skills",
                "install",
                "--agent",
                "claude-code",
                "--skill",
                "sdtm-mapper",
                "--dest",
                str(dest),
                "--json",
            ],
        )
        assert json.loads(again.stdout)["actions"][0]["status"] == "unchanged"


@pytest.mark.skipif(shutil.which("npm") is None, reason="npm not installed")
def test_npm_pack_dry_run(staged: Path) -> None:
    npm = shutil.which("npm")
    assert npm
    res = subprocess.run(
        [npm, "pack", "--dry-run", "--json"],
        cwd=staged,
        capture_output=True,
        text=True,
        env={**os.environ, "npm_config_loglevel": "error"},
        check=False,
    )
    assert res.returncode == 0, res.stderr
    info = json.loads(res.stdout)[0]
    names = {f["path"] for f in info["files"]}
    assert "bin/pharmaskills.js" in names and "package.json" in names
    assert not [n for n in names if "evals" in n]
