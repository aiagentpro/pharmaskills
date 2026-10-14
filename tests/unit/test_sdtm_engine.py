"""E2: every mapping DSL operation, with happy, edge and error cases."""

from __future__ import annotations

from typing import Any

import polars as pl
import pytest

from pharmaskills.ct import parse_package
from pharmaskills.sdtm.engine import Engine
from pharmaskills.sdtm.order import OrderError, order_variables
from pharmaskills.sdtm.spec import DomainSpec, Spec, StudyConfig, VarSpec

from .test_sdtm_primitives import CT_FILE

STUDY = StudyConfig.model_validate(
    {
        "studyid": "S1",
        "epochs": [
            {"name": "SCREENING", "end_day": -1},
            {"name": "TREATMENT", "start_day": 1, "end_day": 84},
            {"name": "FOLLOW-UP", "start_day": 85},
        ],
        "trial_summary": [
            {"tsparmcd": "TITLE", "tsparm": "Trial Title", "tsval": "T"},
            {"tsparmcd": "NARMS", "tsparm": "Planned Number of Arms", "tsval": "2"},
        ],
    }
)


def raw_frame(**cols: list[Any]) -> pl.DataFrame:
    return pl.DataFrame({k: [None if v is None else str(v) for v in vs] for k, vs in cols.items()})


def v(op: str, **kw: Any) -> dict[str, Any]:
    return {"op": op, **kw}


def run(
    domains: dict[str, dict[str, Any]],
    raw: dict[str, pl.DataFrame],
    ct: bool = False,
) -> tuple[Any, Engine]:
    spec = Spec.model_validate({"studyid": "S1", "domains": domains})
    eng = Engine(spec, STUDY, raw, parse_package(CT_FILE, "f") if ct else None)
    return eng.build(), eng


def dm_domain() -> dict[str, Any]:
    return {
        "source": "dm",
        "variables": {
            "STUDYID": v("constant", value="S1"),
            "DOMAIN": v("constant", value="DM"),
            "USUBJID": v("concat", src=["STUDYID", "SITE", "SUBJ"], sep="-"),
            "SUBJID": v("direct", src="SUBJ"),
            "SITEID": v("direct", src="SITE"),
            "RFSTDTC": v("iso8601", src=["FIRSTDOSE"], formats=["%d-%b-%Y"]),
            "SEX": v("ct_map", src="SEX", codelist="C66731", values={"Male": "M", "F": "F"}),
        },
    }


DM_RAW = raw_frame(
    SITE=["1", "1", "2"],
    SUBJ=["001", "002", "001"],
    FIRSTDOSE=["10-JAN-2025", "UN-FEB-2025", None],
    SEX=["Male", "f", "Unknown"],
)


def test_constant_concat_direct_and_ct_map_with_unmapped_value() -> None:
    res, _ = run({"DM": dm_domain()}, {"dm": DM_RAW}, ct=True)
    dm = res.datasets["DM"].df
    assert dm["USUBJID"].to_list() == ["S1-1-001", "S1-1-002", "S1-2-001"]
    assert dm["DOMAIN"].unique().to_list() == ["DM"]
    assert dm["SEX"].to_list() == ["M", "F", None]  # case-insensitive match; unmapped is null
    errs = [i for i in res.issues if i.code == "B001"]
    assert len(errs) == 1 and "Unknown" in errs[0].message and errs[0].severity == "error"
    assert not res.ok


def test_iso8601_keeps_partial_dates_and_reports_unparsable() -> None:
    dom = dm_domain()
    raw = DM_RAW.with_columns(pl.Series("FIRSTDOSE", ["10-JAN-2025", "UN-FEB-2025", "31-FEB-2025"]))
    res, _ = run({"DM": dom}, {"dm": raw})
    assert res.datasets["DM"].df["RFSTDTC"].to_list() == ["2025-01-10", "2025-02", None]
    warn = [i for i in res.issues if i.code == "B003"]
    assert warn and warn[0].severity == "warning"


def test_iso8601_with_time_column() -> None:
    raw = raw_frame(D=["2025-01-02", "2025-01-03", "2025-01"], T=["14:30", None, "10:00"])
    dom = {
        "source": "ae",
        "variables": {
            "STUDYID": v("constant", value="S1"),
            "AESTDTC": v("iso8601", src=["D", "T"], formats=["%Y-%m-%d"]),
        },
    }
    res, _ = run({"AE": dom}, {"ae": raw})
    assert res.datasets["AE"].df["AESTDTC"].to_list() == [
        "2025-01-02T14:30",
        "2025-01-03",
        "2025-01",
    ]


def test_seq_study_day_epoch_and_dm_reference() -> None:
    ae_raw = raw_frame(
        SITE=["1", "1", "1", "2"],
        SUBJ=["001", "001", "002", "001"],
        TERM=["B term", "A term", "X", "Y"],
        START=["12-JAN-2025", "05-JAN-2025", "13-FEB-2025", "01-JAN-2025"],
    )
    ae = {
        "source": "ae",
        "variables": {
            "STUDYID": v("constant", value="S1"),
            "DOMAIN": v("constant", value="AE"),
            "USUBJID": v("concat", src=["STUDYID", "SITE", "SUBJ"], sep="-"),
            "AETERM": v("direct", src="TERM"),
            "AESTDTC": v("iso8601", src=["START"], formats=["%d-%b-%Y"]),
            "AESEQ": v("seq", by=["USUBJID"], sort=["AESTDTC", "AETERM"]),
            "AESTDY": v("study_day", dtc="AESTDTC"),
            "EPOCH": v("epoch", dtc="AESTDTC"),
        },
    }
    dm_raw = DM_RAW.with_columns(pl.Series("FIRSTDOSE", ["10-JAN-2025", "01-FEB-2025", None]))
    res, _ = run({"AE": ae, "DM": dm_domain()}, {"dm": dm_raw, "ae": ae_raw})
    out = res.datasets["AE"].df
    assert out["USUBJID"].to_list() == ["S1-1-001", "S1-1-001", "S1-1-002", "S1-2-001"]
    assert out["AESEQ"].to_list() == [1, 2, 1, 1]
    assert out["AETERM"].to_list() == ["A term", "B term", "X", "Y"]
    # subject 001 first dose 10 Jan: 5 Jan is day -5 (no day 0), 12 Jan is day 3
    assert out["AESTDY"].to_list() == [-5, 3, 13, None]
    assert out["EPOCH"].to_list() == ["SCREENING", "TREATMENT", "TREATMENT", None]
    assert any(i.code == "B012" for i in res.issues)  # subject without RFSTDTC


def test_seq_without_by_numbers_whole_domain() -> None:
    ts = {
        "source": "study.trial_summary",
        "variables": {
            "STUDYID": v("constant", value="S1"),
            "DOMAIN": v("constant", value="TS"),
            "TSSEQ": v("seq", by=[], sort=[]),
            "TSPARMCD": v("direct", src="TSPARMCD"),
            "TSVAL": v("direct", src="TSVAL"),
        },
    }
    res, _ = run({"TS": ts}, {})
    df = res.datasets["TS"].df
    assert df["TSSEQ"].to_list() == [1, 2] and df["TSPARMCD"].to_list() == ["TITLE", "NARMS"]


def test_lookup_aggregates_dates_and_reports_misses() -> None:
    ex = raw_frame(
        SITE=["1", "1", "1", "2"],
        SUBJ=["001", "001", "002", "001"],
        START=["15-JAN-2025", "10-JAN-2025", "01-FEB-2025", "03-MAR-2025"],
        END=["20-JAN-2025", "14-JAN-2025", "10-FEB-2025", "09-MAR-2025"],
    )
    dom = dm_domain()
    dom["variables"]["RFSTDTC"] = v(
        "lookup",
        **{"from": "ex.START"},
        on={"SITE": "SITE", "SUBJ": "SUBJ"},
        agg="min",
        formats=["%d-%b-%Y"],
    )
    dom["variables"]["RFENDTC"] = v(
        "lookup",
        **{"from": "ex.END"},
        on={"SITE": "SITE", "SUBJ": "SUBJ"},
        agg="max",
        formats=["%d-%b-%Y"],
    )
    dm = raw_frame(
        SITE=["1", "1", "2", "3"],
        SUBJ=["001", "002", "001", "009"],
        SEX=["M", "F", "M", "F"],
        FIRSTDOSE=[None] * 4,
    )
    res, _ = run({"DM": dom}, {"dm": dm, "ex": ex})
    df = res.datasets["DM"].df
    assert df["RFSTDTC"].to_list() == ["2025-01-10", "2025-02-01", "2025-03-03", None]
    assert df["RFENDTC"].to_list() == ["2025-01-20", "2025-02-10", "2025-03-09", None]
    assert any(i.code == "B005" for i in res.issues)


def test_lookup_case_insensitive_dictionary_and_ambiguity() -> None:
    d = raw_frame(
        VERBATIM=["Headache", "headache", "Cough"], PT=["Headache", "Cephalalgia", "Cough"]
    )
    ae = raw_frame(SITE=["1"] * 3, SUBJ=["1", "2", "3"], T=["HEADACHE", "cough", "unknown"])
    dom = {
        "source": "ae",
        "variables": {
            "AETERM": v("direct", src="T"),
            "AEDECOD": v("lookup", **{"from": "d.PT"}, on={"AETERM": "VERBATIM"}),
        },
    }
    res, _ = run({"AE": dom}, {"ae": ae, "d": d})
    assert res.datasets["AE"].df["AEDECOD"].to_list() == ["Headache", "Cough", None]
    assert any(i.code == "B006" for i in res.issues)  # two different PTs for one verbatim


def test_transpose_wide_to_long_with_unit_conversion_and_baseline_flag() -> None:
    dm_raw = raw_frame(SITE=["1"], SUBJ=["001"], FIRSTDOSE=["10-JAN-2025"], SEX=["M"])
    vs = raw_frame(
        SITE=["1", "1", "1"],
        SUBJ=["001", "001", "001"],
        VISIT=["Screening", "Baseline", "Week 2"],
        DATE=["01-JAN-2025", "10-JAN-2025", "24-JAN-2025"],
        SYSBP=["120", "130", "125"],
        WEIGHT=["154", None, "150"],
    )
    dom = {
        "source": "vs",
        "transpose": {
            "id": ["SITE", "SUBJ", "VISIT", "DATE"],
            "columns": {
                "SYSBP": {"VSTESTCD": "SYSBP", "VSORRESU": "mmHg"},
                "WEIGHT": {"VSTESTCD": "WEIGHT", "VSORRESU": "LB"},
            },
        },
        "variables": {
            "STUDYID": v("constant", value="S1"),
            "DOMAIN": v("constant", value="VS"),
            "USUBJID": v("concat", src=["STUDYID", "SITE", "SUBJ"], sep="-"),
            "VSTESTCD": v("direct", src="VSTESTCD"),
            "VSORRES": v("direct", src="_VALUE"),
            "VSORRESU": v("direct", src="VSORRESU"),
            "VSSTRESN": v("unit_convert", test="VSTESTCD", src="_VALUE", unit="VSORRESU"),
            "VSSTRESU": v(
                "unit_convert", test="VSTESTCD", src="_VALUE", unit="VSORRESU", output="unit"
            ),
            "VSDTC": v("iso8601", src=["DATE"], formats=["%d-%b-%Y"]),
            "VSSEQ": v("seq", by=["USUBJID"], sort=["VSDTC", "VSTESTCD"]),
            "VSLOBXFL": v("baseline_flag", dtc="VSDTC", result="VSORRES", by=["VSTESTCD"]),
        },
    }
    res, _ = run({"DM": dm_domain(), "VS": dom}, {"dm": dm_raw, "vs": vs})
    df = res.datasets["VS"].df
    assert df.height == 5  # null WEIGHT at baseline is not a record
    rows = {(r["VSTESTCD"], r["VSDTC"]): r for r in df.iter_rows(named=True)}
    assert rows[("WEIGHT", "2025-01-01")]["VSSTRESN"] == pytest.approx(69.8532, abs=1e-3)
    assert rows[("WEIGHT", "2025-01-01")]["VSSTRESU"] == "kg"
    # last observation on or before first dose (10 Jan): baseline SYSBP, screening WEIGHT
    flagged = {(k[0], k[1]) for k, r in rows.items() if r["VSLOBXFL"] == "Y"}
    assert flagged == {("SYSBP", "2025-01-10"), ("WEIGHT", "2025-01-01")}
    assert df["VSSEQ"].to_list() == [1, 2, 3, 4, 5]


def test_unit_convert_unknown_unit_is_an_error_and_non_numeric_is_null() -> None:
    lb = raw_frame(
        T=["GLUC", "GLUC", "ALT"], R=["100", "<5", "30"], U=["mg/dL", "mg/dL", "furlong"]
    )
    dom = {
        "source": "lb",
        "variables": {
            "LBTESTCD": v("direct", src="T"),
            "LBORRESU": v("direct", src="U"),
            "LBSTRESN": v("unit_convert", test="LBTESTCD", src="R", unit="LBORRESU"),
        },
    }
    res, _ = run({"LB": dom}, {"lb": lb})
    assert res.datasets["LB"].df["LBSTRESN"].to_list() == [pytest.approx(5.55062), None, None]
    assert [i.code for i in res.errors] == ["B007"]


def test_expr_dedupe_filter_and_supp() -> None:
    ae = raw_frame(
        SITE=["1", "1", "1"],
        SUBJ=["1", "1", "2"],
        ID=["A", "A", "B"],
        TERM=["x", "x", "y"],
        OTHER=["see note", "see note", None],
        KEEP=["Y", "Y", "N"],
    )
    dom = {
        "source": "ae",
        "distinct": ["SITE", "SUBJ", "ID"],
        "row_filter": 'KEEP == "Y"',
        "variables": {
            "STUDYID": v("constant", value="S1"),
            "DOMAIN": v("constant", value="AE"),
            "USUBJID": v("concat", src=["STUDYID", "SITE", "SUBJ"], sep="-"),
            "AETERM": v("expr", value="upper(TERM)"),
            "AESEQ": v("seq", by=["USUBJID"], sort=["AETERM"]),
        },
        "supp": [v("supp", qnam="AEOTHSP", qlabel="Other Specify", src="OTHER")],
    }
    res, _ = run({"AE": dom}, {"ae": ae})
    assert res.datasets["AE"].df["AETERM"].to_list() == ["X"]
    supp = res.datasets["SUPPAE"].df
    assert supp.row(0, named=True) == {
        "STUDYID": "S1",
        "RDOMAIN": "AE",
        "USUBJID": "S1-1-1",
        "IDVAR": "AESEQ",
        "IDVARVAL": "1",
        "QNAM": "AEOTHSP",
        "QLABEL": "Other Specify",
        "QVAL": "see note",
        "QORIG": "CRF",
        "QEVAL": "",
    }
    assert supp.height == 1


def test_helper_variables_are_dropped_and_nonstandard_variables_flagged() -> None:
    dom = dm_domain()
    dom["variables"]["_TMP"] = v("direct", src="SUBJ")
    dom["variables"]["NOTSDTM"] = v("direct", src="SUBJ")
    res, _ = run({"DM": dom}, {"dm": DM_RAW})
    assert "_TMP" not in res.datasets["DM"].df.columns
    assert "NOTSDTM" not in res.datasets["DM"].df.columns
    assert any(i.code == "B013" and i.variable == "NOTSDTM" for i in res.issues)


def test_raw_column_and_derived_variable_with_same_name() -> None:
    """VISIT is both a raw column and a target; src means the raw column, dtc the derived."""
    vs = raw_frame(SITE=["1"], SUBJ=["1"], VISIT=["V1"], D=["2025-01-01"], R=["5"], T=["SYSBP"])
    dom = {
        "source": "vs",
        "variables": {
            "STUDYID": v("constant", value="S1"),
            "VISITNUM": v("ct_map", src="VISIT", values={"V1": 1}),
            "VISIT": v("ct_map", src="VISIT", values={"V1": "SCREENING"}),
        },
    }
    res, _ = run({"VS": dom}, {"vs": vs})
    row = res.datasets["VS"].df.row(0, named=True)
    assert row["VISITNUM"] == 1.0 and row["VISIT"] == "SCREENING"


def test_circular_dependency_and_unknown_source_are_build_errors() -> None:
    dom = {
        "source": "dm",
        "variables": {
            "A": v("expr", value="v_B"),
            "B": v("expr", value="v_A"),
        },
    }
    res, _ = run({"DM": dom}, {"dm": DM_RAW})
    assert any("circular" in i.message for i in res.errors)
    res2, _ = run({"DM": {"source": "missing", "variables": {}}}, {"dm": DM_RAW})
    assert any(i.code == "B000" for i in res2.issues)
    res3, _ = run(
        {"DM": {"source": "dm", "variables": {"SUBJID": v("direct", src="NOPE")}}}, {"dm": DM_RAW}
    )
    assert any("NOPE" in i.message for i in res3.errors)


def test_order_variables_resolves_dependencies_not_author_order() -> None:
    dom = DomainSpec.model_validate(
        {
            "source": "ae",
            "variables": {
                "AESEQ": v("seq", by=["USUBJID"], sort=["AESTDTC"]),
                "AESTDY": v("study_day", dtc="AESTDTC"),
                "AESTDTC": v("iso8601", src=["S"], formats=["%Y-%m-%d"]),
                "USUBJID": v("concat", src=["STUDYID", "SUBJ"], sep="-"),
                "STUDYID": v("constant", value="S1"),
            },
        }
    )
    order = order_variables("AE", dom, {"S", "SUBJ"})
    assert order.index("USUBJID") < order.index("AESEQ")
    assert order.index("AESTDTC") < order.index("AESEQ") < len(order)
    assert order.index("STUDYID") < order.index("USUBJID")
    cyc = DomainSpec.model_validate(
        {"source": "x", "variables": {"A": v("expr", value="v_B"), "B": v("expr", value="v_A")}}
    )
    with pytest.raises(OrderError):
        order_variables("X", cyc)


def test_unknown_operation_and_supp_outside_list() -> None:
    with pytest.raises(Exception):  # noqa: B017 - pydantic or build error, both acceptable
        VarSpec.model_validate({"op": "direct", "bogus": 1})
    dom = {"source": "dm", "variables": {"SUBJID": v("supp", qnam="X", src="SUBJ")}}
    res, _ = run({"DM": dom}, {"dm": DM_RAW})
    assert any(i.code == "B000" for i in res.issues)
