"""The docs generator is deterministic and covers every skill, command and tool."""

from __future__ import annotations

import importlib.util
import re
import sys
from pathlib import Path
from types import ModuleType

import pytest

ROOT = Path(__file__).resolve().parents[2]


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("gen_docs", ROOT / "scripts" / "gen_docs.py")
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules["gen_docs"] = mod
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def generated(tmp_path_factory: pytest.TempPathFactory) -> tuple[ModuleType, Path, dict]:
    mod = _load()
    out = tmp_path_factory.mktemp("docs")
    info = mod.generate(ROOT, out)
    return mod, out, info


def test_one_page_per_skill(generated: tuple[ModuleType, Path, dict]) -> None:
    _, out, info = generated
    ids = sorted(p.parent.name for p in (ROOT / "skills").glob("*/SKILL.md"))
    assert info["skills"] == len(ids) == 36
    pages = sorted(p.stem for p in (out / "skills").glob("*.md") if p.stem != "index")
    assert pages == ids


def test_catalogue_rows(generated: tuple[ModuleType, Path, dict]) -> None:
    _, out, _ = generated
    text = (out / "skills" / "index.md").read_text()
    rows = [ln for ln in text.splitlines() if re.match(r"\| `[a-z0-9-]+` \|", ln)]
    assert len(rows) == 36
    assert "generated, do not edit" in text.lower()


def test_cli_reference_lists_every_leaf(generated: tuple[ModuleType, Path, dict]) -> None:
    import typer.main

    from pharmaskills.cli import app

    _, out, info = generated
    text = (out / "reference" / "cli.md").read_text()
    leaves: list[str] = []

    def walk(cmd: object, path: list[str]) -> None:
        subs = getattr(cmd, "commands", None)
        if isinstance(subs, dict):
            for name, sub in subs.items():
                walk(sub, [*path, name])
        else:
            leaves.append(" ".join(path))

    walk(typer.main.get_command(app), ["pharmaskills"])
    assert len(leaves) > 50
    assert sorted(leaves) == sorted(info["leaves"])
    for leaf in leaves:
        assert f"`{leaf}`" in text, leaf


def test_mcp_and_standards_reference(generated: tuple[ModuleType, Path, dict]) -> None:
    from pharmaskills.mcp_server import build_tool_specs
    from pharmaskills.standards.loader import list_standards

    _, out, _ = generated
    mcp = (out / "reference" / "mcp-tools.md").read_text()
    for spec in build_tool_specs():
        assert f"`{spec.name}`" in mcp
    stds = (out / "reference" / "standards.md").read_text()
    for sid in list_standards():
        assert f"## {sid}" in stds


def test_benchmarks_only_measured_values(generated: tuple[ModuleType, Path, dict]) -> None:
    _, out, info = generated
    bench = info["bench"]
    assert bench is not None
    text = (out / "benchmarks.md").read_text()
    for study in bench["sdtm"]["studies"]:
        assert f"{study['records_gold']:,}" in text
        assert str(study["spec_total"]) in text
    assert "CDISC CORE" in text


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_lifecycle_svg_has_all_skills(
    generated: tuple[ModuleType, Path, dict], theme: str
) -> None:
    _, out, _ = generated
    svg = (out / "assets" / f"lifecycle-{theme}.svg").read_text()
    assert "<title" in svg and 'role="img"' in svg
    assert "prefers-reduced-motion" in svg
    for p in (ROOT / "skills").glob("*/SKILL.md"):
        assert p.parent.name in svg
    assert not (out / "assets" / "lifecycle.svg").exists()


def test_lifecycle_bars_start_at_their_milestone_and_never_overlap(
    generated: tuple[ModuleType, Path, dict],
) -> None:
    mod, _, _ = generated
    from pharmaskills.skilltools.registry import MILESTONES

    skills = mod.load_skills(ROOT)
    bars = mod.lifecycle_layout(skills)
    by_id = {s["id"]: s for s in skills}
    assert set(bars) == {s["id"] for s in skills if s["stage"] != "all"}
    for sid, bar in bars.items():
        start = MILESTONES.index(by_id[sid]["lifecycle"][0])
        assert bar["x"] == mod.milestone_x(start), sid
        assert bar["lane"] == by_id[sid]["stage"], sid
    rows: dict[tuple[str, float], list[tuple[float, float]]] = {}
    for bar in bars.values():
        rows.setdefault((bar["lane"], bar["y"]), []).append((bar["x"], bar["x"] + bar["w"]))
    for spans in rows.values():
        spans.sort()
        for (_, end), (start, _) in zip(spans, spans[1:], strict=False):
            assert end <= start


def test_readme_shows_the_lifecycle_in_light_and_dark() -> None:
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert 'srcset="docs/assets/lifecycle-dark.svg"' in readme
    assert 'src="docs/assets/lifecycle-light.svg"' in readme


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_ecosystem_svg_carries_measured_counts(
    generated: tuple[ModuleType, Path, dict], theme: str
) -> None:
    _, out, info = generated
    svg = (out / "assets" / f"ecosystem-{theme}.svg").read_text()
    assert "<title" in svg and 'role="img"' in svg
    assert f"{info['skills']} skills" in svg
    assert f"{len(info['leaves'])} commands" in svg
    assert f"{info['tools']} tools" in svg
    for part in ("PubMed", "ClinicalTrials.gov", "Define-XML 2.1", "E2B(R3)", "human review"):
        assert part in svg, part
    background = re.search(r'<rect width="\d+" height="\d+" fill="(#[0-9a-f]{6})"', svg)
    assert background is not None
    assert background.group(1) == ("#ffffff" if theme == "light" else "#0d1117")


def test_no_dashes_and_deterministic(
    generated: tuple[ModuleType, Path, dict], tmp_path: Path
) -> None:
    mod, out, _ = generated
    for path in out.rglob("*"):
        if path.is_file():
            text = path.read_text()
            assert chr(0x2014) not in text and chr(0x2013) not in text, path
    second = tmp_path / "again"
    mod.generate(ROOT, second)
    for path in out.rglob("*"):
        if path.is_file():
            assert path.read_text() == (second / path.relative_to(out)).read_text()


def test_lifecycle_text_stays_readable_when_scaled_into_the_readme(
    generated: tuple[ModuleType, Path, dict],
) -> None:
    _, out, _ = generated
    svg = (out / "assets" / "lifecycle-light.svg").read_text()
    width = float(re.search(r'viewBox="0 0 ([\d.]+)', svg).group(1))  # type: ignore[union-attr]
    scale = 1012 / width  # GitHub README column width
    skill = re.search(r'font-size="([\d.]+)"[^>]*>sdtm-mapper<', svg)
    stage = re.search(r'font-size="([\d.]+)"[^>]*>Clinical data <', svg)
    assert skill and float(skill.group(1)) * scale >= 11
    assert stage and float(stage.group(1)) * scale >= 13
