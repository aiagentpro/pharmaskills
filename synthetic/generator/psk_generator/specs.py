# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""Gold mapping specs and study.yaml for the two synthetic layouts."""

from __future__ import annotations

from typing import Any

from pharmaskills.sdtm.spec import Spec
from psk_generator.core import (
    EPOCHS,
    LAB_TESTS,
    LB_ORRESU_CT,
    LBTEST_NAME,
    UNSCHEDULED,
    VISITS,
    VS_B_CODE,
    VS_TESTS,
    Params,
)

FORMATS = {
    "A": ["%d-%b-%Y", "%d.%m.%Y", "%Y-%m-%d"],
    "B": ["%m/%d/%Y", "%d%b%Y", "%Y-%m-%d"],
}


def _v(op: str, **kw: Any) -> dict[str, Any]:
    kw.setdefault("status", "approved")
    kw.setdefault("confidence", 1.0)
    return {"op": op, **kw}


def trial_summary(p: Params) -> list[dict[str, str]]:
    return [
        {"tsparmcd": "TITLE", "tsparm": "Trial Title", "tsval": p.title},
        {"tsparmcd": "SSTDTC", "tsparm": "Study Start Date", "tsval": p.start.isoformat()},
        {"tsparmcd": "STYPE", "tsparm": "Study Type", "tsval": "INTERVENTIONAL"},
        {"tsparmcd": "TPHASE", "tsparm": "Trial Phase Classification", "tsval": "PHASE II TRIAL"},
        {"tsparmcd": "TBLIND", "tsparm": "Trial Blinding Schema", "tsval": "DOUBLE BLIND"},
        {"tsparmcd": "RANDOM", "tsparm": "Trial is Randomized", "tsval": "Y"},
        {"tsparmcd": "NARMS", "tsparm": "Planned Number of Arms", "tsval": "2"},
        {"tsparmcd": "AGEMIN", "tsparm": "Planned Minimum Age of Subjects", "tsval": "P18Y"},
        {"tsparmcd": "AGEMAX", "tsparm": "Planned Maximum Age of Subjects", "tsval": "P75Y"},
        {"tsparmcd": "SEXPOP", "tsparm": "Sex of Participants", "tsval": "BOTH"},
        {
            "tsparmcd": "PLANSUB",
            "tsparm": "Planned Number of Subjects",
            "tsval": str(p.n_randomised),
        },
        {
            "tsparmcd": "INDIC",
            "tsparm": "Trial Disease/Condition Indication",
            "tsval": "Synthetic indication",
        },
        {
            "tsparmcd": "TRT",
            "tsparm": "Investigational Therapy or Treatment",
            "tsval": "STUDY DRUG X",
        },
        {
            "tsparmcd": "SPONSOR",
            "tsparm": "Clinical Study Sponsor",
            "tsval": "PharmaSkills Synthetic Sponsor",
        },
        {"tsparmcd": "ADDON", "tsparm": "Added on to Existing Treatments", "tsval": "N"},
        {"tsparmcd": "LENGTH", "tsparm": "Trial Length", "tsval": "P12W"},
    ]


def study_yaml(p: Params) -> dict[str, Any]:
    arms = [{"armcd": "PBO", "arm": "Placebo"}, {"armcd": "ACT", "arm": "Active 10 mg"}]
    visits = [
        {"name": v[0], "visitnum": v[1], "day": v[2], "window_low": -3, "window_high": 3}
        for v in VISITS
    ] + [{"name": UNSCHEDULED[0], "visitnum": UNSCHEDULED[1]}]
    return {
        "studyid": p.studyid,
        "sponsor": "PharmaSkills Synthetic Sponsor",
        "title": p.title,
        "phase": "PHASE II TRIAL",
        "raw_dir": "raw",
        "dictionaries": {
            "psk_dict_ae": "dictionaries/psk_dict_ae.csv",
            "psk_dict_cm": "dictionaries/psk_dict_cm.csv",
        },
        "arms": arms,
        "visits": visits,
        "epochs": [{"name": n, "start_day": lo, "end_day": hi} for n, lo, hi in EPOCHS],
        "trial_summary": trial_summary(p),
        "reference_start_rule": "First study treatment start date (earliest exposure record)",
        "timestamp": "2025-10-01T00:00:00",
    }


def _keys(layout: str) -> tuple[str, str, dict[str, str]]:
    site, subj = ("SITE", "SUBJ") if layout == "A" else ("SITE_NO", "PATIENT")
    return site, subj, {site: site, subj: subj}


def _common(sid: str, dom: str, site: str, subj: str) -> dict[str, Any]:
    return {
        "STUDYID": _v("constant", value=sid),
        "DOMAIN": _v("constant", value=dom),
        "USUBJID": _v("concat", src=["STUDYID", site, subj], sep="-"),
    }


def gold_spec(p: Params) -> Spec:
    L = p.layout
    site, subj, on = _keys(L)
    fm = FORMATS[L]
    sid = p.studyid
    a = L == "A"
    files = {
        "demog": "demog" if a else "dm_form",
        "consent": "consent" if a else "icf",
        "rand": "rand" if a else "randomisation",
        "ae": "ae" if a else "adverse_events",
        "cm": "cm" if a else "con_meds",
        "vs": "vs" if a else "vitals",
        "lb": "lb" if a else "labs",
        "ex": "ex" if a else "dosing",
    }
    ex_start, ex_end = ("EX_START", "EX_END") if a else ("DOSE_FROM", "DOSE_TO")
    icf_col = "ICF_DT" if a else "ICFDAT"
    rand_col, arm_col = ("RAND_DT", "ARM_NAME") if a else ("RANDDAT", "TRT_GRP")
    sex_values = {"M": "M", "F": "F", "Male": "M", "Female": "F", "1": "M", "2": "F"}
    race_values = {
        "White": "WHITE",
        "Caucasian": "WHITE",
        "WHITE": "WHITE",
        "Black": "BLACK OR AFRICAN AMERICAN",
        "African American": "BLACK OR AFRICAN AMERICAN",
        "BLACK OR AFRICAN AMERICAN": "BLACK OR AFRICAN AMERICAN",
        "Asian": "ASIAN",
        "ASIAN": "ASIAN",
        "Other": "OTHER",
        "OTHER": "OTHER",
    }
    ethnic_values = {
        "Not Hispanic or Latino": "NOT HISPANIC OR LATINO",
        "Non-Hispanic": "NOT HISPANIC OR LATINO",
        "Hispanic or Latino": "HISPANIC OR LATINO",
        "Hispanic": "HISPANIC OR LATINO",
    }
    arm_values = {"Placebo": "PBO", "Active 10 mg": "ACT"} if a else {"A": "PBO", "B": "ACT"}
    arm_names = {"PBO": "Placebo", "ACT": "Active 10 mg"}

    dm = {
        "source": files["demog"],
        "variables": {
            **_common(sid, "DM", site, subj),
            "SUBJID": _v("direct", src=subj),
            "RFSTDTC": _v(
                "lookup", **{"from": f"{files['ex']}.{ex_start}"}, on=on, agg="min", formats=fm
            ),
            "RFENDTC": _v(
                "lookup", **{"from": f"{files['ex']}.{ex_end}"}, on=on, agg="max", formats=fm
            ),
            "RFXSTDTC": _v("direct", src="RFSTDTC"),
            "RFXENDTC": _v("direct", src="RFENDTC"),
            "RFICDTC": _v(
                "lookup",
                **{"from": f"{files['consent']}.{icf_col}"},
                on=on,
                agg="first",
                formats=fm,
            ),
            "SITEID": _v("direct", src=site),
            "BRTHDTC": _v("iso8601", src=["BRTH_DT" if a else "DOB"], formats=fm),
            "AGE": _v("expr", value="floor(years_between(BRTHDTC, RFICDTC))"),
            "AGEU": _v("constant", value="YEARS"),
            "SEX": _v("ct_map", src="SEX" if a else "GENDER", codelist="C66731", values=sex_values),
            "RACE": _v("ct_map", src="RACE" if a else "RACE_TXT", values=race_values),
            "ETHNIC": _v("ct_map", src="ETHNICITY" if a else "ETHNIC_TXT", values=ethnic_values),
            "_ARM": _v("lookup", **{"from": f"{files['rand']}.{arm_col}"}, on=on),
            "_ARMCD": _v("ct_map", src="_ARM", values=arm_values),
            "ARMCD": _v("expr", value='coalesce(_ARMCD, "SCRNFAIL")'),
            "ARM": _v("ct_map", src="ARMCD", values={**arm_names, "SCRNFAIL": "Screen Failure"}),
            "ACTARMCD": _v("direct", src="ARMCD"),
            "ACTARM": _v("direct", src="ARM"),
            "COUNTRY": _v("direct", src="COUNTRY" if a else "CTRY"),
            "DMDTC": _v("direct", src="RFICDTC"),
            "DMDY": _v("study_day", dtc="DMDTC"),
            "_RANDDT": _v(
                "lookup", **{"from": f"{files['rand']}.{rand_col}"}, on=on, agg="first", formats=fm
            ),
        },
        "supp": [_v("supp", qnam="RANDDT", qlabel="Randomization Date", src="_RANDDT")],
        "omit": {
            "RFPENDTC": "end of participation is not collected on a disposition form in this study",
            "DTHDTC": "no deaths recorded in this study",
            "DTHFL": "no deaths recorded in this study",
        },
    }

    sev_values = {
        "Mild": "MILD",
        "Mod": "MODERATE",
        "Moderate": "MODERATE",
        "Severe": "SEVERE",
        "1": "MILD",
        "2": "MODERATE",
        "3": "SEVERE",
    }
    ae_vars = {
        **_common(sid, "AE", site, subj),
        "AETERM": _v("direct", src="AE_VERBATIM" if a else "AETEXT"),
        "AEDECOD": _v("lookup", **{"from": "psk_dict_ae.PT"}, on={"AETERM": "VERBATIM"}),
        "AEBODSYS": _v("lookup", **{"from": "psk_dict_ae.SOC"}, on={"AETERM": "VERBATIM"}),
        "AESEV": _v("ct_map", src="SEV" if a else "GRADE", codelist="C66769", values=sev_values),
        "AESER": _v(
            "ct_map",
            src="SERIOUS" if a else "SAE",
            codelist="C66742",
            values={"Y": "Y", "N": "N", "Yes": "Y", "No": "N"},
        ),
        "AEACN": _v(
            "ct_map",
            src="ACTION" if a else "TRT_ACTION",
            codelist="C66767",
            values={
                "None": "DOSE NOT CHANGED",
                "Dose reduced": "DOSE REDUCED",
                "Drug withdrawn": "DRUG WITHDRAWN",
            },
        ),
        "AEREL": _v(
            "ct_map",
            src="REL" if a else "CAUSALITY",
            values={
                "Related": "RELATED",
                "Not related": "NOT RELATED",
                "Possibly related": "POSSIBLY RELATED",
            },
        ),
        "AEOUT": _v(
            "ct_map",
            src="OUTCOME" if a else "RESULT",
            codelist="C66768",
            values={
                "Recovered": "RECOVERED/RESOLVED",
                "Not recovered": "NOT RECOVERED/NOT RESOLVED",
                "Recovering": "RECOVERING/RESOLVING",
            },
        ),
        "AESTDTC": _v("iso8601", src=["START_DATE"] if a else ["ONSET", "ONSET_TM"], formats=fm),
        "AEENDTC": _v("iso8601", src=["END_DATE" if a else "RESOLVED"], formats=fm),
        "AESEQ": _v("seq", by=["USUBJID"], sort=["AESTDTC", "AETERM"]),
        "AESTDY": _v("study_day", dtc="AESTDTC"),
        "AEENDY": _v("study_day", dtc="AEENDTC"),
        "EPOCH": _v("epoch", dtc="AESTDTC"),
    }
    ae = {
        "source": files["ae"],
        "distinct": [site, subj, "AE_ID" if a else "AENO"],
        "variables": ae_vars,
        "supp": [
            _v("supp", qnam="AEOTHSP", qlabel="Other Specify", src="OTHER_SPEC" if a else "SPECIFY")
        ],
    }

    cm = {
        "source": files["cm"],
        "variables": {
            **_common(sid, "CM", site, subj),
            "CMTRT": _v("direct", src="MED_NAME" if a else "DRUG"),
            "CMDECOD": _v("lookup", **{"from": "psk_dict_cm.DECOD"}, on={"CMTRT": "VERBATIM"}),
            "CMINDC": _v("direct", src="INDICATION" if a else "REASON"),
            "CMDOSE": _v("direct", src="DOSE" if a else "AMOUNT"),
            "CMDOSU": _v(
                "ct_map",
                src="DOSE_UNIT" if a else "AMOUNT_UOM",
                codelist="C71620",
                values={"mg": "mg"},
            ),
            "CMROUTE": _v(
                "ct_map",
                src="ROUTE" if a else "ADMIN_ROUTE",
                codelist="C66729",
                values={"Oral": "ORAL", "PO": "ORAL"},
            ),
            "CMSTDTC": _v("iso8601", src=["START_DATE" if a else "BEGAN"], formats=fm),
            "CMENDTC": _v("iso8601", src=["END_DATE" if a else "STOPPED"], formats=fm),
            "CMSEQ": _v("seq", by=["USUBJID"], sort=["CMSTDTC", "CMTRT"]),
            "CMSTDY": _v("study_day", dtc="CMSTDTC"),
            "CMENDY": _v("study_day", dtc="CMENDTC"),
            "EPOCH": _v("epoch", dtc="CMSTDTC"),
        },
    }

    visit_a = {v[3]: v[1] for v in VISITS} | {UNSCHEDULED[2]: UNSCHEDULED[1]}
    visit_b = {v[4]: v[1] for v in VISITS} | {UNSCHEDULED[3]: UNSCHEDULED[1]}
    visitnum = visit_a if a else visit_b
    name_a = {v[3]: v[0] for v in VISITS} | {UNSCHEDULED[2]: UNSCHEDULED[0]}
    name_b = {v[4]: v[0] for v in VISITS} | {UNSCHEDULED[3]: UNSCHEDULED[0]}
    visitname = name_a if a else name_b
    date_col_vs = "VISIT_DATE" if a else "VISDAT"
    vs_vars = {
        **_common(sid, "VS", site, subj),
        "VSTEST": _v(
            "ct_map", src="VSTESTCD", codelist="C67153", values={t[0]: t[1] for t in VS_TESTS}
        ),
        "VSSTRESN": _v(
            "unit_convert",
            test="VSTESTCD",
            src="_VALUE" if a else "VALUE",
            unit="VSORRESU",
            output="value",
        ),
        "VSSTRESU": _v(
            "unit_convert",
            test="VSTESTCD",
            src="_VALUE" if a else "VALUE",
            unit="VSORRESU",
            output="unit",
        ),
        "VSSTRESC": _v("expr", value="fmt(VSSTRESN)"),
        "VISITNUM": _v("ct_map", src="VISIT", values=visitnum),
        "VISIT": _v("ct_map", src="VISIT", values=visitname),
        "VSDTC": _v("iso8601", src=[date_col_vs], formats=fm),
        "VSSEQ": _v("seq", by=["USUBJID"], sort=["VISITNUM", "VSTESTCD"]),
        "VSLOBXFL": _v("baseline_flag", dtc="VSDTC", result="VSORRES", by=["VSTESTCD"]),
        "VSDY": _v("study_day", dtc="VSDTC"),
        "EPOCH": _v("epoch", dtc="VSDTC"),
    }
    vs: dict[str, Any]
    if a:
        vs_vars["VSTESTCD"] = _v("direct", src="VSTESTCD")
        vs_vars["VSORRES"] = _v("direct", src="_VALUE")
        vs_vars["VSORRESU"] = _v(
            "ct_map", src="VSORRESU", codelist="C66770", passthrough=True, values={}
        )
        vs = {
            "source": files["vs"],
            "transpose": {
                "id": [site, subj, "VISIT", "VISIT_DATE"],
                "columns": {t[5]: {"VSTESTCD": t[0], "VSORRESU": t[2]} for t in VS_TESTS},
            },
            "variables": vs_vars,
        }
    else:
        vs_vars["VSTESTCD"] = _v(
            "ct_map", src="TESTCODE", codelist="C66741", values={v: k for k, v in VS_B_CODE.items()}
        )
        vs_vars["VSORRES"] = _v("direct", src="VALUE")
        vs_vars["VSORRESU"] = _v(
            "ct_map",
            src="UOM",
            codelist="C66770",
            values={
                "mmHg": "mmHg",
                "bpm": "beats/min",
                "degF": "F",
                "degC": "C",
                "lb": "LB",
                "kg": "kg",
            },
        )
        vs = {"source": files["vs"], "variables": vs_vars}

    lb_vars = {
        **_common(sid, "LB", site, subj),
        "LBTEST": _v("ct_map", src="LBTESTCD", codelist="C67154", values=LBTEST_NAME),
        "LBCAT": _v("ct_map", src="LBTESTCD", values={t[0]: t[3] for t in LAB_TESTS}),
        "LBSTRESN": _v(
            "unit_convert",
            test="LBTESTCD",
            src="RESULT" if a else "_VALUE",
            unit="LBORRESU",
            output="value",
        ),
        "LBSTRESU": _v(
            "unit_convert",
            test="LBTESTCD",
            src="RESULT" if a else "_VALUE",
            unit="LBORRESU",
            output="unit",
        ),
        "LBSTRESC": _v("expr", value="fmt(LBSTRESN)"),
        "VISITNUM": _v("ct_map", src="VISIT", values=visitnum),
        "VISIT": _v("ct_map", src="VISIT", values=visitname),
        "LBDTC": _v("iso8601", src=["SAMP_DATE" if a else "COLLDAT"], formats=fm),
        "LBSEQ": _v("seq", by=["USUBJID"], sort=["VISITNUM", "LBTESTCD"]),
        "LBLOBXFL": _v("baseline_flag", dtc="LBDTC", result="LBORRES", by=["LBTESTCD"]),
        "LBDY": _v("study_day", dtc="LBDTC"),
        "EPOCH": _v("epoch", dtc="LBDTC"),
    }
    if a:
        lb_vars.update(
            {
                "LBTESTCD": _v(
                    "ct_map",
                    src="TEST_NAME",
                    codelist="C65047",
                    values={t[1]: t[0] for t in LAB_TESTS},
                ),
                "LBORRES": _v("direct", src="RESULT"),
                "LBORRESU": _v(
                    "ct_map", src="UNIT", codelist="C71620", passthrough=True, values=LB_ORRESU_CT
                ),
                "LBORNRLO": _v("direct", src="REF_LOW"),
                "LBORNRHI": _v("direct", src="REF_HIGH"),
                "LBSTNRLO": _v("unit_convert", test="LBTESTCD", src="REF_LOW", unit="LBORRESU"),
                "LBSTNRHI": _v("unit_convert", test="LBTESTCD", src="REF_HIGH", unit="LBORRESU"),
                "LBNRIND": _v(
                    "expr",
                    value="None if isnull(LBSTNRLO) or isnull(LBSTRESN) else "
                    '("LOW" if LBSTRESN < LBSTNRLO else ("HIGH" if LBSTRESN > LBSTNRHI else "NORMAL"))',
                ),
            }
        )
        lb = {"source": files["lb"], "variables": lb_vars}
    else:
        lb_vars.update(
            {
                "LBTESTCD": _v("direct", src="LBTESTCD"),
                "LBORRES": _v("direct", src="_VALUE"),
                "LBORRESU": _v(
                    "ct_map", src="LBORRESU", codelist="C71620", passthrough=True, values={}
                ),
            }
        )
        lb = {
            "source": files["lb"],
            "transpose": {
                "id": [site, subj, "VISIT", "COLLDAT"],
                "columns": {t[2]: {"LBTESTCD": t[0], "LBORRESU": t[4]} for t in LAB_TESTS},
            },
            "variables": lb_vars,
            "omit": {
                k: "reference ranges are not collected in this form layout"
                for k in ("LBORNRLO", "LBORNRHI", "LBSTNRLO", "LBSTNRHI", "LBNRIND")
            },
        }

    ex = {
        "source": files["ex"],
        "variables": {
            **_common(sid, "EX", site, subj),
            "EXTRT": _v(
                "ct_map",
                src="PRODUCT" if a else "TREATMENT",
                values={"Placebo tablet": "PLACEBO", "Study Drug X tablet": "STUDY DRUG X"},
            ),
            "EXDOSE": _v("direct", src="DOSE" if a else "AMT"),
            "EXDOSU": _v(
                "ct_map",
                src="DOSE_UNIT" if a else "AMT_UOM",
                codelist="C71620",
                values={"mg": "mg"},
            ),
            "EXDOSFRM": _v("constant", value="TABLET"),
            "EXROUTE": _v("constant", value="ORAL"),
            "EXSTDTC": _v("iso8601", src=[ex_start], formats=fm),
            "EXENDTC": _v("iso8601", src=[ex_end], formats=fm),
            "EXSEQ": _v("seq", by=["USUBJID"], sort=["EXSTDTC"]),
            "EXSTDY": _v("study_day", dtc="EXSTDTC"),
            "EXENDY": _v("study_day", dtc="EXENDTC"),
            "EPOCH": _v("epoch", dtc="EXSTDTC"),
        },
    }
    ts = {
        "source": "study.trial_summary",
        "variables": {
            "STUDYID": _v("constant", value=sid),
            "DOMAIN": _v("constant", value="TS"),
            "TSSEQ": _v("seq", by=[], sort=[]),
            "TSPARMCD": _v("direct", src="TSPARMCD"),
            "TSPARM": _v("direct", src="TSPARM"),
            "TSVAL": _v("direct", src="TSVAL"),
        },
        "omit": {
            "TSVALCD": "no coded values supplied for these parameters",
            "TSVCDREF": "no coded values supplied for these parameters",
            "TSVCDVER": "no coded values supplied for these parameters",
        },
    }
    doc = {
        "spec_version": 1,
        "studyid": sid,
        "sdtmig": "3.4",
        "ct_version": "",
        "domains": {"DM": dm, "AE": ae, "CM": cm, "VS": vs, "LB": lb, "EX": ex, "TS": ts},
    }
    return Spec.model_validate(doc)
