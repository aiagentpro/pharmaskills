"""E2: dates, expression language, units, XPT and Dataset-JSON writers, controlled terminology."""

from __future__ import annotations

import json
from pathlib import Path

import polars as pl
import pyreadstat
import pytest
from typer.testing import CliRunner

from pharmaskills.cli import app
from pharmaskills.config import load_settings
from pharmaskills.ct import (
    CTError,
    install_package,
    list_cached_versions,
    load_cached,
    parse_package,
    sync,
)
from pharmaskills.sdtm import dates, units
from pharmaskills.sdtm.datasetjson import dataset_json, write_dataset_json
from pharmaskills.sdtm.expr import ExprError, parse_expression
from pharmaskills.sdtm.xpt import XptError, ibm_to_ieee, ieee_to_ibm, write_xpt

CT_FILE = Path(__file__).resolve().parents[1] / "fixtures" / "ct" / "sdtm_terminology_subset.txt"
runner = CliRunner()


# ---------------------------------------------------------------- dates
@pytest.mark.parametrize(
    ("text", "fmts", "want"),
    [
        ("12-JAN-2025", ["%d-%b-%Y"], "2025-01-12"),
        ("UN-MAR-2025", ["%d-%b-%Y"], "2025-03"),
        ("UN-UNK-2025", ["%d-%b-%Y"], "2025"),
        ("31.01.2025", ["%d.%m.%Y"], "2025-01-31"),
        ("UN.03.2025", ["%d.%m.%Y"], "2025-03"),
        ("01/31/2025", ["%m/%d/%Y"], "2025-01-31"),
        ("12JAN2025", ["%d%b%Y"], "2025-01-12"),
        ("2025-03", ["%d-%b-%Y"], "2025-03"),
        ("2025-03-04", ["%d-%b-%Y"], "2025-03-04"),
        ("31-FEB-2025", ["%d-%b-%Y"], None),
        ("2025-13-45", ["%Y-%m-%d"], None),
        ("garbage", ["%Y-%m-%d"], None),
        ("", ["%Y-%m-%d"], None),
        (None, ["%Y-%m-%d"], None),
    ],
)
def test_parse_date_value(text: str | None, fmts: list[str], want: str | None) -> None:
    assert dates.parse_date_value(text, fmts) == want


def test_two_digit_year_and_time_helpers() -> None:
    assert dates.parse_date_value("05/03/25", ["%d/%m/%y"]) == "2025-03-05"
    assert dates.parse_date_value("05/03/85", ["%d/%m/%y"]) == "1985-03-05"
    assert dates.parse_time("9:05") == "09:05"
    assert dates.parse_time("23:59:10") == "23:59:10"
    assert dates.parse_time("25:00") is None
    assert dates.combine_date_time("2025-01-02", "14:30") == "2025-01-02T14:30"
    assert dates.combine_date_time("2025-01", "14:30") == "2025-01"
    assert dates.combine_date_time(None, "14:30") is None


def test_study_day_has_no_day_zero() -> None:
    assert dates.study_day("2025-01-10", "2025-01-10") == 1
    assert dates.study_day("2025-01-11", "2025-01-10") == 2
    assert dates.study_day("2025-01-09", "2025-01-10") == -1
    assert dates.study_day("2025-01", "2025-01-10") is None
    assert dates.study_day("2025-01-09", None) is None


def test_years_and_days_between_and_iso_validity() -> None:
    assert dates.years_between("1980-06-15", "2025-06-14") == 44
    assert dates.years_between("1980-06-15", "2025-06-15") == 45
    assert dates.years_between("1980", "2025-06-15") is None
    assert dates.days_between("2025-01-01", "2025-01-31") == 30
    assert dates.is_valid_iso("2025") and dates.is_valid_iso("2025-02-28T10:30")
    assert not dates.is_valid_iso("2025-02-30") and not dates.is_valid_iso("12-JAN-2025")
    assert dates.compare_iso("2025-03", "2025-03-15") == 0
    assert dates.compare_iso("2025-04-01", "2025-03-15") == 1
    assert dates.compare_iso(None, "2025") is None


# ---------------------------------------------------------------- expr
def test_expr_arithmetic_strings_and_null_propagation() -> None:
    env = {"A": 4, "B": None, "S": " ab "}
    assert parse_expression("A * 2 + 1").evaluate(env) == 9
    assert parse_expression("A / 0").evaluate(env) is None
    assert parse_expression("A + B").evaluate(env) is None
    assert parse_expression("upper(trim(S))").evaluate(env) == "AB"
    assert parse_expression('"x" if A > 3 else "y"').evaluate(env) == "x"
    assert parse_expression("coalesce(B, 7)").evaluate(env) == 7
    assert parse_expression("isnull(B)").evaluate(env) is True
    assert parse_expression("fmt(5.0)").evaluate({}) == "5"
    assert (
        parse_expression("years_between(X, Y)").evaluate({"X": "2000-01-01", "Y": "2025-01-01"})
        == 25
    )
    assert parse_expression("A > 1 and A < 9").evaluate(env) is True
    assert parse_expression("A < B").evaluate(env) is None


@pytest.mark.parametrize(
    "bad",
    [
        "__import__('os').system('x')",
        "open('f')",
        "A.__class__",
        "[x for x in A]",
        "lambda: 1",
        "A[0]",
        "eval('1')",
        "A if",
        "f'{A}'",
        "A @ B",
        "a" * 600,
    ],
)
def test_expr_rejects_unsafe_or_invalid(bad: str) -> None:
    with pytest.raises(ExprError):
        parse_expression(bad)


def test_expr_guards_against_resource_abuse() -> None:
    assert parse_expression("2 ** 1000").evaluate({}) is None
    assert parse_expression('"ab" * 5').evaluate({}) is None


# ---------------------------------------------------------------- units
def test_unit_conversion_reference_values() -> None:
    assert units.convert("GLUC", 100.0, "mg/dL") == (5.55062, "mmol/L")
    assert units.convert("GLUC", 5.0, "mmol/L") == (5.0, "mmol/L")
    assert units.convert("HGB", 14.0, "g/dL") == (140.0, "g/L")
    assert units.convert("CREAT", 1.0, "mg/dL")[0] == pytest.approx(88.4)
    assert units.convert("TEMP", 98.6, "F")[0] == pytest.approx(37.0, abs=0.01)
    assert units.convert("WEIGHT", 154.0, "lb")[0] == pytest.approx(69.85, abs=0.01)
    assert units.convert("WBC", 6.5, "10^3/uL") == (6.5, "10^9/L")
    assert units.convert("HBA1C", 53.0, "mmol/mol")[0] == pytest.approx(7.0, abs=0.01)


def test_unit_conversion_errors_and_table_size() -> None:
    with pytest.raises(units.UnitConversionError):
        units.convert("NOPE", 1.0, "mg/dL")
    with pytest.raises(units.UnitConversionError):
        units.convert("GLUC", 1.0, "furlongs")
    with pytest.raises(units.UnitConversionError):
        units.convert("GLUC", 1.0, None)
    labs = [
        a
        for a in units.ANALYTES
        if a not in {"SYSBP", "DIABP", "PULSE", "TEMP", "WEIGHT", "HEIGHT"}
    ]
    assert len(labs) >= 30
    assert units.normalize_unit("MG/DL") == "mg/dL"
    assert units.standard_unit("glUC") == "mmol/L"


# ---------------------------------------------------------------- XPT
def test_ibm_float_round_trip() -> None:
    for v in (0.0, 1.0, -1.0, 0.1, 86.02, 123456.789, -0.000321, 1e-5, 5.55062):
        back = ibm_to_ieee(ieee_to_ibm(v))
        assert back == pytest.approx(v, rel=1e-12, abs=1e-15)
    assert ibm_to_ieee(b"\x2e" + b"\x00" * 7) is None
    assert ieee_to_ibm(1.0).hex() == "4110000000000000"


def test_xpt_round_trip_with_pyreadstat(tmp_path: Path) -> None:
    df = pl.DataFrame(
        {
            "STUDYID": ["S1", "S1", "S1"],
            "AESEQ": [1, 2, 3],
            "AETERM": ["Headache", None, "Nausea"],
            "AESTDY": [1.5, None, -3.0],
        }
    )
    p = write_xpt(df, tmp_path / "ae.xpt", "AE", "Adverse Events", {"AETERM": "Reported Term"})
    pdf, meta = pyreadstat.read_xport(str(p))
    assert list(pdf.columns) == ["STUDYID", "AESEQ", "AETERM", "AESTDY"]
    assert pdf["AETERM"].tolist() == ["Headache", "", "Nausea"]
    assert pdf["AESEQ"].tolist() == [1.0, 2.0, 3.0]
    assert pdf["AESTDY"].tolist()[0] == 1.5 and pdf["AESTDY"].isna().tolist() == [
        False,
        True,
        False,
    ]
    assert meta.table_name == "AE" and meta.column_labels[2] == "Reported Term"


def test_xpt_is_byte_identical_and_enforces_limits(tmp_path: Path) -> None:
    df = pl.DataFrame({"A": ["x"], "N": [1.0]})
    a = write_xpt(df, tmp_path / "a.xpt", "T", "t", {})
    b = write_xpt(df, tmp_path / "b.xpt", "T", "t", {})
    assert a.read_bytes() == b.read_bytes()
    with pytest.raises(XptError):
        write_xpt(pl.DataFrame({"TOOLONGNAME": ["x"]}), tmp_path / "c.xpt", "T", "t", {})
    with pytest.raises(XptError):
        write_xpt(pl.DataFrame({"A": ["é"]}), tmp_path / "d.xpt", "T", "t", {})
    with pytest.raises(XptError):
        write_xpt(pl.DataFrame({"A": ["x"]}), tmp_path / "e.xpt", "TOOLONGNAME", "t", {})
    with pytest.raises(XptError):
        write_xpt(pl.DataFrame({"A": ["x" * 201]}), tmp_path / "f.xpt", "T", "t", {})


def test_dataset_json_structure_and_types(tmp_path: Path) -> None:
    df = pl.DataFrame({"USUBJID": ["S-1", "S-2"], "AESEQ": [1, 2], "AGE": [40.5, None]})
    payload = dataset_json(
        df,
        "AE",
        "Adverse Events",
        "S",
        {"USUBJID": "Unique Subject"},
        ["USUBJID", "AESEQ"],
        "2025-01-01T00:00:00",
        "2025-09-26",
    )
    assert payload["datasetJSONVersion"] == "1.1.0" and payload["records"] == 2
    types = {c["name"]: c["dataType"] for c in payload["columns"]}
    assert types == {"USUBJID": "string", "AESEQ": "integer", "AGE": "float"}
    assert payload["columns"][0]["keySequence"] == 1 and payload["columns"][0]["length"] == 3
    assert payload["rows"][1] == ["S-2", 2, None]
    p = write_dataset_json(tmp_path / "ae.json", payload)
    assert json.loads(p.read_text())["itemGroupOID"] == "IG.AE"


# ---------------------------------------------------------------- CT
def test_ct_parse_lookup_and_validation() -> None:
    ct = parse_package(CT_FILE, "fixture")
    sex = ct.codelist("C66731")
    assert sex is not None and not sex.extensible and set(sex.values()) >= {"F", "M"}
    assert ct.codelist("SEX") is sex
    hit = ct.lookup("10^3/uL", "UNIT")
    assert hit and hit[0].submission_value == "10^9/L" and hit[0].match == "synonym"
    assert ct.lookup("mild", "C66769")[0].match == "case-insensitive"
    assert ct.lookup("nothing", "C66769") == []
    assert ct.lookup("M", "NOPE") == []
    ok = ct.validate_values("C66769", ["MILD", "SEVERE"])
    assert ok["ok"] and ok["invalid"] == []
    bad = ct.validate_values("C66769", ["MILD", "Mod"])
    assert not bad["ok"] and bad["invalid"] == ["Mod"]
    with pytest.raises(CTError):
        ct.validate_values("C00000", ["x"])


def test_ct_rejects_non_ct_file(tmp_path: Path) -> None:
    p = tmp_path / "x.txt"
    p.write_text("a\tb\n1\t2\n")
    with pytest.raises(CTError):
        parse_package(p)
    e = tmp_path / "e.txt"
    e.write_text("")
    with pytest.raises(CTError):
        parse_package(e)


def test_ct_cache_install_and_load(tmp_path: Path) -> None:
    s = load_settings(env={}, overrides={"cache_dir": str(tmp_path)})
    with pytest.raises(CTError, match="not cached"):
        load_cached(s)
    install_package(s, CT_FILE, "2025-09-26")
    install_package(s, CT_FILE, "2025-12-19")
    assert list_cached_versions(s) == ["2025-09-26", "2025-12-19"]
    assert load_cached(s).version == "2025-12-19"
    assert load_cached(s, "2025-09-26").version == "2025-09-26"
    with pytest.raises(CTError):
        load_cached(s, "1999-01-01")


def test_ct_sync_with_mock_transport(tmp_path: Path) -> None:
    import httpx

    s = load_settings(env={}, overrides={"cache_dir": str(tmp_path), "network": {"retries": 1}})
    body = CT_FILE.read_bytes()

    def handler(req: httpx.Request) -> httpx.Response:
        if "Archive" in str(req.url):
            return httpx.Response(200, content=body)
        return httpx.Response(
            200, content=body, headers={"last-modified": "Fri, 26 Sep 2025 00:00:00 GMT"}
        )

    client = httpx.Client(transport=httpx.MockTransport(handler))
    dest = sync(s, None, client)
    assert dest.name == "2025-09-26"
    assert sync(s, "2025-03-28", client).name == "2025-03-28"
    bad = httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(404)))
    with pytest.raises(CTError):
        sync(s, None, bad)
    junk = httpx.Client(
        transport=httpx.MockTransport(lambda r: httpx.Response(200, content=b"x\ty\n"))
    )
    with pytest.raises(CTError):
        sync(s, None, junk)


def test_ct_cli(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("PHARMASKILLS_CACHE_DIR", str(tmp_path))
    miss = runner.invoke(app, ["ct", "lookup", "MILD"])
    assert miss.exit_code == 1 and "not cached" in miss.stdout
    install_package(load_settings(), CT_FILE, "2025-09-26")
    res = runner.invoke(app, ["ct", "lookup", "10^3/uL", "--codelist", "UNIT", "--json"])
    assert res.exit_code == 0 and json.loads(res.stdout)["data"]["hits"][0]["match"] == "synonym"
    assert runner.invoke(app, ["ct", "lookup", "zzz"]).exit_code == 2
    cl = runner.invoke(app, ["ct", "codelist", "C66769", "--json"])
    assert cl.exit_code == 0 and json.loads(cl.stdout)["data"]["name"].startswith("Severity")
    assert runner.invoke(app, ["ct", "codelist", "C1"]).exit_code == 2
    ok = runner.invoke(app, ["ct", "validate-values", "C66769", "MILD", "SEVERE"])
    assert ok.exit_code == 0
    report = tmp_path / "r.json"
    bad = runner.invoke(app, ["ct", "validate-values", "C66769", "Mod", "--report", str(report)])
    assert bad.exit_code == 2 and json.loads(report.read_text())["invalid"] == ["Mod"]
    csv = tmp_path / "v.csv"
    csv.write_text("SEV\nMILD\nMod\n")
    f = runner.invoke(
        app, ["ct", "validate-values", "C66769", "--file", str(csv), "--column", "SEV"]
    )
    assert f.exit_code == 2
    nocol = runner.invoke(app, ["ct", "validate-values", "C66769", "--file", str(csv)])
    assert nocol.exit_code == 1
