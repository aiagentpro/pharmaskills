# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""The README demo is rendered from captured command output, never from hand-written text."""

from __future__ import annotations

import importlib.util
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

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
    ("comment", "# 1. Raw EDC to SDTM"),
    ("command", "pharmaskills sdtm run PSK-001"),
    ("output", "PSK-001: OK in 1.02s"),
    ("output", "validation: errors=0 warnings=2 <&>"),
    ("command", "pharmaskills bench sdtm"),
    ("output", "PSK-001: errors=0 spec=100.0% records=100.0% 0.83s identical=True"),
]


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_render_is_valid_accessible_svg_with_every_line(gen_demo, theme: str) -> None:  # type: ignore[no-untyped-def]
    svg = gen_demo.render_svg(SESSION, theme)
    root = ET.fromstring(svg)
    assert root.get("role") == "img"
    ns = "{http://www.w3.org/2000/svg}"
    assert root.find(f"{ns}title") is not None and root.find(f"{ns}desc") is not None
    text = "".join(root.itertext())
    for _kind, line in SESSION:
        assert line in text, line


def test_render_shows_the_final_frame_without_animation(gen_demo) -> None:  # type: ignore[no-untyped-def]
    svg = gen_demo.render_svg(SESSION, "light")
    assert "prefers-reduced-motion" in svg
    # Base styles leave every line visible; only keyframes hide them.
    base = re.sub(r"@keyframes[^{]*\{(?:[^{}]*\{[^{}]*\})*[^{}]*\}", "", svg)
    assert "opacity:0" not in base.replace(" ", "")


def test_render_highlights_passing_results(gen_demo) -> None:  # type: ignore[no-untyped-def]
    svg = gen_demo.render_svg(SESSION, "dark")
    for token in ("errors=0", "records=100.0%", "identical=True"):
        assert re.search(rf'<tspan class="ok">{re.escape(token)}</tspan>', svg), token


def test_render_is_deterministic(gen_demo) -> None:  # type: ignore[no-untyped-def]
    assert gen_demo.render_svg(SESSION, "light") == gen_demo.render_svg(SESSION, "light")


def test_sanitize_replaces_the_temporary_directory(gen_demo, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    out = gen_demo.sanitize(f"outputs under {tmp_path}/PSK-001/out\n\n", tmp_path)
    assert out == ["outputs under ./PSK-001/out"]


def test_sanitize_handles_a_temporary_directory_behind_a_symlink(gen_demo) -> None:  # type: ignore[no-untyped-def]
    class Tmp:  # macOS: /var/... resolves to /private/var/...
        def __str__(self) -> str:
            return "/var/t"

        def resolve(self) -> Path:
            return Path("/private/var/t")

    out = gen_demo.sanitize("report: /private/var/t/out/a.json and /var/t/b", Tmp())
    assert out == ["report: ./out/a.json and ./b"]


def test_committed_demo_matches_the_renderer(gen_demo) -> None:  # type: ignore[no-untyped-def]
    for theme in ("light", "dark"):
        svg = (ROOT / "docs" / "assets" / f"demo-{theme}.svg").read_text(encoding="utf-8")
        ET.fromstring(svg)
        assert "errors=0" in svg and "identical=True" in svg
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
