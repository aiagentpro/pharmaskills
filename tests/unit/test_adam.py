"""ADaM v1 tool: derivations checked against values computed independently from raw SDTM."""

from __future__ import annotations

import json
import subprocess
import sys
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import polars as pl
import pyreadstat
import pytest
import yaml
from typer.testing import CliRunner

from pharmaskills.adam import build as adam_build
from pharmaskills.adam import derive, testing
from pharmaskills.adam.spec import AdamSpec, SpecError, dump_spec, load_spec
from pharmaskills.cli_adam import app
from pharmaskills.sdtm.xpt import write_xpt

ROOT = Path(__file__).resolve().parents[2]
STUDY = ROOT / "synthetic" / "studies" / "PSK-001"
runner = CliRunner()

SPEC: dict[str, Any] = {
    "study": "PSK-001",
    "arms": {"PBO": {"trt": "Placebo", "n": 1}, "ACT": {"trt": "Active 10 mg", "n": 2}},
    "age_bands": [
        {"label": "<45", "n": 1, "high": 44},
        {"label": "45-64", "n": 2, "low": 45, "high": 64},
        {"label": ">=65", "n": 3, "low": 65},
    ],
}


@pytest.fixture
def spec_file(tmp_path: Path) -> Path:
    p = tmp_path / "adam_spec.yaml"
    p.write_text(yaml.safe_dump(SPEC))
    return p


def _raw(name: str) -> list[dict[str, Any]]:
    """Read gold SDTM straight from the XPT, with no pharmaskills code involved."""
    df, _ = pyreadstat.read_xport(str(STUDY / "gold" / "sdtm" / f"{name}.xpt"))
    recs = df.to_dict("records")
    return [{k: (None if v == "" or v != v else v) for k, v in r.items()} for r in recs]


def _d(text: str | None) -> date | None:
    return date.fromisoformat(text) if text and len(text) == 10 else None


# ----------------------------------------------------------------- gold-study derivations
@pytest.fixture(scope="module")
def built(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Any]:
    out = tmp_path_factory.mktemp("adam")
    spec_path = out / "spec.yaml"
    spec_path.write_text(yaml.safe_dump(SPEC))
    spec = load_spec(spec_path)
    frames = adam_build.load_sdtm(STUDY)
    data = adam_build.derive_all(frames, spec)
    report = adam_build.write_outputs(data, out / "o", spec, frames)
    return {"data": data, "out": out / "o", "spec": spec, "report": report}


def test_adsl_one_row_per_subject(built: dict[str, Any]) -> None:
    adsl = built["data"]["ADSL"]
    dm_ids = sorted(r["USUBJID"] for r in _raw("dm"))
    assert sorted(adsl["USUBJID"].to_list()) == dm_ids
    assert adsl["USUBJID"].n_unique() == adsl.height == 138


def test_saffl_derived_from_exposure_independent(built: dict[str, Any]) -> None:
    exposed = {r["USUBJID"] for r in _raw("ex") if r["EXSTDTC"] and r["EXDOSE"] is not None}
    adsl = built["data"]["ADSL"]
    for u, f in zip(adsl["USUBJID"].to_list(), adsl["SAFFL"].to_list(), strict=True):
        assert f == ("Y" if u in exposed else "N"), u
    assert adsl.filter(pl.col("SAFFL") == "Y").height == len(exposed) == 120


def test_treatment_dates_and_arms_independent(built: dict[str, Any]) -> None:
    ex: dict[str, list[dict[str, Any]]] = {}
    for r in _raw("ex"):
        ex.setdefault(r["USUBJID"], []).append(r)
    dm = {r["USUBJID"]: r for r in _raw("dm")}
    for row in built["data"]["ADSL"].iter_rows(named=True):
        recs = ex.get(row["USUBJID"], [])
        if recs:
            assert row["TRTSDT"] == min(_d(r["EXSTDTC"]) for r in recs)
            assert row["TRTEDT"] == max(_d(r["EXENDTC"]) for r in recs)
            assert row["TRTDURD"] == (row["TRTEDT"] - row["TRTSDT"]).days + 1
            want = {"PBO": "Placebo", "ACT": "Active 10 mg"}[dm[row["USUBJID"]]["ACTARMCD"]]
            assert row["TRT01A"] == want
        else:
            assert row["TRTSDT"] is None and row["TRT01A"] is None
    assert built["data"]["ADSL"].filter(pl.col("ITTFL") == "Y").height == 120


def test_trtemfl_correct_for_gold_cases(built: dict[str, Any]) -> None:
    """TRTEMFL recomputed from raw AE and EX records with an independent routine."""
    first: dict[str, date] = {}
    last: dict[str, date] = {}
    for r in _raw("ex"):
        if r["EXSTDTC"] and r["EXDOSE"] is not None:
            u = r["USUBJID"]
            first[u] = min(first.get(u, date.max), _d(r["EXSTDTC"]))  # type: ignore[type-var]
            last[u] = max(last.get(u, date.min), _d(r["EXENDTC"]))  # type: ignore[type-var]
    expect: dict[tuple[str, int], str | None] = {}
    for a in _raw("ae"):
        u, key = a["USUBJID"], (a["USUBJID"], int(a["AESEQ"]))
        s = a["AESTDTC"]
        if u not in first:
            expect[key] = None
        elif s is None:
            expect[key] = "Y"
        else:
            parts = s.split("-")
            sd = date(int(parts[0]), int(parts[1]), int(parts[2]) if len(parts) > 2 else 1)
            if len(parts) == 2 and sd.replace(day=1) <= first[u] < (
                date(sd.year + (sd.month == 12), sd.month % 12 + 1, 1)
            ):
                sd = first[u]  # partial month containing first dose: cannot rule out
            expect[key] = "Y" if first[u] <= sd <= last[u] + timedelta(days=30) else None
    adae = built["data"]["ADAE"]
    got = {
        (u, int(s)): f
        for u, s, f in zip(
            adae["USUBJID"].to_list(),
            adae["AESEQ"].to_list(),
            adae["TRTEMFL"].to_list(),
            strict=True,
        )
    }
    assert got == expect
    assert sum(1 for v in expect.values() if v == "Y") == 161
    # pre-treatment events exist in the gold study, so the flag really discriminates
    assert any(v is None for v in expect.values())


def test_adae_dates_partial_flags_and_duration(built: dict[str, Any]) -> None:
    adae = built["data"]["ADAE"]
    assert adae.height == len(_raw("ae"))
    partial = adae.filter(pl.col("ASTDTF").is_not_null())
    assert partial.height == 6 and set(partial["ASTDTF"].to_list()) == {"D"}
    assert adae.filter(pl.col("ASTDT").is_null()).height == 2
    done = adae.filter(pl.col("ASTDT").is_not_null() & pl.col("AENDT").is_not_null())
    for r in done.iter_rows(named=True):
        assert r["ADURN"] == (r["AENDT"] - r["ASTDT"]).days + 1
    assert set(adae["AESEVN"].drop_nulls().to_list()) == {1, 2, 3}
    first = adae.filter(pl.col("AOCCFL") == "Y")
    assert first["USUBJID"].n_unique() == first.height
    assert first.height == adae.filter(pl.col("TRTEMFL") == "Y")["USUBJID"].n_unique()


def test_outputs_exist_and_roundtrip(built: dict[str, Any]) -> None:
    out: Path = built["out"]
    for name in (
        "adsl.xpt",
        "adae.xpt",
        "adsl.json",
        "adae.json",
        "adam_spec.xlsx",
        "adsl.py",
        "adae.py",
        "adam_build_report.json",
    ):
        assert (out / name).stat().st_size > 0, name
    df, meta = pyreadstat.read_xport(str(out / "adsl.xpt"))
    assert len(df) == 138 and "TRTSDT" in df.columns and meta.number_columns == 25
    js = json.loads((out / "adae.json").read_text())
    assert js["records"] == 168 and js["name"] == "ADAE"


def test_deterministic_rebuild_is_byte_identical(built: dict[str, Any], tmp_path: Path) -> None:
    frames = adam_build.load_sdtm(STUDY)
    again = adam_build.write_outputs(
        adam_build.derive_all(frames, built["spec"]), tmp_path / "again", built["spec"], frames
    )
    assert again["outputs_sha256"] == built["report"]["outputs_sha256"]


def test_spec_workbook_ignores_save_time(
    built: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    import datetime as dt
    import io
    import zipfile

    import openpyxl.writer.excel as excel

    ticks = iter(range(10_000))

    class FakeDatetime(dt.datetime):
        @classmethod
        def now(cls, tz: dt.tzinfo | None = None) -> dt.datetime:  # type: ignore[override]
            base = dt.datetime(2030, 1, 1, 9, 0, 0, tzinfo=tz)
            return base + dt.timedelta(seconds=7 * next(ticks))

    monkeypatch.setattr(excel.datetime, "datetime", FakeDatetime)
    first = adam_build.spec_workbook_bytes(built["spec"])
    second = adam_build.spec_workbook_bytes(built["spec"])
    assert first == second
    core = zipfile.ZipFile(io.BytesIO(first)).read("docProps/core.xml").decode()
    assert "2030" not in core and "2025-10-01T00:00:00Z" in core


def test_emitted_program_reproduces_outputs(built: dict[str, Any], tmp_path: Path) -> None:
    spec_path = tmp_path / "s.yaml"
    spec_path.write_text(dump_spec(built["spec"]))
    out = tmp_path / "prog"
    done = subprocess.run(
        [
            sys.executable,
            str(built["out"] / "adsl.py"),
            str(STUDY / "gold" / "sdtm"),
            str(spec_path),
            str(out),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert done.returncode == 0, done.stderr
    assert (out / "adsl.xpt").read_bytes() == (built["out"] / "adsl.xpt").read_bytes()


# ----------------------------------------------------------------- unit level edge cases
def _spec(**kw: Any) -> AdamSpec:
    return AdamSpec.model_validate({**SPEC, **kw})


def _dm(rows: list[tuple[str, str, int | None]]) -> pl.DataFrame:
    return pl.DataFrame(
        {
            "STUDYID": ["S"] * len(rows),
            "USUBJID": [r[0] for r in rows],
            "SUBJID": [r[0][-1] for r in rows],
            "SITEID": ["1"] * len(rows),
            "AGE": [r[2] for r in rows],
            "AGEU": ["YEARS"] * len(rows),
            "SEX": ["F"] * len(rows),
            "RACE": ["WHITE"] * len(rows),
            "ETHNIC": ["N"] * len(rows),
            "COUNTRY": ["USA"] * len(rows),
            "ARM": [r[1] for r in rows],
            "ARMCD": [r[1] for r in rows],
            "ACTARM": [r[1] for r in rows],
            "ACTARMCD": [r[1] for r in rows],
        },
        schema_overrides={"AGE": pl.Int64},
    )


def _ex(rows: list[tuple[str, str | None, str | None, float | None]]) -> pl.DataFrame:
    return pl.DataFrame(
        {
            "USUBJID": [r[0] for r in rows],
            "EXSTDTC": [r[1] for r in rows],
            "EXENDTC": [r[2] for r in rows],
            "EXDOSE": [r[3] for r in rows],
        },
        schema_overrides={"EXDOSE": pl.Float64, "EXSTDTC": pl.Utf8, "EXENDTC": pl.Utf8},
    )


def _ae(rows: list[tuple[str, int, str | None, str | None, str | None]]) -> pl.DataFrame:
    return pl.DataFrame(
        {
            "STUDYID": ["S"] * len(rows),
            "USUBJID": [r[0] for r in rows],
            "AESEQ": [r[1] for r in rows],
            "AETERM": ["x"] * len(rows),
            "AEDECOD": ["X"] * len(rows),
            "AEBODSYS": ["B"] * len(rows),
            "AESEV": [r[4] for r in rows],
            "AESER": ["N"] * len(rows),
            "AEREL": ["NOT RELATED"] * len(rows),
            "AESTDTC": [r[2] for r in rows],
            "AEENDTC": [r[3] for r in rows],
        },
        schema_overrides={"AESTDTC": pl.Utf8, "AEENDTC": pl.Utf8, "AESEV": pl.Utf8},
    )


def test_impute_date_variants() -> None:
    assert derive.impute_date("2025-03-05", "earliest") == (date(2025, 3, 5), None)
    assert derive.impute_date("2025-02", "earliest") == (date(2025, 2, 1), "D")
    assert derive.impute_date("2024-02", "latest") == (date(2024, 2, 29), "D")
    assert derive.impute_date("2025", "earliest") == (date(2025, 1, 1), "M")
    assert derive.impute_date("2025", "latest") == (date(2025, 12, 31), "M")
    assert derive.impute_date("2025-03-05T10:00", "earliest")[0] == date(2025, 3, 5)
    assert derive.impute_date("2025-13-40", "earliest") == (None, None)
    assert derive.impute_date("garbage", "earliest") == (None, None)
    assert derive.impute_date(None, "earliest") == (None, None)
    assert derive.impute_date("", "earliest") == (None, None)


def test_followup_window_boundary_is_configurable() -> None:
    dm = _dm([("S-1", "ACT", 50)])
    ex = _ex([("S-1", "2025-01-01", "2025-01-10", 10.0)])
    ae = _ae(
        [
            ("S-1", 1, "2024-12-31", None, "MILD"),  # before first dose
            ("S-1", 2, "2025-01-01", None, "MILD"),  # on first dose day
            ("S-1", 3, "2025-02-09", None, "MILD"),  # last day, 30 days after TRTEDT
            ("S-1", 4, "2025-02-10", None, "MILD"),  # one day later
        ]
    )
    for follow, want in ((30, [None, "Y", "Y", None]), (0, [None, "Y", None, None])):
        spec = _spec(ae={"followup_days": follow})
        adsl = derive.derive_adsl(dm, ex, spec)
        assert derive.derive_adae(ae, adsl, spec)["TRTEMFL"].to_list() == want


def test_partial_start_missing_start_and_untreated() -> None:
    dm = _dm([("S-1", "ACT", 70), ("S-2", "SCRNFAIL", None)])
    ex = _ex([("S-1", "2025-03-15", "2025-04-15", 10.0)])
    ae = _ae(
        [
            ("S-1", 1, "2025-03", None, "SEVERE"),  # earliest imputation: 03-01 is pre-dose
            ("S-1", 2, None, None, "MODERATE"),  # missing start
            ("S-2", 1, "2025-03-20", None, "MILD"),  # never treated
        ]
    )
    spec = _spec(ae={"partial_start": "earliest"})
    adsl = derive.derive_adsl(dm, ex, spec)
    adae = derive.derive_adae(ae, adsl, spec)
    assert adae["TRTEMFL"].to_list() == [None, "Y", None]
    assert adae["ASTDTF"].to_list() == ["D", None, None]
    assert adae["AESEVN"].to_list() == [3, 2, 1]
    spec2 = _spec(ae={"partial_start": "latest", "missing_start_is_emergent": False})
    adae2 = derive.derive_adae(ae, derive.derive_adsl(dm, ex, spec2), spec2)
    assert adae2["TRTEMFL"].to_list() == ["Y", None, None]
    # default conservative rule: first dose 2025-03-15 lies inside 2025-03, so it is emergent
    spec3 = _spec()
    adae3 = derive.derive_adae(ae, derive.derive_adsl(dm, ex, spec3), spec3)
    assert adae3["TRTEMFL"].to_list() == ["Y", "Y", None]
    assert adae3["ASTDT"].to_list()[0] == date(2025, 3, 15)
    assert adsl["AGEGR1"].to_list() == [">=65", None]
    assert adsl["SAFFL"].to_list() == ["Y", "N"]
    assert adsl["ITTFL"].to_list() == ["Y", "N"]
    assert adsl["TRT01P"].to_list() == ["Active 10 mg", None]


def test_placebo_zero_dose_counts_and_min_dose_threshold() -> None:
    dm = _dm([("S-1", "PBO", 30)])
    ex = _ex([("S-1", "2025-01-01", "2025-01-02", 0.0)])
    assert derive.derive_adsl(dm, ex, _spec())["SAFFL"].to_list() == ["Y"]
    strict = _spec(safety_min_dose=1.0)
    assert derive.derive_adsl(dm, ex, strict)["SAFFL"].to_list() == ["N"]


def test_ex_with_missing_dose_or_partial_start_is_not_exposure() -> None:
    dm = _dm([("S-1", "ACT", 30), ("S-2", "ACT", 30)])
    ex = _ex([("S-1", "2025-01-01", None, None), ("S-2", "2025-01", None, 10.0)])
    assert derive.derive_adsl(dm, ex, _spec())["SAFFL"].to_list() == ["N", "N"]


def test_ae_for_unknown_subject_is_dropped() -> None:
    dm = _dm([("S-1", "ACT", 30)])
    ex = _ex([("S-1", "2025-01-01", "2025-01-02", 10.0)])
    ae = _ae([("S-9", 1, "2025-01-05", None, "MILD")])
    spec = _spec()
    assert derive.derive_adae(ae, derive.derive_adsl(dm, ex, spec), spec).height == 0


# ----------------------------------------------------------------- spec
def test_spec_validation_errors(tmp_path: Path) -> None:
    with pytest.raises(SpecError, match="not found"):
        load_spec(tmp_path / "none.yaml")
    bad = tmp_path / "bad.yaml"
    bad.write_text("a: [unclosed")
    with pytest.raises(SpecError, match="cannot parse"):
        load_spec(bad)
    bad.write_text("- just\n- a list\n")
    with pytest.raises(SpecError, match="mapping"):
        load_spec(bad)
    bad.write_text("arms: {}\n")
    with pytest.raises(SpecError, match="arms"):
        load_spec(bad)
    bad.write_text("arms: {PBO: {trt: P, n: 1}}\nunknown_key: 1\n")
    with pytest.raises(SpecError, match="unknown_key"):
        load_spec(bad)
    bad.write_text("arms: {PBO: {trt: P, n: 1}}\nage_bands: [{label: a, n: 1}, {label: a, n: 2}]\n")
    with pytest.raises(SpecError, match="unique"):
        load_spec(bad)


def test_spec_roundtrip(spec_file: Path) -> None:
    spec = load_spec(spec_file)
    assert spec.ae.followup_days == 30 and spec.arms["ACT"].n == 2
    assert load_spec_from_text(dump_spec(spec), spec_file.parent).model_dump() == spec.model_dump()


def load_spec_from_text(text: str, folder: Path) -> AdamSpec:
    p = folder / "again.yaml"
    p.write_text(text)
    return load_spec(p)


# ----------------------------------------------------------------- input discovery
def test_find_sdtm_dir_variants(tmp_path: Path) -> None:
    with pytest.raises(adam_build.AdamInputError, match="not a folder"):
        adam_build.find_sdtm_dir(tmp_path / "nope")
    with pytest.raises(adam_build.AdamInputError, match="no SDTM"):
        adam_build.find_sdtm_dir(tmp_path)
    nested = tmp_path / "out" / "sdtm" / "xpt"
    nested.mkdir(parents=True)
    write_xpt(pl.DataFrame({"A": [1.0]}), nested / "dm.xpt", "DM", "x", {})
    assert adam_build.find_sdtm_dir(tmp_path) == nested
    assert adam_build.find_sdtm_dir(nested) == nested
    with pytest.raises(adam_build.AdamInputError, match="missing"):
        adam_build.load_sdtm(tmp_path)


# ----------------------------------------------------------------- testing module
def test_run_checks_detects_a_wrong_flag() -> None:
    dm = _dm([("S-1", "ACT", 50)])
    ex = _ex([("S-1", "2025-01-01", "2025-01-10", 10.0)])
    ae = _ae([("S-1", 1, "2025-01-05", None, "MILD"), ("S-1", 2, "2024-06-01", None, "MILD")])
    spec = _spec()
    data = {"ADSL": derive.derive_adsl(dm, ex, spec)}
    data["ADAE"] = derive.derive_adae(ae, data["ADSL"], spec)
    assert all(r.passed for r in testing.run_checks(data, dm, ex, ae, spec))
    tampered = data["ADAE"].with_columns(pl.lit("Y").alias("TRTEMFL"))
    bad = testing.run_checks({"ADSL": data["ADSL"], "ADAE": tampered}, dm, ex, ae, spec)
    failed = {r.name for r in bad if not r.passed}
    assert failed == {"trtemfl_matches_independent_derivation"}
    dup = pl.concat([data["ADSL"], data["ADSL"]])
    res = testing.run_checks({"ADSL": dup, "ADAE": data["ADAE"]}, dm, ex, ae, spec)
    assert "adsl_one_row_per_subject" in {r.name for r in res if not r.passed}
    flipped = data["ADSL"].with_columns(pl.lit("N").alias("SAFFL"))
    res = testing.run_checks({"ADSL": flipped, "ADAE": data["ADAE"]}, dm, ex, ae, spec)
    assert "saffl_derived_from_exposure" in {r.name for r in res if not r.passed}


def test_expected_values_pass_and_fail() -> None:
    dm = _dm([("S-1", "ACT", 50)])
    ex = _ex([("S-1", "2025-01-01", "2025-01-10", 10.0)])
    ae = _ae([("S-1", 1, "2025-01-05", "2025-01-09", "MILD")])
    spec = _spec()
    adsl = derive.derive_adsl(dm, ex, spec)
    adae = derive.derive_adae(ae, adsl, spec)
    good = {
        "adsl": {
            "subjects": {"S-1": {"SAFFL": "Y", "TRTSDT": "2025-01-01", "TRT01AN": 2}},
            "counts": {"SAFFL": {"Y": 1}},
        },
        "adae": {
            "records": [{"USUBJID": "S-1", "AESEQ": 1, "TRTEMFL": "Y", "ADURN": 5, "ASTDY": 5}],
            "counts": {"TRTEMFL": {"Y": 1}},
        },
    }
    res = testing.run_checks({"ADSL": adsl, "ADAE": adae}, dm, ex, ae, spec, good)
    assert all(r.passed for r in res), [r for r in res if not r.passed]
    bad = {
        "adsl": {
            "subjects": {"S-1": {"SAFFL": "N"}, "S-9": {"SAFFL": "Y"}},
            "counts": {"SAFFL": {"Y": 2}},
        },
        "adae": {
            "records": [
                {"USUBJID": "S-1", "AESEQ": 1, "TRTEMFL": "N"},
                {"USUBJID": "S-1", "AESEQ": 7, "TRTEMFL": "Y"},
            ],
            "counts": {"TRTEMFL": {"Y": 3}},
        },
    }
    res = testing.run_checks({"ADSL": adsl, "ADAE": adae}, dm, ex, ae, spec, bad)
    assert sum(1 for r in res if not r.passed) == 6


def test_load_expected_errors(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        testing.load_expected(tmp_path / "x.yaml")
    p = tmp_path / "x.yaml"
    p.write_text("- a\n")
    with pytest.raises(ValueError, match="mapping"):
        testing.load_expected(p)


# ----------------------------------------------------------------- CLI
def test_cli_build_and_test(tmp_path: Path, spec_file: Path) -> None:
    out = tmp_path / "o"
    res = runner.invoke(app, ["build", str(STUDY), "--spec", str(spec_file), "--out", str(out)])
    assert res.exit_code == 0, res.output
    assert "ADSL 138 subjects" in res.output
    rep = out / "adam_test.json"
    res = runner.invoke(
        app, ["test", str(STUDY), "--spec", str(spec_file), "--out", str(rep), "--json"]
    )
    assert res.exit_code == 0, res.output
    payload = json.loads(res.output)
    assert payload["data"]["passed"] is True
    assert {c["name"] for c in payload["data"]["checks"]} >= {
        "adsl_one_row_per_subject",
        "saffl_derived_from_exposure",
        "trtemfl_matches_independent_derivation",
    }


def test_cli_build_no_code_json(tmp_path: Path, spec_file: Path) -> None:
    out = tmp_path / "o"
    res = runner.invoke(
        app,
        ["build", str(STUDY), "--spec", str(spec_file), "--out", str(out), "--no-code", "--json"],
    )
    assert res.exit_code == 0
    assert not (out / "adsl.py").exists()
    assert json.loads(res.output)["data"]["records"]["ADAE"] == 168


def test_cli_errors(tmp_path: Path, spec_file: Path) -> None:
    res = runner.invoke(app, ["build", str(STUDY), "--spec", str(tmp_path / "no.yaml")])
    assert res.exit_code == 1
    res = runner.invoke(app, ["build", str(tmp_path / "nope"), "--spec", str(spec_file)])
    assert res.exit_code == 1
    res = runner.invoke(app, ["test", str(tmp_path / "nope"), "--spec", str(spec_file)])
    assert res.exit_code == 1
    res = runner.invoke(
        app,
        [
            "test",
            str(STUDY),
            "--spec",
            str(spec_file),
            "--expected",
            str(tmp_path / "e.yaml"),
            "--out",
            str(tmp_path / "r.json"),
        ],
    )
    assert res.exit_code == 1


def test_cli_test_failure_exit_2(tmp_path: Path, spec_file: Path) -> None:
    exp = tmp_path / "exp.yaml"
    exp.write_text(yaml.safe_dump({"adsl": {"subjects": {"PSK-001-101-001": {"SAFFL": "N"}}}}))
    res = runner.invoke(
        app,
        [
            "test",
            str(STUDY),
            "--spec",
            str(spec_file),
            "--expected",
            str(exp),
            "--out",
            str(tmp_path / "r.json"),
        ],
    )
    assert res.exit_code == 2
    assert "FAIL adsl_subject_PSK-001-101-001" in res.output
