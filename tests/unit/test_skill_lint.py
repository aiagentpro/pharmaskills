"""E1.S2: one test per skill-lint rule; a valid skill passes."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest

from pharmaskills.qa.dashcheck import EM_DASH, EN_DASH
from pharmaskills.skilltools.lint import lint_all, lint_skill
from pharmaskills.skilltools.registry import load_registry

Maker = Callable[..., Path]


def codes(folder: Path) -> set[str]:
    return {i.code for i in lint_skill(folder, folder.parents[1])}


def test_valid_skill_passes(make_skill: Maker) -> None:
    folder = make_skill()
    assert lint_skill(folder, folder.parents[1]) == []


def test_sk001_missing_skill_md(make_skill: Maker) -> None:
    folder = make_skill()
    (folder / "SKILL.md").unlink()
    assert "SK001" in codes(folder)


def test_sk002_bad_frontmatter(make_skill: Maker) -> None:
    folder = make_skill()
    (folder / "SKILL.md").write_text("no frontmatter here\n")
    assert "SK002" in codes(folder)


def test_sk003_missing_metadata_keys(make_skill: Maker) -> None:
    folder = make_skill(meta_overrides={"license": None})
    assert "SK003" in codes(folder)
    folder2 = make_skill("other", meta_overrides={"metadata": {"gxp_note": None}})
    text = (folder2 / "SKILL.md").read_text().replace("gxp_note:", "removed_key:")
    (folder2 / "SKILL.md").write_text(text)
    assert "SK003" in codes(folder2)


def test_sk015_lifecycle_must_be_ordered_milestones(make_skill: Maker) -> None:
    ok = make_skill("ok-span", meta_overrides={"metadata": {"lifecycle": ["ind", "phase-3"]}})
    assert "SK015" not in codes(ok)
    for i, bad in enumerate((["phase-3", "ind"], ["ind", "launch"], ["ind"], "ind")):
        folder = make_skill(f"bad-span-{i}", meta_overrides={"metadata": {"lifecycle": bad}})
        assert "SK015" in codes(folder), bad


def test_sk004_name_must_match_folder(make_skill: Maker) -> None:
    folder = make_skill(meta_overrides={"name": "another-name"})
    assert "SK004" in codes(folder)


def test_sk005_description_length_and_empty(make_skill: Maker) -> None:
    assert "SK005" in codes(make_skill(meta_overrides={"description": "x" * 300}))
    assert "SK005" in codes(make_skill("empty-desc", meta_overrides={"description": " "}))


def test_sk006_bad_stage_and_tier(make_skill: Maker) -> None:
    assert "SK006" in codes(make_skill(meta_overrides={"metadata": {"stage": "marketing"}}))
    assert "SK006" in codes(make_skill("bad-tier", meta_overrides={"metadata": {"tier": 3}}))


def test_sk007_missing_and_out_of_order_sections(make_skill: Maker) -> None:
    from tests.conftest import SKILL_BODY

    folder = make_skill(body=SKILL_BODY.replace("## Guardrails", "## Safety rules"))
    msgs = [i.message for i in lint_skill(folder, folder.parents[1]) if i.code == "SK007"]
    assert any("guardrails" in m and "missing" in m for m in msgs)
    swapped = (
        SKILL_BODY.replace("## Inputs", "## TMP")
        .replace("## Workflow", "## Inputs")
        .replace("## TMP", "## Workflow")
    )
    folder2 = make_skill("swapped", body=swapped)
    msgs2 = [i.message for i in lint_skill(folder2, folder2.parents[1]) if i.code == "SK007"]
    assert any("out of order" in m for m in msgs2)


def test_sk008_body_too_long(make_skill: Maker) -> None:
    from tests.conftest import SKILL_BODY

    folder = make_skill(body=SKILL_BODY + "\nline\n" * 400)
    assert "SK008" in codes(folder)


def test_sk009_banner_instruction_required(make_skill: Maker) -> None:
    from tests.conftest import SKILL_BODY

    folder = make_skill(body=SKILL_BODY.replace("draft banner", "notice"))
    assert "SK009" in codes(folder)


def test_sk010_dangling_reference(make_skill: Maker) -> None:
    from tests.conftest import SKILL_BODY

    folder = make_skill(body=SKILL_BODY + "\nSee `references/ghost.md`.\n")
    assert "SK010" in codes(folder)


def test_sk011_too_few_eval_cases(make_skill: Maker) -> None:
    assert "SK011" in codes(make_skill(cases=2))


def test_sk015_needs_adversarial_or_edge_case(make_skill: Maker) -> None:
    assert "SK015" in codes(make_skill(adversarial=False))


def test_sk012_missing_example(make_skill: Maker) -> None:
    assert "SK012" in codes(make_skill(example=False))


@pytest.mark.parametrize("dash", [EM_DASH, EN_DASH])
def test_sk013_dashes_flagged(make_skill: Maker, dash: str) -> None:
    folder = make_skill()
    (folder / "references" / "note.md").write_text(f"a {dash} b\n", encoding="utf-8")
    assert "SK013" in codes(folder)


def test_sk014_tier1_needs_a_tool(make_skill: Maker) -> None:
    folder = make_skill(meta_overrides={"metadata": {"tools": []}})
    assert "SK014" in codes(folder)
    tier2 = make_skill("tier-two", meta_overrides={"metadata": {"tier": 2, "tools": []}})
    assert "SK014" not in codes(tier2)


def test_lint_all_and_registry(make_skill: Maker) -> None:
    a = make_skill("alpha-skill")
    make_skill("beta-skill")
    root = a.parents[1]
    assert lint_all(root) == []
    assert lint_all(root, only="alpha-skill") == []
    reg = load_registry(root)
    assert [s.id for s in reg] == ["alpha-skill", "beta-skill"]
    assert reg[0].tier == 1 and reg[0].stage == "clinical" and reg[0].min_version == "0.1.0"
