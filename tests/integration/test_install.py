"""Install-time test (E6.S1 AC1, AC2): build the wheel, install it in a fresh venv, use it."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

pytestmark = pytest.mark.integration

ROOT = Path(__file__).resolve().parents[2]
IS_WIN = sys.platform == "win32"


def _bin(venv: Path, name: str) -> Path:
    return venv / ("Scripts" if IS_WIN else "bin") / (name + (".exe" if IS_WIN else ""))


@pytest.fixture(scope="module")
def installed(tmp_path_factory: pytest.TempPathFactory) -> dict[str, object]:
    uv = shutil.which("uv")
    if uv is None:
        pytest.skip("uv not available")
    tmp = tmp_path_factory.mktemp("install")
    dist = tmp / "dist"
    build = subprocess.run(
        [uv, "build", "--wheel", "-o", str(dist)], cwd=ROOT, capture_output=True, text=True
    )
    assert build.returncode == 0, build.stderr
    wheel = next(dist.glob("pharmaskills-*.whl"))
    venv = tmp / "venv"
    start = time.perf_counter()
    subprocess.run([uv, "venv", "--python", "3.12", str(venv)], check=True, capture_output=True)
    inst = subprocess.run(
        [uv, "pip", "install", "--python", str(_bin(venv, "python")), str(wheel)],
        capture_output=True,
        text=True,
    )
    elapsed = time.perf_counter() - start
    assert inst.returncode == 0, inst.stderr
    print(f"\nINSTALL_TIME_SECONDS={elapsed:.1f} (venv create + wheel install, warm uv cache)")
    return {"venv": venv, "seconds": elapsed, "tmp": tmp}


def run(installed: dict[str, object], *args: str, cwd: Path) -> subprocess.CompletedProcess[str]:
    exe = _bin(Path(str(installed["venv"])), "pharmaskills")
    return subprocess.run([str(exe), *args], capture_output=True, text=True, cwd=cwd, check=False)


def test_version(installed: dict[str, object], tmp_path: Path) -> None:
    from pharmaskills import _meta

    res = run(installed, "--version", cwd=tmp_path)
    assert res.stdout.strip() == f"pharmaskills {_meta.VERSION}", res.stderr


def test_doctor_not_red(installed: dict[str, object], tmp_path: Path) -> None:
    res = run(installed, "doctor", "--no-network", "--json", cwd=tmp_path)
    payload = json.loads(res.stdout)
    assert res.returncode == 0 and payload["ok"] is True, res.stdout
    names = {c["name"] for c in payload["data"]["checks"]}
    assert "skills-installed" in names


def test_wheel_lists_all_36_skills(installed: dict[str, object], tmp_path: Path) -> None:
    res = run(installed, "skills", "list", "--json", cwd=tmp_path)
    assert res.returncode == 0, res.stderr
    skills = json.loads(res.stdout)["data"]["skills"]
    assert len(skills) == 36
    assert {s["id"] for s in skills} >= {"sdtm-mapper", "csr-e3", "lifecycle-navigator"}


def test_per_skill_install_has_no_evals(installed: dict[str, object], tmp_path: Path) -> None:
    dest = tmp_path / "skills"
    res = run(
        installed,
        "skills",
        "install",
        "--agent",
        "claude-code",
        "--dest",
        str(dest),
        "--skill",
        "sdtm-mapper",
        "--json",
        cwd=tmp_path,
    )
    assert res.returncode == 0, res.stdout + res.stderr
    assert sorted(p.name for p in dest.iterdir() if not p.name.startswith(".")) == ["sdtm-mapper"]
    files = {
        p.relative_to(dest / "sdtm-mapper").parts[0] for p in (dest / "sdtm-mapper").rglob("*")
    }
    assert "evals" not in files and "examples" not in files
    assert (dest / "sdtm-mapper" / "SKILL.md").is_file()
    marker = json.loads((dest / ".pharmaskills-install.json").read_text())
    assert marker["skills"] == ["sdtm-mapper"]
    check = run(installed, "skills", "check-version", "sdtm-mapper", cwd=tmp_path)
    assert check.returncode == 0


def test_install_all_into_agent_folder(installed: dict[str, object], tmp_path: Path) -> None:
    res = run(
        installed,
        "skills",
        "install",
        "--agent",
        "codex",
        "--json",
        cwd=tmp_path,
    )
    assert res.returncode == 0, res.stderr
    folder = tmp_path / ".agents" / "skills"
    assert len([p for p in folder.iterdir() if (p / "SKILL.md").is_file()]) == 36
    assert not list(folder.rglob("evals"))
