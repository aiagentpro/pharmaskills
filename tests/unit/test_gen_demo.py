# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""The README demo is rendered from captured command output, never from hand-written text."""

from __future__ import annotations

import importlib.util
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path, PurePosixPath

import pytest

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def gen_demo():  # type: ignore[no-untyped-def]
    spec = importlib.util.spec_from_file_location("gen_demo", ROOT / "scripts" / "gen_demo.py")
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules["gen_demo"] = mod
    spec.loader.exec_module(mod)
    return mod


SESSION = [
    {
        "stage": "Clinical data",
        "lines": [
            ("comment", "# Clinical data: raw EDC to SDTM"),
            ("command", "pharmaskills sdtm run PSK-001"),
            ("output", "PSK-001: OK in 1.02s"),
            ("output", "validation: errors=0 warnings=2 <&>"),
            ("skip", "... 3 more lines"),
            ("command", "pharmaskills bench sdtm"),
            ("output", "PSK-001: errors=0 spec=100.0% records=100.0% 0.83s identical=True"),
        ],
    },
    {
        "stage": "Clinical",
        "lines": [
            ("comment", "# Clinical: sample size"),
            ("command", "pharmaskills stats sample-size --design two-means"),
            ("output", "two-means: n per group 64 / 64 (total 128)"),
        ],
    },
]


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_render_is_valid_accessible_svg_with_every_line(gen_demo, theme: str) -> None:  # type: ignore[no-untyped-def]
    svg = gen_demo.render_svg(SESSION, theme)
    root = ET.fromstring(svg)
    assert root.get("role") == "img"
    ns = "{http://www.w3.org/2000/svg}"
    assert root.find(f"{ns}title") is not None and root.find(f"{ns}desc") is not None
    text = "".join(root.itertext())
    for scene in SESSION:
        assert scene["stage"] in text
        for _kind, line in scene["lines"]:
            assert line in text, line


def _base_css(svg: str) -> str:
    css = re.search(r"<style>(.*)</style>", svg, re.S).group(1)  # type: ignore[union-attr]
    return re.sub(r"@keyframes[^{]*\{(?:[^{}]*\{[^{}]*\})*[^{}]*\}", "", css).replace(" ", "")


def test_without_animation_the_first_scene_shows_and_later_scenes_hide(gen_demo) -> None:  # type: ignore[no-untyped-def]
    svg = gen_demo.render_svg(SESSION, "light")
    assert "prefers-reduced-motion" in svg
    base = _base_css(svg)
    assert re.search(r"\.s1\{[^}]*opacity:0", base)
    assert not re.search(r"\.s0\{[^}]*opacity:0", base)
    assert not re.search(r"\.l\d+\{[^}]*opacity:0", base)


def test_render_highlights_passing_results(gen_demo) -> None:  # type: ignore[no-untyped-def]
    svg = gen_demo.render_svg(SESSION, "dark")
    for token in ("errors=0", "records=100.0%", "identical=True", "n per group 64 / 64"):
        assert re.search(rf'<tspan class="ok">{re.escape(token)}</tspan>', svg), token


def test_render_is_deterministic(gen_demo) -> None:  # type: ignore[no-untyped-def]
    assert gen_demo.render_svg(SESSION, "light") == gen_demo.render_svg(SESSION, "light")


def test_keep_marks_every_omitted_run_of_lines(gen_demo) -> None:  # type: ignore[no-untyped-def]
    lines = ["a", "b", "c", "d", "e", "f"]
    assert gen_demo.keep(lines, None) == [("output", x) for x in lines]
    assert gen_demo.keep(lines, [0, 1, 3]) == [
        ("output", "a"), ("output", "b"), ("skip", "... 1 more line"),
        ("output", "d"), ("skip", "... 2 more lines"),
    ]


def test_keep_refuses_a_line_too_wide_for_the_terminal(gen_demo) -> None:  # type: ignore[no-untyped-def]
    with pytest.raises(ValueError, match="too wide"):
        gen_demo.keep(["x" * (gen_demo.MAX_COLS + 1)], None)


def test_sanitize_replaces_the_temporary_directory(gen_demo, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    out = gen_demo.sanitize(f"outputs under {tmp_path}/PSK-001/out\n\n", tmp_path)
    assert out == ["outputs under ./PSK-001/out"]


def test_sanitize_handles_a_temporary_directory_behind_a_symlink(gen_demo) -> None:  # type: ignore[no-untyped-def]
    class Tmp:  # macOS: /var/... resolves to /private/var/...
        def __str__(self) -> str:
            return "/var/t"

        def resolve(self) -> PurePosixPath:  # POSIX on every OS, so Windows CI sees "/" too
            return PurePosixPath("/private/var/t")

    out = gen_demo.sanitize("report: /private/var/t/out/a.json and /var/t/b", Tmp())
    assert out == ["report: ./out/a.json and ./b"]


def test_committed_demo_matches_the_renderer(gen_demo) -> None:  # type: ignore[no-untyped-def]
    for theme in ("light", "dark"):
        svg = (ROOT / "docs" / "assets" / f"demo-{theme}.svg").read_text(encoding="utf-8")
        ET.fromstring(svg)
        assert "errors=0" in svg and "identical=True" in svg
        for stage in ("Clinical data", "Discovery", "Preclinical", "Clinical", "Safety", "CMC"):
            assert f">{stage}<" in svg, stage
        assert "\u2014" not in svg and "\u2013" not in svg


def test_readme_shows_the_demo_above_the_why_section() -> None:
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    hero = readme.split("## Why PharmaSkills", 1)[0]
    assert 'srcset="docs/assets/demo-dark.svg"' in hero
    assert 'src="docs/assets/demo-light.svg"' in hero
    assert "<!-- BEGIN HEADLINE" in hero


TRANSLATIONS = ("zh-CN", "ja", "ko", "es", "pt-BR", "de", "fr")


@pytest.mark.parametrize("lang", TRANSLATIONS)
def test_translated_readmes_show_the_demo_with_a_translated_description(lang: str) -> None:
    text = (ROOT / f"README.{lang}.md").read_text(encoding="utf-8")
    hero = text.split("\n## ", 1)[0]
    assert 'srcset="docs/assets/demo-dark.svg"' in hero
    alt = re.search(r'<img alt="([^"]+)" src="docs/assets/demo-light.svg"', hero)
    assert alt and "Terminal recording" not in alt.group(1)


NUMBER_WORDS = {4: "four", 5: "five", 6: "six", 7: "seven", 8: "eight"}


def _caption_before_demo(text: str) -> str:
    before = text.split('<source media="(prefers-color-scheme: dark)" '
                        'srcset="docs/assets/demo-dark.svg">', 1)[0]
    block = before.rsplit("<p align=\"center\">", 1)[0].rstrip()
    return block.rsplit("\n\n", 1)[-1]


def test_english_caption_above_the_demo_matches_the_scenes(gen_demo) -> None:  # type: ignore[no-untyped-def]
    caption = _caption_before_demo((ROOT / "README.md").read_text(encoding="utf-8"))
    assert caption.startswith("**"), caption
    assert f"{NUMBER_WORDS[len(gen_demo.SCENES)]} real runs" in caption, caption
    assert "synthetic data" in caption


@pytest.mark.parametrize("lang", TRANSLATIONS)
def test_translated_readmes_caption_the_demo(lang: str) -> None:
    caption = _caption_before_demo((ROOT / f"README.{lang}.md").read_text(encoding="utf-8"))
    assert caption.startswith("**") and "pharmaskills setup" not in caption, caption
    assert "SDTM" in caption and "ICH Q3A" in caption, caption


def test_measured_result_below_the_demo_says_what_it_backs() -> None:
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    after = readme.split('src="docs/assets/demo-light.svg"', 1)[1].split("```bash", 1)[0]
    assert "<!-- BEGIN HEADLINE" in after
    assert "**Measured proof behind the SDTM scene:" in after
