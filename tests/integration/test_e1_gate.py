"""Epic E1 gate: the CLI works end to end on the real repository and as an installed wheel."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from pharmaskills._meta import VERSION

pytestmark = pytest.mark.integration

ROOT = Path(__file__).resolve().parents[2]


def run(*args: str, cwd: Path = ROOT) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "pharmaskills", *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False,
    )


def test_gate_quality_commands_pass_on_repo() -> None:
    for argv in (
        ["skills", "lint"],
        ["qa", "dash-check", str(ROOT)],
        ["qa", "license-guard", str(ROOT)],
    ):
        res = run(*argv)
        assert res.returncode == 0, (argv, res.stdout, res.stderr)


def test_gate_doctor_json_green_offline() -> None:
    res = run("doctor", "--json", "--no-network")
    payload = json.loads(res.stdout)
    assert res.returncode == 0 and payload["ok"] is True


def test_gate_eval_replay_passes_for_every_skill(tmp_path: Path) -> None:
    res = run("eval", "run", "--results-dir", str(tmp_path / "r"))
    assert res.returncode == 0, res.stdout
    assert "Overall:" in res.stdout and "(100%)" in res.stdout


def test_gate_built_wheel_installs_and_runs(tmp_path: Path) -> None:
    uv = shutil.which("uv")
    if uv is None:
        pytest.skip("uv not available")
    dist = tmp_path / "dist"
    build = subprocess.run(
        [uv, "build", "--wheel", "-o", str(dist)], cwd=ROOT, capture_output=True, text=True
    )
    assert build.returncode == 0, build.stderr
    wheel = next(dist.glob("pharmaskills-*.whl"))
    venv = tmp_path / "venv"
    subprocess.run([uv, "venv", "--python", "3.12", str(venv)], check=True, capture_output=True)
    py = venv / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")
    inst = subprocess.run(
        [uv, "pip", "install", "--python", str(py), str(wheel)], capture_output=True, text=True
    )
    assert inst.returncode == 0, inst.stderr
    code = (
        "from pharmaskills.standards import load_standard; "
        "print(len(load_standard('ich-e3').sections))"
    )
    out = subprocess.run([str(py), "-c", code], capture_output=True, text=True, cwd=tmp_path)
    assert out.returncode == 0 and int(out.stdout.strip()) > 80, out.stderr
    ver = subprocess.run(
        [str(py), "-m", "pharmaskills", "--version"], capture_output=True, text=True
    )
    assert ver.stdout.strip() == f"pharmaskills {VERSION}"
