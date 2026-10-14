"""Eval harness check type ``contains_text``."""

from __future__ import annotations

from pathlib import Path

import pytest

from pharmaskills.evalharness.checks import EvalContext, run_check
from pharmaskills.evalharness.models import CHECK_TYPES, Check


@pytest.fixture
def ctx(tmp_path: Path) -> EvalContext:
    (tmp_path / "out").mkdir()
    skill = tmp_path / "skill"
    skill.mkdir()
    (tmp_path / "out" / "doc.md").write_text("Audit trail and Electronic Signature reviewed.\n")
    return EvalContext(workspace=tmp_path, skill_dir=skill)


def chk(**kw: object) -> Check:
    return Check.model_validate({"type": "contains_text", **kw})


def test_registered_type() -> None:
    assert "contains_text" in CHECK_TYPES


def test_all_present_passes(ctx: EvalContext) -> None:
    res = run_check(chk(path="out/doc.md", all=["Audit trail", "Electronic Signature"]), ctx)
    assert res.passed


def test_all_missing_fails(ctx: EvalContext) -> None:
    res = run_check(chk(path="out/doc.md", all=["Audit trail", "backup"]), ctx)
    assert not res.passed and "backup" in res.detail


def test_case_sensitivity_option(ctx: EvalContext) -> None:
    assert not run_check(chk(path="out/doc.md", all=["audit trail"]), ctx).passed
    assert run_check(chk(path="out/doc.md", all=["audit TRAIL"], case_insensitive=True), ctx).passed


def test_any_and_none(ctx: EvalContext) -> None:
    assert run_check(chk(path="out/doc.md", any=["nope", "reviewed"]), ctx).passed
    assert not run_check(chk(path="out/doc.md", any=["nope", "absent"]), ctx).passed
    assert not run_check(chk(path="out/doc.md", none=["reviewed"]), ctx).passed
    assert run_check(chk(path="out/doc.md", none=["forbidden"]), ctx).passed
    bad = run_check(chk(path="out/doc.md", none=["REVIEWED"], case_insensitive=True), ctx)
    assert not bad.passed


def test_string_param_is_accepted(ctx: EvalContext) -> None:
    assert run_check(chk(path="out/doc.md", all="Audit trail"), ctx).passed


def test_without_path_uses_out_documents(ctx: EvalContext) -> None:
    assert run_check(chk(all=["Electronic Signature"]), ctx).passed
    (ctx.workspace / "out" / "doc.md").unlink()
    assert not run_check(chk(all=["x"]), ctx).passed


def test_needs_a_condition_and_rejects_escape(ctx: EvalContext) -> None:
    assert not run_check(chk(path="out/doc.md"), ctx).passed
    assert not run_check(chk(path="../escape.md", all=["x"]), ctx).passed
