# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""Deterministic ADSL and ADAE derivations (polars) with variable metadata.

Supported in v1 (everything else is out of scope):
  ADSL: planned and actual treatment (TRT01P/TRT01A and numeric), TRTSDT, TRTEDT, TRTDURD,
        SAFFL (exposure based), ITTFL (randomised), AGEGR1 bands.
  ADAE: ASTDT, AENDT with partial-date imputation (conservative, earliest or latest) and
        flags, ASTDY, AENDY, ADURN, AESEVN,
        TRTEMFL (start on or after TRTSDT and up to TRTEDT plus the follow-up window),
        AOCCFL (first treatment-emergent record per subject).
Not supported: baseline flags, parameter datasets (BDS), time-to-event, visit windowing,
imputation of treatment dates, multiple periods, ADaM datasets other than ADSL and ADAE.
"""

from __future__ import annotations

import calendar
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any

import polars as pl

from pharmaskills.adam.spec import AdamSpec

SAS_EPOCH = date(1960, 1, 1)


@dataclass(frozen=True)
class VarDef:
    dataset: str
    name: str
    label: str
    type: str
    source: str
    derivation: str


ADSL_VARS: tuple[VarDef, ...] = (
    VarDef("ADSL", "STUDYID", "Study Identifier", "Char", "DM.STUDYID", "Copy"),
    VarDef("ADSL", "USUBJID", "Unique Subject Identifier", "Char", "DM.USUBJID", "Copy"),
    VarDef("ADSL", "SUBJID", "Subject Identifier for the Study", "Char", "DM.SUBJID", "Copy"),
    VarDef("ADSL", "SITEID", "Study Site Identifier", "Char", "DM.SITEID", "Copy"),
    VarDef("ADSL", "AGE", "Age", "Num", "DM.AGE", "Copy"),
    VarDef("ADSL", "AGEU", "Age Units", "Char", "DM.AGEU", "Copy"),
    VarDef("ADSL", "AGEGR1", "Pooled Age Group 1", "Char", "DM.AGE", "Band of AGE per spec"),
    VarDef("ADSL", "AGEGR1N", "Pooled Age Group 1 (N)", "Num", "DM.AGE", "Numeric of AGEGR1"),
    VarDef("ADSL", "SEX", "Sex", "Char", "DM.SEX", "Copy"),
    VarDef("ADSL", "RACE", "Race", "Char", "DM.RACE", "Copy"),
    VarDef("ADSL", "ETHNIC", "Ethnicity", "Char", "DM.ETHNIC", "Copy"),
    VarDef("ADSL", "COUNTRY", "Country", "Char", "DM.COUNTRY", "Copy"),
    VarDef("ADSL", "ARM", "Description of Planned Arm", "Char", "DM.ARM", "Copy"),
    VarDef("ADSL", "ARMCD", "Planned Arm Code", "Char", "DM.ARMCD", "Copy"),
    VarDef("ADSL", "ACTARM", "Description of Actual Arm", "Char", "DM.ACTARM", "Copy"),
    VarDef("ADSL", "ACTARMCD", "Actual Arm Code", "Char", "DM.ACTARMCD", "Copy"),
    VarDef(
        "ADSL",
        "TRT01P",
        "Planned Treatment for Period 01",
        "Char",
        "DM.ARMCD",
        "Spec arms lookup of ARMCD; null when not randomised",
    ),
    VarDef(
        "ADSL",
        "TRT01PN",
        "Planned Treatment for Period 01 (N)",
        "Num",
        "DM.ARMCD",
        "Spec arms numeric of ARMCD",
    ),
    VarDef(
        "ADSL",
        "TRT01A",
        "Actual Treatment for Period 01",
        "Char",
        "DM.ACTARMCD",
        "Spec arms lookup of ACTARMCD; null when not treated or not assigned",
    ),
    VarDef(
        "ADSL",
        "TRT01AN",
        "Actual Treatment for Period 01 (N)",
        "Num",
        "DM.ACTARMCD",
        "Spec arms numeric of ACTARMCD",
    ),
    VarDef(
        "ADSL",
        "TRTSDT",
        "Date of First Exposure to Treatment",
        "Date",
        "EX.EXSTDTC",
        "Minimum complete EXSTDTC among exposure records with EXDOSE >= safety_min_dose",
    ),
    VarDef(
        "ADSL",
        "TRTEDT",
        "Date of Last Exposure to Treatment",
        "Date",
        "EX.EXENDTC",
        "Maximum complete EXENDTC (EXSTDTC if missing) among the same records",
    ),
    VarDef(
        "ADSL",
        "TRTDURD",
        "Total Treatment Duration (Days)",
        "Num",
        "TRTSDT, TRTEDT",
        "TRTEDT - TRTSDT + 1",
    ),
    VarDef(
        "ADSL",
        "SAFFL",
        "Safety Population Flag",
        "Char",
        "EX",
        "Y when at least one EX record has a start date and EXDOSE >= safety_min_dose, else N",
    ),
    VarDef(
        "ADSL",
        "ITTFL",
        "Intent-To-Treat Population Flag",
        "Char",
        "DM.ARMCD",
        "Y when ARMCD is a randomised arm in the spec, else N",
    ),
)

ADAE_VARS: tuple[VarDef, ...] = (
    VarDef("ADAE", "STUDYID", "Study Identifier", "Char", "AE.STUDYID", "Copy"),
    VarDef("ADAE", "USUBJID", "Unique Subject Identifier", "Char", "AE.USUBJID", "Copy"),
    VarDef("ADAE", "SUBJID", "Subject Identifier for the Study", "Char", "ADSL.SUBJID", "Copy"),
    VarDef("ADAE", "SITEID", "Study Site Identifier", "Char", "ADSL.SITEID", "Copy"),
    VarDef("ADAE", "AGE", "Age", "Num", "ADSL.AGE", "Copy"),
    VarDef("ADAE", "AGEGR1", "Pooled Age Group 1", "Char", "ADSL.AGEGR1", "Copy"),
    VarDef("ADAE", "SEX", "Sex", "Char", "ADSL.SEX", "Copy"),
    VarDef("ADAE", "TRT01P", "Planned Treatment for Period 01", "Char", "ADSL.TRT01P", "Copy"),
    VarDef("ADAE", "TRT01A", "Actual Treatment for Period 01", "Char", "ADSL.TRT01A", "Copy"),
    VarDef("ADAE", "TRTSDT", "Date of First Exposure to Treatment", "Date", "ADSL.TRTSDT", "Copy"),
    VarDef("ADAE", "TRTEDT", "Date of Last Exposure to Treatment", "Date", "ADSL.TRTEDT", "Copy"),
    VarDef("ADAE", "SAFFL", "Safety Population Flag", "Char", "ADSL.SAFFL", "Copy"),
    VarDef("ADAE", "AESEQ", "Sequence Number", "Num", "AE.AESEQ", "Copy"),
    VarDef("ADAE", "AETERM", "Reported Term for the Adverse Event", "Char", "AE.AETERM", "Copy"),
    VarDef("ADAE", "AEDECOD", "Dictionary-Derived Term", "Char", "AE.AEDECOD", "Copy"),
    VarDef("ADAE", "AEBODSYS", "Body System or Organ Class", "Char", "AE.AEBODSYS", "Copy"),
    VarDef("ADAE", "AESEV", "Severity/Intensity", "Char", "AE.AESEV", "Copy"),
    VarDef(
        "ADAE",
        "AESEVN",
        "Severity/Intensity (N)",
        "Num",
        "AE.AESEV",
        "Spec severity map (MILD 1, MODERATE 2, SEVERE 3 by default)",
    ),
    VarDef("ADAE", "AESER", "Serious Event", "Char", "AE.AESER", "Copy"),
    VarDef("ADAE", "AEREL", "Causality", "Char", "AE.AEREL", "Copy"),
    VarDef(
        "ADAE",
        "ASTDT",
        "Analysis Start Date",
        "Date",
        "AE.AESTDTC",
        "Complete date; partial dates imputed per spec partial_start (conservative: first dose "
        "date when it falls inside the partial period, else first day)",
    ),
    VarDef(
        "ADAE",
        "ASTDTF",
        "Analysis Start Date Imputation Flag",
        "Char",
        "AE.AESTDTC",
        "D day imputed, M month and day imputed, null when complete",
    ),
    VarDef(
        "ADAE",
        "AENDT",
        "Analysis End Date",
        "Date",
        "AE.AEENDTC",
        "Complete date; partial dates imputed per spec partial_end; null when ongoing",
    ),
    VarDef(
        "ADAE",
        "AENDTF",
        "Analysis End Date Imputation Flag",
        "Char",
        "AE.AEENDTC",
        "D day imputed, M month and day imputed, null when complete",
    ),
    VarDef(
        "ADAE",
        "ASTDY",
        "Analysis Start Relative Day",
        "Num",
        "ASTDT, TRTSDT",
        "ASTDT - TRTSDT + 1 when ASTDT >= TRTSDT, else ASTDT - TRTSDT",
    ),
    VarDef(
        "ADAE",
        "AENDY",
        "Analysis End Relative Day",
        "Num",
        "AENDT, TRTSDT",
        "Same rule as ASTDY applied to AENDT",
    ),
    VarDef("ADAE", "ADURN", "AE Duration (N)", "Num", "ASTDT, AENDT", "AENDT - ASTDT + 1"),
    VarDef("ADAE", "ADURU", "AE Duration Units", "Char", "ADURN", "DAYS when ADURN is present"),
    VarDef(
        "ADAE",
        "TRTEMFL",
        "Treatment Emergent Analysis Flag",
        "Char",
        "ASTDT, TRTSDT, TRTEDT",
        "Y when TRTSDT <= ASTDT <= TRTEDT + followup_days; missing ASTDT follows "
        "missing_start_is_emergent; blank when not treated",
    ),
    VarDef(
        "ADAE",
        "AOCCFL",
        "1st Occurrence of Any AE Flag",
        "Char",
        "TRTEMFL",
        "Y on the first treatment-emergent record per subject ordered by ASTDT, AESEQ",
    ),
)

LABELS: dict[str, dict[str, str]] = {
    "ADSL": {v.name: v.label for v in ADSL_VARS},
    "ADAE": {v.name: v.label for v in ADAE_VARS},
}
VARIABLES: dict[str, tuple[VarDef, ...]] = {"ADSL": ADSL_VARS, "ADAE": ADAE_VARS}
DATASET_LABELS = {
    "ADSL": "Subject-Level Analysis Dataset",
    "ADAE": "Adverse Events Analysis Dataset",
}


def impute_date(text: str | None, mode: str) -> tuple[date | None, str | None]:
    """Parse an ISO 8601 date (YYYY, YYYY-MM or YYYY-MM-DD, optional time part ignored).

    Returns the date and an imputation flag (``D`` day imputed, ``M`` month imputed, ``None``
    when complete or not interpretable). A value that cannot be parsed returns ``(None, None)``.
    """
    if text is None:
        return None, None
    core = str(text).strip().split("T")[0]
    parts = core.split("-")
    try:
        nums = [int(p) for p in parts]
        if len(nums) == 3 and all(len(p) == n for p, n in zip(parts, (4, 2, 2), strict=True)):
            return date(nums[0], nums[1], nums[2]), None
        if len(nums) == 2 and len(parts[0]) == 4 and len(parts[1]) == 2:
            y, m = nums
            day = 1 if mode == "earliest" else calendar.monthrange(y, m)[1]
            return date(y, m, day), "D"
        if len(nums) == 1 and len(parts[0]) == 4:
            y = nums[0]
            return (date(y, 1, 1) if mode == "earliest" else date(y, 12, 31)), "M"
    except ValueError:
        return None, None
    return None, None


def _complete_date(text: str | None) -> date | None:
    d, flag = impute_date(text, "earliest")
    return d if flag is None else None


def _rel_day(d: date | None, ref: date | None) -> int | None:
    if d is None or ref is None:
        return None
    delta = (d - ref).days
    return delta + 1 if delta >= 0 else delta


def _band(age: int | None, spec: AdamSpec) -> tuple[str | None, int | None]:
    if age is None:
        return None, None
    for b in spec.age_bands:
        if (b.low is None or age >= b.low) and (b.high is None or age <= b.high):
            return b.label, b.n
    return None, None


def derive_adsl(dm: pl.DataFrame, ex: pl.DataFrame, spec: AdamSpec) -> pl.DataFrame:
    """One row per DM subject."""
    first: dict[str, date] = {}
    last: dict[str, date] = {}
    treated: set[str] = set()
    for row in ex.select(["USUBJID", "EXSTDTC", "EXENDTC", "EXDOSE"]).iter_rows():
        usubjid, st_txt, en_txt, dose = row
        st = _complete_date(st_txt)
        if st is None or dose is None or float(dose) < spec.safety_min_dose:
            continue
        en = _complete_date(en_txt) or st
        treated.add(usubjid)
        first[usubjid] = min(first.get(usubjid, st), st)
        last[usubjid] = max(last.get(usubjid, en), en)
    rows: list[dict[str, Any]] = []
    for r in dm.sort("USUBJID").iter_rows(named=True):
        u = r["USUBJID"]
        age = None if r.get("AGE") is None else int(r["AGE"])
        gr, grn = _band(age, spec)
        parm = spec.arms.get(str(r.get("ARMCD")))
        arma = spec.arms.get(str(r.get("ACTARMCD")))
        randomised = str(r.get("ARMCD")) in spec.arms and str(r.get("ARMCD")) not in set(
            spec.not_randomised_armcds
        )
        sd, ed = first.get(u), last.get(u)
        rows.append(
            {
                "STUDYID": r.get("STUDYID"),
                "USUBJID": u,
                "SUBJID": r.get("SUBJID"),
                "SITEID": r.get("SITEID"),
                "AGE": age,
                "AGEU": r.get("AGEU"),
                "AGEGR1": gr,
                "AGEGR1N": grn,
                "SEX": r.get("SEX"),
                "RACE": r.get("RACE"),
                "ETHNIC": r.get("ETHNIC"),
                "COUNTRY": r.get("COUNTRY"),
                "ARM": r.get("ARM"),
                "ARMCD": r.get("ARMCD"),
                "ACTARM": r.get("ACTARM"),
                "ACTARMCD": r.get("ACTARMCD"),
                "TRT01P": parm.trt if parm and randomised else None,
                "TRT01PN": parm.n if parm and randomised else None,
                "TRT01A": arma.trt if arma and u in treated else None,
                "TRT01AN": arma.n if arma and u in treated else None,
                "TRTSDT": sd,
                "TRTEDT": ed,
                "TRTDURD": (ed - sd).days + 1 if sd and ed else None,
                "SAFFL": "Y" if u in treated else "N",
                "ITTFL": "Y" if randomised else "N",
            }
        )
    schema: dict[str, Any] = {
        v.name: (pl.Date if v.type == "Date" else pl.Int64 if v.type == "Num" else pl.Utf8)
        for v in ADSL_VARS
    }
    return pl.DataFrame(rows, schema=schema)


def derive_adae(ae: pl.DataFrame, adsl: pl.DataFrame, spec: AdamSpec) -> pl.DataFrame:
    """One row per AE record, with subject-level variables merged from ADSL."""
    subj = {r["USUBJID"]: r for r in adsl.iter_rows(named=True)}
    cfg = spec.ae
    rows: list[dict[str, Any]] = []
    for r in ae.sort(["USUBJID", "AESEQ"]).iter_rows(named=True):
        s = subj.get(r["USUBJID"])
        if s is None:
            continue
        st, stf = impute_date(
            r.get("AESTDTC"), "latest" if cfg.partial_start == "latest" else "earliest"
        )
        en, enf = impute_date(r.get("AEENDTC"), cfg.partial_end)
        sd, ed = s["TRTSDT"], s["TRTEDT"]
        if stf and cfg.partial_start == "conservative" and sd is not None and st is not None:
            lo, _ = impute_date(r.get("AESTDTC"), "earliest")
            hi, _ = impute_date(r.get("AESTDTC"), "latest")
            if lo is not None and hi is not None and lo <= sd <= hi:
                st = sd  # cannot rule out treatment emergence: impute to first dose date
        if sd is None or ed is None:
            flag = None
        elif st is None:
            flag = "Y" if cfg.missing_start_is_emergent else None
        else:
            flag = "Y" if sd <= st <= ed + timedelta(days=cfg.followup_days) else None
        sev = r.get("AESEV")
        rows.append(
            {
                "STUDYID": r["STUDYID"],
                "USUBJID": r["USUBJID"],
                "SUBJID": s["SUBJID"],
                "SITEID": s["SITEID"],
                "AGE": s["AGE"],
                "AGEGR1": s["AGEGR1"],
                "SEX": s["SEX"],
                "TRT01P": s["TRT01P"],
                "TRT01A": s["TRT01A"],
                "TRTSDT": sd,
                "TRTEDT": ed,
                "SAFFL": s["SAFFL"],
                "AESEQ": int(r["AESEQ"]),
                "AETERM": r.get("AETERM"),
                "AEDECOD": r.get("AEDECOD"),
                "AEBODSYS": r.get("AEBODSYS"),
                "AESEV": sev,
                "AESEVN": cfg.severity.get(str(sev).upper()) if sev is not None else None,
                "AESER": r.get("AESER"),
                "AEREL": r.get("AEREL"),
                "ASTDT": st,
                "ASTDTF": stf,
                "AENDT": en,
                "AENDTF": enf,
                "ASTDY": _rel_day(st, sd),
                "AENDY": _rel_day(en, sd),
                "ADURN": (en - st).days + 1 if st and en else None,
                "ADURU": "DAYS" if st and en else None,
                "TRTEMFL": flag,
                "AOCCFL": None,
            }
        )
    first_seen: set[str] = set()
    ordered = sorted(
        range(len(rows)),
        key=lambda i: (
            rows[i]["USUBJID"],
            rows[i]["ASTDT"] or date.max,
            rows[i]["AESEQ"],
        ),
    )
    for i in ordered:
        row = rows[i]
        if row["TRTEMFL"] == "Y" and row["USUBJID"] not in first_seen:
            first_seen.add(row["USUBJID"])
            row["AOCCFL"] = "Y"
    schema: dict[str, Any] = {
        v.name: (pl.Date if v.type == "Date" else pl.Int64 if v.type == "Num" else pl.Utf8)
        for v in ADAE_VARS
    }
    return pl.DataFrame(rows, schema=schema)


def to_xpt_frame(df: pl.DataFrame) -> pl.DataFrame:
    """Dates become SAS date numerics (days since 1960-01-01) for XPT output."""
    out = df
    for c in df.columns:
        if df.schema[c] == pl.Date:
            days = [None if d is None else float((d - SAS_EPOCH).days) for d in df[c].to_list()]
            out = out.with_columns(pl.Series(c, days, dtype=pl.Float64))
    return out


def to_json_frame(df: pl.DataFrame) -> pl.DataFrame:
    """Dates become ISO 8601 strings for Dataset-JSON output."""
    out = df
    for c in df.columns:
        if df.schema[c] == pl.Date:
            iso = [None if d is None else d.isoformat() for d in df[c].to_list()]
            out = out.with_columns(pl.Series(c, iso, dtype=pl.Utf8))
    return out
