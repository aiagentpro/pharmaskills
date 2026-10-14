"""Literature review tools: PRISMA reconciliation and screening log checks."""

from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner

from pharmaskills.cli_lit import app
from pharmaskills.lit.prisma import LitInputError, check_prisma, load_prisma
from pharmaskills.lit.screening import check_screening_log

runner = CliRunner()

GOOD: dict[str, Any] = {
    "identification": {
        "databases": [{"name": "PubMed", "records": 120}],
        "records_identified": 120,
        "duplicates_removed": 20,
    },
    "screening": {
        "records_screened": 100,
        "records_excluded": 80,
        "reports_sought": 20,
        "reports_not_retrieved": 2,
    },
    "eligibility": {
        "reports_assessed": 18,
        "reports_excluded": 8,
        "exclusion_reasons": {"wrong population": 5, "wrong design": 3},
    },
    "included": {"studies_included": 10},
}


def _write(path: Path, data: Any) -> Path:
    path.write_text(json.dumps(data))
    return path


def test_good_counts_reconcile() -> None:
    rep = check_prisma(GOOD)
    assert rep.ok and not rep.errors and len(rep.equations) == 4


def test_empty_search_reconciles() -> None:
    zero = {
        "identification": {"records_identified": 0, "duplicates_removed": 0},
        "screening": {
            "records_screened": 0,
            "records_excluded": 0,
            "reports_sought": 0,
            "reports_not_retrieved": 0,
        },
        "eligibility": {"reports_assessed": 0, "reports_excluded": 0},
        "included": {"studies_included": 0},
    }
    rep = check_prisma(zero)
    assert rep.ok and rep.empty and "no records" in rep.message


def test_empty_with_nonzero_fails() -> None:
    bad = copy.deepcopy(GOOD)
    bad["identification"]["records_identified"] = 0
    bad["identification"]["databases"] = []
    assert not check_prisma(bad).ok


@pytest.mark.parametrize(
    ("section", "key", "value"),
    [
        ("identification", "duplicates_removed", 19),
        ("screening", "records_excluded", 79),
        ("screening", "reports_not_retrieved", 3),
        ("included", "studies_included", 11),
    ],
)
def test_each_equation_detects_mismatch(section: str, key: str, value: int) -> None:
    bad = copy.deepcopy(GOOD)
    bad[section][key] = value
    rep = check_prisma(bad)
    assert not rep.ok and any("!=" in e for e in rep.errors)


def test_reasons_and_databases_must_sum() -> None:
    bad = copy.deepcopy(GOOD)
    bad["eligibility"]["exclusion_reasons"] = {"wrong design": 3}
    bad["identification"]["databases"] = [{"name": "PubMed", "records": 100}]
    errs = check_prisma(bad).errors
    assert any("exclusion_reasons sum" in e for e in errs)
    assert any("databases records sum" in e for e in errs)


def test_missing_reasons_and_bad_types() -> None:
    bad = copy.deepcopy(GOOD)
    del bad["eligibility"]["exclusion_reasons"]
    assert any("required" in e for e in check_prisma(bad).errors)
    bad2 = copy.deepcopy(GOOD)
    bad2["eligibility"]["exclusion_reasons"] = {"x": "five"}
    assert any("integers" in e for e in check_prisma(bad2).errors)
    bad3 = copy.deepcopy(GOOD)
    bad3["screening"]["records_screened"] = -1
    bad3["included"] = []
    errs = check_prisma(bad3).errors
    assert any("non-negative" in e for e in errs) and any("'included'" in e for e in errs)
    bad4 = copy.deepcopy(GOOD)
    del bad4["screening"]["reports_sought"]
    assert not check_prisma(bad4).ok


def test_load_prisma_errors(tmp_path: Path) -> None:
    with pytest.raises(LitInputError):
        load_prisma(tmp_path / "nope.json")
    p = tmp_path / "bad.json"
    p.write_text("{not json")
    with pytest.raises(LitInputError):
        load_prisma(p)
    _write(p, [1, 2])
    with pytest.raises(LitInputError):
        load_prisma(p)


def test_screening_log_ok(tmp_path: Path) -> None:
    p = tmp_path / "s.csv"
    p.write_text(
        "pmid,title,decision,reason\n111,A,include,meets PICO\n222,B,exclude,wrong population\n"
    )
    rep = check_screening_log(p)
    assert rep.ok and rep.included == 1 and rep.excluded == 1 and rep.records == 2


def test_screening_log_problems(tmp_path: Path) -> None:
    p = tmp_path / "s.csv"
    p.write_text(
        "pmid,decision,reason\n,include,x\n111,maybe,x\n111,include,\n222,exclude,ok\n222,exclude,ok\n"
    )
    rep = check_screening_log(p)
    assert not rep.ok
    text = " ".join(rep.errors)
    assert (
        "PMID" in text and "decision" in text and "reason is empty" in text and "duplicate" in text
    )


def test_screening_log_header_and_empty(tmp_path: Path) -> None:
    p = tmp_path / "s.csv"
    p.write_text("pmid,title\n1,a\n")
    assert not check_screening_log(p).ok
    p.write_text("pmid,decision,reason\n")
    rep = check_screening_log(p)
    assert rep.ok and "no records" in rep.message
    with pytest.raises(LitInputError):
        check_screening_log(tmp_path / "missing.csv")


def test_cli_prisma_pass_fail_and_error(tmp_path: Path) -> None:
    good = _write(tmp_path / "g.json", GOOD)
    out = tmp_path / "r.json"
    res = runner.invoke(app, ["check-prisma", str(good), "--out", str(out)])
    assert res.exit_code == 0 and json.loads(out.read_text())["ok"] is True
    bad = copy.deepcopy(GOOD)
    bad["included"]["studies_included"] = 12
    res = runner.invoke(
        app, ["check-prisma", str(_write(tmp_path / "b.json", bad)), "--out", str(out), "--json"]
    )
    assert res.exit_code == 2 and json.loads(res.stdout)["ok"] is False
    res = runner.invoke(app, ["check-prisma", str(tmp_path / "none.json"), "--out", str(out)])
    assert res.exit_code == 1


def test_cli_screening(tmp_path: Path) -> None:
    p = tmp_path / "s.csv"
    p.write_text("pmid,decision,reason\n1,include,ok\n")
    out = tmp_path / "r.json"
    assert runner.invoke(app, ["check-screening-log", str(p), "--out", str(out)]).exit_code == 0
    p.write_text("pmid,decision,reason\n,include,\n")
    assert runner.invoke(app, ["check-screening-log", str(p), "--out", str(out)]).exit_code == 2
    assert (
        runner.invoke(
            app, ["check-screening-log", str(tmp_path / "x.csv"), "--out", str(out)]
        ).exit_code
        == 1
    )
