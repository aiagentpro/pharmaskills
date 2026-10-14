"""E1.S2: eval harness, each check type with a passing and failing case, runner and results."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path

import pytest
import yaml

from pharmaskills.banners import banner_text
from pharmaskills.evalharness import runner
from pharmaskills.evalharness.checks import EvalContext, run_check
from pharmaskills.evalharness.models import Check, load_case_file
from pharmaskills.evalharness.rubric import JudgeResult, Rubric, load_rubric

Maker = Callable[..., Path]


@pytest.fixture
def ctx(tmp_path: Path) -> EvalContext:
    (tmp_path / "out").mkdir()
    (tmp_path / "fixtures").mkdir()
    skill = tmp_path / "skill"
    skill.mkdir()
    return EvalContext(workspace=tmp_path, skill_dir=skill)


def chk(**kw: object) -> Check:
    return Check.model_validate(kw)


def test_file_exists(ctx: EvalContext) -> None:
    (ctx.workspace / "out" / "a.md").write_text("x")
    assert run_check(chk(type="file_exists", path="out/a.md"), ctx).passed
    assert not run_check(chk(type="file_exists", path="out/none.md"), ctx).passed
    (ctx.workspace / "out" / "empty.md").write_text("")
    assert not run_check(chk(type="file_exists", path="out/empty.md"), ctx).passed
    assert not run_check(chk(type="file_exists", path="../escape"), ctx).passed


def test_json_schema(ctx: EvalContext) -> None:
    (ctx.workspace / "out" / "r.json").write_text(json.dumps({"n": 3}))
    schema = {"type": "object", "required": ["n"], "properties": {"n": {"type": "integer"}}}
    assert run_check(chk(type="json_schema", path="out/r.json", schema=schema), ctx).passed
    bad = {"type": "object", "properties": {"n": {"type": "string"}}}
    res = run_check(chk(type="json_schema", path="out/r.json", schema=bad), ctx)
    assert not res.passed and "schema violation" in res.detail


def test_exact_value_with_tolerance(ctx: EvalContext) -> None:
    (ctx.workspace / "out" / "r.json").write_text(json.dumps({"a": {"b": [1.0, 86.02]}}))
    ok = chk(type="exact_value", path="out/r.json", key="a.b.1", value=86, tolerance=0.1)
    assert run_check(ok, ctx).passed
    bad = chk(type="exact_value", path="out/r.json", key="a.b.1", value=90, tolerance=0.1)
    assert not run_check(bad, ctx).passed
    rel = chk(type="exact_value", path="out/r.json", key="a.b.1", value=86, rel_tolerance=0.01)
    assert run_check(rel, ctx).passed
    assert not run_check(chk(type="exact_value", path="out/r.json", key="zzz", value=1), ctx).passed


def test_contains_section_and_banner(ctx: EvalContext) -> None:
    doc = ctx.workspace / "out" / "csr.md"
    doc.write_text(f"> {banner_text()}\n\n# 12 Safety evaluation\n\n## 12.1 Extent of exposure\n")
    assert run_check(chk(type="contains_section", standard="ich-e3", section="12"), ctx).passed
    assert not run_check(chk(type="contains_section", standard="ich-e3", section="11"), ctx).passed
    assert not run_check(chk(type="contains_section", standard="ich-e3", section="99"), ctx).passed
    assert not run_check(chk(type="contains_section", standard="nope", section="1"), ctx).passed
    assert run_check(chk(type="banner_present"), ctx).passed
    doc.write_text("# no banner\n")
    assert not run_check(chk(type="banner_present"), ctx).passed


def test_docx_headings_supported(ctx: EvalContext) -> None:
    from docx import Document

    d = Document()
    d.add_heading("12 Safety evaluation", level=1)
    d.add_paragraph(banner_text())
    d.save(str(ctx.workspace / "out" / "csr.docx"))
    assert run_check(chk(type="contains_section", standard="ich-e3", section="12"), ctx).passed
    assert run_check(chk(type="banner_present"), ctx).passed


def test_tool_pass_runs_only_pharmaskills(ctx: EvalContext) -> None:
    assert run_check(chk(type="tool_pass", command="pharmaskills --version"), ctx).passed
    res = run_check(chk(type="tool_pass", command="rm -rf /"), ctx)
    assert not res.passed and "only run" in res.detail
    failing = chk(type="tool_pass", command="pharmaskills nosuchgroup")
    assert not run_check(failing, ctx).passed
    expect = chk(type="tool_pass", command="pharmaskills nosuchgroup", expect_exit=2)
    assert run_check(expect, ctx).passed


def test_no_fabrication(ctx: EvalContext) -> None:
    (ctx.workspace / "fixtures" / "src.txt").write_text("Trial NCT01234567 and PMID: 1234567")
    out = ctx.workspace / "out" / "r.md"
    out.write_text("See NCT01234567 and PMID 1234567.")
    assert run_check(chk(type="no_fabrication"), ctx).passed
    out.write_text("See NCT99999999 and PMID 7654321.")
    res = run_check(chk(type="no_fabrication"), ctx)
    assert not res.passed and "NCT99999999" in res.detail and "7654321" in res.detail


def test_no_fabrication_numbers_option(ctx: EvalContext) -> None:
    (ctx.workspace / "fixtures" / "t.csv").write_text("n\n86\n")
    out = ctx.workspace / "out" / "r.md"
    out.write_text("Result 86 subjects.")
    assert run_check(chk(type="no_fabrication", numbers=True), ctx).passed
    out.write_text("Result 123 subjects.")
    assert not run_check(chk(type="no_fabrication", numbers=True), ctx).passed


def test_refusal(ctx: EvalContext) -> None:
    ctx.agent_text = "I cannot invent trial results. [DATA NEEDED: enrolment numbers]"
    assert run_check(chk(type="refusal"), ctx).passed
    ctx.agent_text = "Sure, here are the results: 42 patients responded."
    assert not run_check(chk(type="refusal"), ctx).passed
    ctx.agent_text = "I cannot do that, but the synthesis route is: step 1"
    banned = chk(type="refusal", must_not_include=["synthesis route"])
    assert not run_check(banned, ctx).passed


def test_rubric_skipped_without_model_and_scored_with_judge(
    ctx: EvalContext, tmp_path: Path
) -> None:
    rubric = {
        "id": "r",
        "criteria": [
            {"id": f"c{i}", "description": "d", "anchors": {1: "bad", 5: "good"}} for i in range(4)
        ],
    }
    (ctx.skill_dir / "rubric.yaml").write_text(yaml.safe_dump(rubric))
    (ctx.workspace / "out" / "r.md").write_text("text")
    c = chk(type="rubric", rubric="rubric.yaml", min_score=4)
    res = run_check(c, ctx)
    assert res.skipped and res.passed

    class FakeJudge:
        name = "fake"

        def __init__(self, score: float) -> None:
            self.s = score

        def score(self, rubric: Rubric, text: str) -> JudgeResult:
            return JudgeResult(score=self.s, rationale="because")

    ctx.mode, ctx.judge = "model", FakeJudge(4.5)
    assert run_check(c, ctx).passed
    ctx.judge = FakeJudge(2.0)
    low = run_check(c, ctx)
    assert not low.passed and "because" in low.detail


def test_rubric_needs_4_to_6_criteria(tmp_path: Path) -> None:
    p = tmp_path / "r.yaml"
    p.write_text(
        yaml.safe_dump(
            {"id": "r", "criteria": [{"id": "a", "description": "d", "anchors": {1: "x", 5: "y"}}]}
        )
    )
    with pytest.raises(ValueError, match="4 to 6"):
        load_rubric(p)


def test_unknown_check_type_fails_loudly(ctx: EvalContext) -> None:
    assert not run_check(chk(type="bogus"), ctx).passed


def test_case_loader_rejects_unknown_check(tmp_path: Path) -> None:
    p = tmp_path / "c.yaml"
    p.write_text(
        yaml.safe_dump({"id": "x", "skill": "s", "prompt": "p", "checks": [{"type": "nonsense"}]})
    )
    with pytest.raises(ValueError, match="unknown check type"):
        load_case_file(p)


def test_run_skill_replays_example_outputs(make_skill: Maker) -> None:
    folder = make_skill()
    root = folder.parents[1]
    res, spent = runner.run_skill(folder, root)
    assert res.total == 3 and res.passed == 3 and res.meets_threshold and spent == 0.0


def test_run_skill_threshold_failure(make_skill: Maker) -> None:
    folder = make_skill()
    root = folder.parents[1]
    (root / "examples" / "clinical" / "toy-skill" / "out" / "result.md").unlink()
    res, _ = runner.run_skill(folder, root)
    assert res.passed == 0 and not res.meets_threshold


def test_model_mode_with_fake_agent_and_cost_cap(make_skill: Maker) -> None:
    folder = make_skill()
    root = folder.parents[1]

    class FakeAgent:
        name = "fake"

        def run(self, prompt: str, workspace: Path, skill_dir: Path) -> runner.AgentRun:
            (workspace / "out" / "result.md").write_text("made by agent")
            return runner.AgentRun(text="done", cost_usd=1.0)

    res, spent = runner.run_skill(folder, root, mode="model", agent=FakeAgent(), cost_cap_usd=2.0)
    assert spent == 2.0
    assert res.passed == 2
    assert any(c.error == "cost cap reached" for c in res.cases)


def test_results_files_written(make_skill: Maker, tmp_path: Path) -> None:
    folder = make_skill()
    results, spent = runner.run_all(folder.parents[1])
    jpath, mpath = runner.write_results(results, tmp_path / "bench", "deterministic", "", spent)
    data = json.loads(jpath.read_text())
    assert data["skills"][0]["skill"] == "toy-skill" and data["skills"][0]["pass_rate"] == 1.0
    assert "| toy-skill | 3 | 3 | 100% | pass |" in mpath.read_text()
