# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""Truth model, raw EDC rendering (two layouts) and gold SDTM for the synthetic studies.

Everything here is invented. No real patient data and no licensed dictionary content is used;
AE and CM coding uses the invented PSK-DICT dictionary written next to the raw files.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path
from typing import Any

from pharmaskills.sdtm import dates, units
from psk_generator.rng import Rng

# ---------------------------------------------------------------------------- constants

SITES = {
    "A": [("101", "USA", 4), ("102", "USA", 3), ("201", "DEU", 3), ("301", "GBR", 2)],
    "B": [("11", "USA", 4), ("12", "USA", 3), ("21", "FRA", 3), ("31", "JPN", 2)],
}
DATE_FORMATS = {
    "A": {"101": "%d-%b-%Y", "102": "%d-%b-%Y", "201": "%d.%m.%Y", "301": "%Y-%m-%d"},
    "B": {"11": "%m/%d/%Y", "12": "%m/%d/%Y", "21": "%d%b%Y", "31": "%Y-%m-%d"},
}
SEX_RAW = {
    "A": {
        "101": {"M": "M", "F": "F"},
        "102": {"M": "Male", "F": "Female"},
        "201": {"M": "1", "F": "2"},
        "301": {"M": "M", "F": "F"},
    },
    "B": {
        "11": {"M": "1", "F": "2"},
        "12": {"M": "1", "F": "2"},
        "21": {"M": "M", "F": "F"},
        "31": {"M": "1", "F": "2"},
    },
}
RACES = [
    ("WHITE", ["White", "Caucasian", "WHITE"]),
    ("BLACK OR AFRICAN AMERICAN", ["Black", "African American", "BLACK OR AFRICAN AMERICAN"]),
    ("ASIAN", ["Asian", "ASIAN"]),
    ("OTHER", ["Other", "OTHER"]),
]
ETHNICITIES = [
    ("NOT HISPANIC OR LATINO", ["Not Hispanic or Latino", "Non-Hispanic"]),
    ("HISPANIC OR LATINO", ["Hispanic or Latino", "Hispanic"]),
]

VISITS = [  # name, number, planned day, A label, B label
    ("SCREENING", 1.0, -10, "Screening", "V1"),
    ("BASELINE", 2.0, 1, "Baseline", "V2"),
    ("WEEK 2", 3.0, 15, "Week 2", "V3"),
    ("WEEK 4", 4.0, 29, "Week 4", "V4"),
    ("WEEK 8", 5.0, 57, "Week 8", "V5"),
    ("WEEK 12", 6.0, 85, "Week 12", "V6"),
]
UNSCHEDULED = ("UNSCHEDULED", 99.0, "Unscheduled", "UNS")
EPOCHS = [("SCREENING", None, -1), ("TREATMENT", 1, 84), ("FOLLOW-UP", 85, None)]

# code, raw name A, raw column B, category, std unit, mean, sd, lo, hi, conventional unit
LAB_TESTS = [
    ("GLUC", "Glucose", "GLUC", "CHEMISTRY", "mmol/L", 5.4, 0.8, 3.9, 6.1, "mg/dL"),
    ("ALT", "ALT (SGPT)", "ALT", "CHEMISTRY", "U/L", 24.0, 9.0, 7.0, 40.0, "U/L"),
    ("AST", "AST (SGOT)", "AST", "CHEMISTRY", "U/L", 22.0, 7.0, 10.0, 34.0, "U/L"),
    ("ALP", "Alkaline Phosphatase", "ALP", "CHEMISTRY", "U/L", 70.0, 18.0, 35.0, 105.0, "U/L"),
    ("BILI", "Total Bilirubin", "BILI", "CHEMISTRY", "umol/L", 10.0, 3.0, 3.0, 21.0, "mg/dL"),
    ("CREAT", "Creatinine", "CREAT", "CHEMISTRY", "umol/L", 78.0, 12.0, 53.0, 106.0, "mg/dL"),
    ("CHOL", "Cholesterol", "CHOL", "CHEMISTRY", "mmol/L", 5.0, 0.9, 3.0, 5.2, "mg/dL"),
    ("SODIUM", "Sodium", "SODIUM", "CHEMISTRY", "mmol/L", 140.0, 2.5, 135.0, 145.0, "mEq/L"),
    ("K", "Potassium", "K", "CHEMISTRY", "mmol/L", 4.2, 0.35, 3.5, 5.1, "mEq/L"),
    ("ALB", "Albumin", "ALB", "CHEMISTRY", "g/L", 43.0, 3.0, 35.0, 52.0, "g/dL"),
    ("TRIG", "Triglycerides", "TRIG", "CHEMISTRY", "mmol/L", 1.4, 0.5, 0.4, 1.7, "mg/dL"),
    ("HBA1C", "HbA1c", "HBA1C", "CHEMISTRY", "%", 5.6, 0.5, 4.0, 6.0, "%"),
    ("HGB", "Hemoglobin", "HGB", "HEMATOLOGY", "g/L", 140.0, 12.0, 120.0, 170.0, "g/dL"),
    ("WBC", "White Blood Cells", "WBC", "HEMATOLOGY", "10^9/L", 6.5, 1.5, 4.0, 10.0, "10^3/uL"),
    ("PLAT", "Platelets", "PLAT", "HEMATOLOGY", "10^9/L", 250.0, 45.0, 150.0, 400.0, "10^3/uL"),
]
LBTEST_NAME = {
    "GLUC": "Glucose",
    "ALT": "Alanine Aminotransferase",
    "AST": "Aspartate Aminotransferase",
    "ALP": "Alkaline Phosphatase",
    "BILI": "Bilirubin",
    "CREAT": "Creatinine",
    "CHOL": "Cholesterol",
    "SODIUM": "Sodium",
    "K": "Potassium",
    "ALB": "Albumin",
    "TRIG": "Triglycerides",
    "HBA1C": "Hemoglobin A1C",
    "HGB": "Hemoglobin",
    "WBC": "Leukocytes",
    "PLAT": "Platelets",
}
LB_ORRESU_CT = {"10^3/uL": "10^9/L"}  # conventional original unit written with its CT value

VS_TESTS = [  # code, name, std unit, mean, sd, raw A column, decimals
    ("SYSBP", "Systolic Blood Pressure", "mmHg", 124.0, 11.0, "SYSBP", 0),
    ("DIABP", "Diastolic Blood Pressure", "mmHg", 78.0, 8.0, "DIABP", 0),
    ("PULSE", "Pulse Rate", "beats/min", 72.0, 8.0, "PULSE", 0),
    ("TEMP", "Temperature", "C", 36.7, 0.3, "TEMP", 1),
    ("WEIGHT", "Weight", "kg", 78.0, 14.0, "WEIGHT", 1),
]
VS_B_CODE = {"SYSBP": "SBP", "DIABP": "DBP", "PULSE": "HR", "TEMP": "TEMP", "WEIGHT": "WT"}

AE_DICT = [  # PT, SOC (invented grouping), variants
    ("Headache", "PSK Neurological", ["headache", "Head ache", "HEADACHE"]),
    ("Dizziness", "PSK Neurological", ["dizzy", "Dizziness", "lightheaded"]),
    ("Nausea", "PSK Gastrointestinal", ["nausea", "Nauseous", "feeling sick"]),
    ("Vomiting", "PSK Gastrointestinal", ["vomiting", "Emesis", "threw up"]),
    ("Diarrhea", "PSK Gastrointestinal", ["diarrhea", "Loose stools", "DIARRHOEA"]),
    ("Fatigue", "PSK General", ["fatigue", "Tiredness", "Feeling tired"]),
    ("Fever", "PSK General", ["fever", "Pyrexia", "high temperature"]),
    ("Cough", "PSK Respiratory", ["cough", "Dry cough", "COUGH"]),
    ("Dyspnea", "PSK Respiratory", ["shortness of breath", "Dyspnoea", "SOB"]),
    ("Rash", "PSK Skin", ["rash", "Skin rash", "Rash on arms"]),
    ("Back pain", "PSK Musculoskeletal", ["back pain", "Backache", "lower back pain"]),
    ("Arthralgia", "PSK Musculoskeletal", ["joint pain", "Arthralgia", "aching joints"]),
]
CM_DICT = [  # standardised name, variants
    ("PARACETAMOL", ["Paracetamol", "paracetamol", "Tylenol", "Acetaminophen"]),
    ("IBUPROFEN", ["Ibuprofen", "ibuprofen", "Advil", "Brufen"]),
    ("METFORMIN", ["Metformin", "METFORMIN", "Glucophage"]),
    ("ATORVASTATIN", ["Atorvastatin", "atorvastatin", "Lipitor"]),
    ("LISINOPRIL", ["Lisinopril", "lisinopril", "Zestril"]),
    ("OMEPRAZOLE", ["Omeprazole", "omeprazole", "Prilosec"]),
    ("ASPIRIN", ["Aspirin", "aspirin", "ASA"]),
    ("AMLODIPINE", ["Amlodipine", "amlodipine", "Norvasc"]),
]
UNCODED_MEDS = ["herbal tea", "vitamin blend", "homeopathic drops"]
INDICATIONS = [
    "Pain",
    "Headache",
    "Hypertension",
    "Type 2 diabetes",
    "Hyperlipidemia",
    "Reflux",
    "Prophylaxis",
    "Allergy",
]


@dataclass
class Params:
    studyid: str = "PSK-001"
    seed: int = 20261014
    n_randomised: int = 120
    n_screen_fail: int = 18
    layout: str = "A"
    title: str = "A synthetic randomised, double-blind, placebo-controlled study"
    mess: float = 1.0
    start: date = date(2025, 1, 6)


@dataclass
class DateText:
    text: str  # as it appears in the raw file ("" when missing)
    iso: str | None  # expected SDTM value


@dataclass
class VisitT:
    name: str
    num: float
    label_a: str
    label_b: str
    when: date


@dataclass
class AeT:
    verbatim: str
    pt: str
    soc: str
    start: DateText
    start_time: str | None
    end: DateText
    sev: str
    serious: bool
    rel: str
    outcome: str
    action: str
    other: str | None
    no: int = 0
    dup: bool = False


@dataclass
class CmT:
    verbatim: str
    decod: str | None
    indication: str
    dose: float
    route_raw: str
    start: DateText
    end: DateText


@dataclass
class ExT:
    start: date
    end: date
    dose: float


@dataclass
class SubjectT:
    site: str
    country: str
    subj: str
    usubjid: str
    screen_fail: bool
    icf: date
    birth: date
    sex: str
    race: tuple[str, list[str]]
    ethnic: tuple[str, list[str]]
    arm: str | None
    day1: date | None
    race_missing: bool = False
    visits: list[VisitT] = field(default_factory=list)
    exposure: list[ExT] = field(default_factory=list)
    aes: list[AeT] = field(default_factory=list)
    cms: list[CmT] = field(default_factory=list)
    vs: dict[float, dict[str, float]] = field(default_factory=dict)  # visitnum -> code -> value
    lb: dict[float, dict[str, float]] = field(default_factory=dict)  # visitnum -> code -> std value


@dataclass
class Study:
    params: Params
    subjects: list[SubjectT]


# ---------------------------------------------------------------------------- date text


def fmt_date(d: date, site: str, layout: str) -> str:
    return (
        d.strftime(DATE_FORMATS[layout][site]).upper()
        if "%b" in DATE_FORMATS[layout][site]
        else d.strftime(DATE_FORMATS[layout][site])
    )


def date_text(
    d: date | None, site: str, layout: str, rng: Rng, mess: float, allow_partial: bool = True
) -> DateText:
    """Render a date as the site would, with deliberate partial and malformed variants."""
    if d is None:
        return DateText("", None)
    full = fmt_date(d, site, layout)
    roll = rng.random()
    if allow_partial and roll < 0.04 * mess:  # unknown day
        month_fmt = DATE_FORMATS[layout][site]
        if "%b" in month_fmt:
            sep = "-" if "-" in month_fmt else ""
            txt = f"UN{sep}{d.strftime('%b').upper()}{sep}{d.year}"
        elif "%d.%m.%Y" == month_fmt:
            txt = f"UN.{d.month:02d}.{d.year}"
        elif "%m/%d/%Y" == month_fmt:
            txt = f"{d.month:02d}/UN/{d.year}"
        else:
            txt = f"{d.year}-{d.month:02d}"
        return DateText(txt, f"{d.year:04d}-{d.month:02d}")
    if roll > 1 - 0.006 * mess:  # malformed, cannot be interpreted
        bad = {
            "%d-%b-%Y": "31-FEB-2025",
            "%d.%m.%Y": "32.01.2025",
            "%m/%d/%Y": "13/45/2025",
            "%d%b%Y": "31FEB2025",
            "%Y-%m-%d": "2025-13-45",
        }[DATE_FORMATS[layout][site]]
        return DateText(bad, None)
    return DateText(full, d.isoformat())


# ---------------------------------------------------------------------------- generation


def _site_for(rng: Rng, layout: str) -> tuple[str, str]:
    sites = SITES[layout]
    s = rng.weighted(sites, [w for _, _, w in sites])
    return s[0], s[1]


def generate_study(p: Params) -> Study:
    rng = Rng(p.seed)
    total = p.n_randomised + p.n_screen_fail
    counters: dict[str, int] = {}
    width = 3 if p.layout == "A" else 4
    arms = ["PBO", "ACT"] * (p.n_randomised // 2 + 1)
    rng.shuffle(arms)
    arm_iter = iter(arms)
    fail_slots = set()
    idx = list(range(total))
    rng.shuffle(idx)
    fail_slots = set(idx[: p.n_screen_fail])
    subjects: list[SubjectT] = []
    for i in range(total):
        site, country = _site_for(rng, p.layout)
        counters[site] = counters.get(site, 0) + 1
        subj = f"{counters[site]:0{width}d}"
        screen_fail = i in fail_slots
        icf = p.start + timedelta(days=rng.randint(0, 140))
        age = rng.randint(21, 74)
        birth = icf - timedelta(days=age * 365 + rng.randint(30, 330))
        sex = rng.choice(["M", "F"])
        race = rng.weighted(RACES, [0.6, 0.15, 0.15, 0.1])
        ethnic = rng.weighted(ETHNICITIES, [0.8, 0.2])
        arm = None if screen_fail else next(arm_iter)
        day1 = None if screen_fail else icf + timedelta(days=rng.randint(7, 21))
        sub = SubjectT(
            site,
            country,
            subj,
            f"{p.studyid}-{site}-{subj}",
            screen_fail,
            icf,
            birth,
            sex,
            race,
            ethnic,
            arm,
            day1,
            race_missing=rng.chance(0.03),
        )
        _visits(sub, rng)
        _exposure(sub, rng)
        _vitals_labs(sub, rng)
        _aes(sub, rng, p)
        _cms(sub, rng, p)
        subjects.append(sub)
    subjects.sort(key=lambda s: (int(s.site), int(s.subj)))
    return Study(p, subjects)


def _visits(s: SubjectT, rng: Rng) -> None:
    scr = s.icf + timedelta(days=rng.randint(0, 2))
    s.visits.append(VisitT("SCREENING", 1.0, "Screening", "V1", scr))
    if s.screen_fail or s.day1 is None:
        return
    s.visits.append(VisitT("BASELINE", 2.0, "Baseline", "V2", s.day1))
    drop_after = rng.randint(3, 5) if rng.chance(0.10) else 99  # visit number of last attended
    for name, num, day, la, lb in VISITS[2:]:
        if num > drop_after or rng.chance(0.05):
            continue
        jitter = rng.randint(-2, 2) if rng.chance(0.9) else rng.choice([-9, -7, 7, 9])
        s.visits.append(VisitT(name, num, la, lb, s.day1 + timedelta(days=day - 1 + jitter)))
    if rng.chance(0.15):
        when = s.day1 + timedelta(days=rng.randint(5, 80))
        s.visits.append(
            VisitT(UNSCHEDULED[0], UNSCHEDULED[1], UNSCHEDULED[2], UNSCHEDULED[3], when)
        )
    s.visits.sort(key=lambda v: (v.when, v.num))


def _exposure(s: SubjectT, rng: Rng) -> None:
    if s.day1 is None:
        return
    base = 10.0 if s.arm == "ACT" else 0.0
    reduce_at_w4 = s.arm == "ACT" and rng.chance(0.10)
    last_visit = max((v.when for v in s.visits), default=s.day1)
    starts = [0, 14, 28, 56]
    for k, off in enumerate(starts):
        st = s.day1 + timedelta(days=off)
        en = s.day1 + timedelta(days=(starts[k + 1] - 1) if k + 1 < len(starts) else 83)
        if st > last_visit:
            break
        en = min(en, last_visit)
        dose = 5.0 if (reduce_at_w4 and off >= 28 and base > 0) else base
        s.exposure.append(ExT(st, en, dose))


def _vitals_labs(s: SubjectT, rng: Rng) -> None:
    for v in s.visits:
        if rng.chance(0.03):
            continue  # visit measurements not recorded
        vals: dict[str, float] = {}
        for code, _name, _u, mean, sd, _col, dec in VS_TESTS:
            x = rng.gauss(mean, sd)
            vals[code] = round(x, dec)
        s.vs[v.num] = vals
        if v.num in (1.0, 2.0, 4.0, 6.0) or (v.num == 99.0 and rng.chance(0.5)):
            lab: dict[str, float] = {}
            chosen = [t for t in LAB_TESTS if rng.chance(0.85)]
            for t in chosen:
                lab[t[0]] = rng.gauss(t[5], t[6])
            s.lb[v.num] = lab


def _aes(s: SubjectT, rng: Rng, p: Params) -> None:
    if s.day1 is None:
        return
    lam = 1.6 if s.arm == "ACT" else 1.0
    n = rng.poisson(lam)
    last = max((v.when for v in s.visits), default=s.day1)
    span = max(1, (last - s.day1).days)
    for k in range(1, n + 1):
        pt, soc, variants = rng.choice(AE_DICT)
        verbatim = rng.choice(variants)
        offset = -rng.randint(1, 3) if rng.chance(0.05) else rng.randint(0, span)
        start = s.day1 + timedelta(days=offset)
        ongoing = rng.chance(0.2)
        end = None if ongoing else start + timedelta(days=rng.randint(0, 20))
        serious = rng.chance(0.04)
        sev = rng.weighted(["Mild", "Mod", "Severe"], [0.6, 0.3, 0.1])
        rel = rng.weighted(["Related", "Not related", "Possibly related"], [0.3, 0.45, 0.25])
        outcome = (
            "Not recovered" if ongoing else rng.weighted(["Recovered", "Recovering"], [0.85, 0.15])
        )
        action = rng.weighted(["None", "Dose reduced", "Drug withdrawn"], [0.85, 0.1, 0.05])
        other = (
            rng.choice(["see narrative", "concomitant illness", "unknown"])
            if rng.chance(0.08)
            else None
        )
        st = date_text(start, s.site, p.layout, rng, p.mess)
        en = date_text(end, s.site, p.layout, rng, p.mess, allow_partial=False)
        time_txt = (
            f"{rng.randint(6, 21):02d}:{rng.choice([0, 15, 30, 45]):02d}"
            if (p.layout == "B" and st.iso and len(st.iso) == 10 and rng.chance(0.6))
            else None
        )
        ae = AeT(
            verbatim, pt, soc, st, time_txt, en, sev, serious, rel, outcome, action, other, no=k
        )
        s.aes.append(ae)
        if rng.chance(0.04 * p.mess):
            s.aes.append(AeT(**{**ae.__dict__, "dup": True}))


def _cms(s: SubjectT, rng: Rng, p: Params) -> None:
    if s.screen_fail:
        return
    assert s.day1 is not None
    for _ in range(rng.randint(0, 3)):
        if rng.chance(0.06):
            verbatim, decod = rng.choice(UNCODED_MEDS), None
        else:
            decod, variants = rng.choice(CM_DICT)
            verbatim = rng.choice(variants)
        prior = rng.chance(0.5)
        start = (
            s.icf - timedelta(days=rng.randint(30, 400))
            if prior
            else s.day1 + timedelta(days=rng.randint(0, 60))
        )
        ongoing = rng.chance(0.4)
        end = None if ongoing else start + timedelta(days=rng.randint(3, 120))
        st = date_text(start, s.site, p.layout, rng, p.mess)
        en = date_text(end, s.site, p.layout, rng, p.mess, allow_partial=False)
        s.cms.append(
            CmT(
                verbatim,
                decod,
                rng.choice(INDICATIONS),
                rng.choice([5.0, 10.0, 20.0, 500.0]),
                rng.choice(["Oral", "PO", "Oral"]),
                st,
                en,
            )
        )


# ---------------------------------------------------------------------------- raw rendering


def _num(x: float, dec: int) -> str:
    return f"{x:.{dec}f}"


def _write_csv(
    path: Path, header: list[str], rows: list[list[Any]], comment: str | None = None
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as fh:
        if comment:
            fh.write(f"# {comment}\n")
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)


@dataclass
class RawFiles:
    """Names of the raw files and key columns for a layout."""

    demog: str
    consent: str
    rand: str
    ae: str
    cm: str
    vs: str
    lb: str
    ex: str


FILES = {
    "A": RawFiles("demog", "consent", "rand", "ae", "cm", "vs", "lb", "ex"),
    "B": RawFiles(
        "dm_form", "icf", "randomisation", "adverse_events", "con_meds", "vitals", "labs", "dosing"
    ),
}


def render_raw(study: Study, out: Path) -> dict[str, Any]:
    """Write raw CSVs and dictionaries; returns the per-layout column names used in the spec."""
    p = study.params
    L = p.layout
    f = FILES[L]
    rng = Rng(p.seed ^ 0x5DEECE66D)
    raw = out / "raw"
    site_c, subj_c = ("SITE", "SUBJ") if L == "A" else ("SITE_NO", "PATIENT")
    key = [site_c, subj_c]

    def sk(s: SubjectT) -> list[str]:
        return [s.site, s.subj]

    def d(x: date | None, s: SubjectT) -> str:
        return "" if x is None else fmt_date(x, s.site, L)

    # demographics
    rows = []
    for s in study.subjects:
        sx = SEX_RAW[L][s.site][s.sex]
        race = "" if s.race_missing else rng.choice(s.race[1])
        eth = rng.choice(s.ethnic[1])
        if L == "A":
            rows.append([*sk(s), s.country, d(s.birth, s), sx, race, eth])
        else:
            rows.append([*sk(s), s.country, d(s.birth, s), sx, race, eth])
    hdr = (
        [*key, "COUNTRY", "BRTH_DT", "SEX", "RACE", "ETHNICITY"]
        if L == "A"
        else [*key, "CTRY", "DOB", "GENDER", "RACE_TXT", "ETHNIC_TXT"]
    )
    _write_csv(raw / f"{f.demog}.csv", hdr, rows)
    # consent
    rows = [[*sk(s), d(s.icf, s), "v2.0"] for s in study.subjects]
    _write_csv(
        raw / f"{f.consent}.csv", [*key, "ICF_DT" if L == "A" else "ICFDAT", "ICF_VER"], rows
    )
    # randomisation
    rows = []
    for s in study.subjects:
        if s.screen_fail or s.day1 is None:
            continue
        if L == "A":
            name = "Placebo" if s.arm == "PBO" else "Active 10 mg"
        else:
            name = "A" if s.arm == "PBO" else "B"
        rows.append([*sk(s), d(s.day1, s), name])
    _write_csv(
        raw / f"{f.rand}.csv",
        [*key, "RAND_DT" if L == "A" else "RANDDAT", "ARM_NAME" if L == "A" else "TRT_GRP"],
        rows,
    )
    # adverse events
    rows = []
    for s in study.subjects:
        for ae in s.aes:
            ae_id = f"AE{ae.no:02d}"
            if L == "A":
                rows.append(
                    [
                        *sk(s),
                        ae_id,
                        ae.verbatim,
                        ae.start.text,
                        ae.end.text,
                        ae.sev,
                        "Y" if ae.serious else "N",
                        ae.rel,
                        ae.outcome,
                        ae.action,
                        ae.other or "",
                    ]
                )
            else:
                rows.append(
                    [
                        *sk(s),
                        ae_id,
                        ae.verbatim,
                        ae.start.text,
                        ae.start_time or "",
                        ae.end.text,
                        {"Mild": "1", "Mod": "2", "Severe": "3"}[ae.sev],
                        "Yes" if ae.serious else "No",
                        ae.rel,
                        ae.outcome,
                        ae.action,
                        ae.other or "",
                    ]
                )
    if L == "A":
        hdr = [
            *key,
            "AE_ID",
            "AE_VERBATIM",
            "START_DATE",
            "END_DATE",
            "SEV",
            "SERIOUS",
            "REL",
            "OUTCOME",
            "ACTION",
            "OTHER_SPEC",
        ]
    else:
        hdr = [
            *key,
            "AENO",
            "AETEXT",
            "ONSET",
            "ONSET_TM",
            "RESOLVED",
            "GRADE",
            "SAE",
            "CAUSALITY",
            "RESULT",
            "TRT_ACTION",
            "SPECIFY",
        ]
    _write_csv(raw / f"{f.ae}.csv", hdr, rows)
    # concomitant medications
    rows = []
    for s in study.subjects:
        for n, c in enumerate(s.cms, start=1):
            rows.append(
                [
                    *sk(s),
                    f"CM{n:02d}",
                    c.verbatim,
                    c.indication,
                    _num(c.dose, 0),
                    "mg",
                    c.route_raw,
                    c.start.text,
                    c.end.text,
                ]
            )
    hdr = (
        [
            *key,
            "CM_ID",
            "MED_NAME",
            "INDICATION",
            "DOSE",
            "DOSE_UNIT",
            "ROUTE",
            "START_DATE",
            "END_DATE",
        ]
        if L == "A"
        else [
            *key,
            "CMNO",
            "DRUG",
            "REASON",
            "AMOUNT",
            "AMOUNT_UOM",
            "ADMIN_ROUTE",
            "BEGAN",
            "STOPPED",
        ]
    )
    _write_csv(raw / f"{f.cm}.csv", hdr, rows)
    # exposure
    rows = []
    for s in study.subjects:
        for e in s.exposure:
            prod = "Placebo tablet" if e.dose == 0 else "Study Drug X tablet"
            if L == "A":
                rows.append([*sk(s), d(e.start, s), d(e.end, s), _num(e.dose, 0), "mg", prod])
            else:
                rows.append([*sk(s), d(e.start, s), d(e.end, s), _num(e.dose, 0), "mg", prod])
    hdr = (
        [*key, "EX_START", "EX_END", "DOSE", "DOSE_UNIT", "PRODUCT"]
        if L == "A"
        else [*key, "DOSE_FROM", "DOSE_TO", "AMT", "AMT_UOM", "TREATMENT"]
    )
    _write_csv(raw / f"{f.ex}.csv", hdr, rows)
    # vitals: A wide, B long
    vs_rows: list[list[Any]] = []
    for s in study.subjects:
        for v in s.visits:
            vals = s.vs.get(v.num)
            if vals is None:
                continue
            if L == "A":
                vs_rows.append(
                    [*sk(s), v.label_a, d(v.when, s)] + [_num(vals[c[0]], c[6]) for c in VS_TESTS]
                )
            else:
                for code, _n, _u, _m, _sd, _c, dec in VS_TESTS:
                    val = vals[code]
                    uom = (
                        "bpm" if code == "PULSE" else "mmHg" if code in ("SYSBP", "DIABP") else None
                    )
                    if code == "TEMP":
                        if s.site in ("11", "12"):
                            val, uom = val * 9 / 5 + 32, "degF"
                        else:
                            uom = "degC"
                    if code == "WEIGHT":
                        if s.site in ("11", "12"):
                            val, uom = val / 0.45359237, "lb"
                        else:
                            uom = "kg"
                    vs_rows.append(
                        [
                            *sk(s),
                            v.label_b,
                            d(v.when, s),
                            VS_B_CODE[code],
                            _num(val, 1 if code in ("TEMP", "WEIGHT") else dec),
                            uom,
                        ]
                    )
    if L == "A":
        _write_csv(
            raw / f"{f.vs}.csv", [*key, "VISIT", "VISIT_DATE"] + [c[5] for c in VS_TESTS], vs_rows
        )
    else:
        _write_csv(
            raw / f"{f.vs}.csv", [*key, "VISIT", "VISDAT", "TESTCODE", "VALUE", "UOM"], vs_rows
        )
    # laboratory: A long with local units, B wide SI
    lb_rows: list[list[Any]] = []
    for s in study.subjects:
        for v in s.visits:
            lab = s.lb.get(v.num)
            if lab is None:
                continue
            if L == "A":
                conventional = s.site in ("101", "102")
                for t in LAB_TESTS:
                    if t[0] not in lab:
                        continue
                    code, name_a, _b, _cat, std_u, _m, _sd, lo, hi, conv_u = t
                    unit = conv_u if conventional else std_u
                    if conventional and unit != std_u:
                        a = units.ANALYTES[code]
                        factor, offset = a.conversions[unit]
                        val = (lab[code] - offset) / factor
                        lov, hiv = (lo - offset) / factor, (hi - offset) / factor
                    else:
                        val, lov, hiv = lab[code], lo, hi
                    dec = 1 if abs(val) >= 100 else 2
                    lb_rows.append(
                        [
                            *sk(s),
                            v.label_a,
                            d(v.when, s),
                            name_a,
                            _num(val, dec),
                            unit,
                            _num(lov, 2),
                            _num(hiv, 2),
                        ]
                    )
            else:
                vals = [_num(lab[t[0]], 2) if t[0] in lab else "" for t in LAB_TESTS]
                lb_rows.append([*sk(s), v.label_b, d(v.when, s), *vals])
    if L == "A":
        _write_csv(
            raw / f"{f.lb}.csv",
            [*key, "VISIT", "SAMP_DATE", "TEST_NAME", "RESULT", "UNIT", "REF_LOW", "REF_HIGH"],
            lb_rows,
        )
    else:
        _write_csv(
            raw / f"{f.lb}.csv", [*key, "VISIT", "COLLDAT", *[t[2] for t in LAB_TESTS]], lb_rows
        )
    # invented dictionaries
    ddir = out / "dictionaries"
    ae_rows = [
        [v, pt, f"PSK-AE-{i:04d}", soc] for i, (pt, soc, vs) in enumerate(AE_DICT, 1) for v in vs
    ]
    _write_csv(
        ddir / "psk_dict_ae.csv",
        ["VERBATIM", "PT", "PTCODE", "SOC"],
        ae_rows,
        comment="PSK-DICT v1 synthetic adverse event dictionary - not MedDRA, invented terms",
    )
    cm_rows = [[v, dec, f"PSK-CM-{i:04d}"] for i, (dec, vs) in enumerate(CM_DICT, 1) for v in vs]
    _write_csv(
        ddir / "psk_dict_cm.csv",
        ["VERBATIM", "DECOD", "CODE"],
        cm_rows,
        comment="PSK-DICT v1 synthetic medication dictionary - not WHODrug, invented terms",
    )
    return {"site_col": site_c, "subj_col": subj_c, "files": f.__dict__}


# ---------------------------------------------------------------------------- gold SDTM


def _epoch(day: int | None) -> str | None:
    if day is None:
        return None
    for name, lo, hi in EPOCHS:
        if (lo if lo is not None else -(10**9)) <= day <= (hi if hi is not None else 10**9):
            return name
    return None


def _sd(iso: str | None, ref: str | None) -> int | None:
    return dates.study_day(iso, ref)


def _fmt(v: float) -> str:
    return f"{v:.6g}"


def gold_sdtm(study: Study, out: Path) -> dict[str, list[dict[str, Any]]]:
    """Expected SDTM records, computed from the truth and the rendered raw files."""
    from pharmaskills.sdtm.dates import compare_iso

    p = study.params
    L = p.layout
    sid = p.studyid
    gold: dict[str, list[dict[str, Any]]] = {
        k: [] for k in ["DM", "SUPPDM", "AE", "SUPPAE", "CM", "VS", "LB", "EX", "TS"]
    }
    # reference dates from exposure
    ref: dict[str, dict[str, str | None]] = {}
    for s in study.subjects:
        if s.exposure:
            ref[s.usubjid] = {
                "RFSTDTC": min(e.start for e in s.exposure).isoformat(),
                "RFENDTC": max(e.end for e in s.exposure).isoformat(),
            }
        else:
            ref[s.usubjid] = {"RFSTDTC": None, "RFENDTC": None}

    # raw date texts for demographics are always full dates (no mess)
    for s in study.subjects:
        r = ref[s.usubjid]
        rfst = r["RFSTDTC"]
        scrn = s.screen_fail
        armcd = "SCRNFAIL" if scrn else s.arm
        arm = "Screen Failure" if scrn else ("Placebo" if s.arm == "PBO" else "Active 10 mg")
        gold["DM"].append(
            {
                "STUDYID": sid,
                "DOMAIN": "DM",
                "USUBJID": s.usubjid,
                "SUBJID": s.subj,
                "RFSTDTC": rfst,
                "RFENDTC": r["RFENDTC"],
                "RFXSTDTC": rfst,
                "RFXENDTC": r["RFENDTC"],
                "RFICDTC": s.icf.isoformat(),
                "SITEID": s.site,
                "BRTHDTC": s.birth.isoformat(),
                "AGE": dates.years_between(s.birth.isoformat(), s.icf.isoformat()),
                "AGEU": "YEARS",
                "SEX": s.sex,
                "RACE": None if s.race_missing else s.race[0],
                "ETHNIC": s.ethnic[0],
                "ARMCD": armcd,
                "ARM": arm,
                "ACTARMCD": armcd,
                "ACTARM": arm,
                "COUNTRY": s.country,
                "DMDTC": s.icf.isoformat(),
                "DMDY": _sd(s.icf.isoformat(), rfst),
            }
        )
    gold["SUPPDM"] = []
    for s in study.subjects:
        if s.day1 is not None:
            gold["SUPPDM"].append(
                {
                    "STUDYID": sid,
                    "RDOMAIN": "DM",
                    "USUBJID": s.usubjid,
                    "IDVAR": "",
                    "IDVARVAL": "",
                    "QNAM": "RANDDT",
                    "QLABEL": "Randomization Date",
                    "QVAL": s.day1.isoformat(),
                    "QORIG": "CRF",
                    "QEVAL": "",
                }
            )

    # AE (duplicates removed; engine dedupes on site, subject, AE id)
    for s in study.subjects:
        rfst = ref[s.usubjid]["RFSTDTC"]
        seen: set[int] = set()
        recs = []
        for ae in s.aes:
            if ae.no in seen:
                continue
            seen.add(ae.no)
            st = ae.start.iso
            if st and ae.start_time and len(st) == 10:
                st = f"{st}T{ae.start_time}"
            sev = {"Mild": "MILD", "Mod": "MODERATE", "Severe": "SEVERE"}[ae.sev]
            recs.append(
                {
                    "STUDYID": sid,
                    "DOMAIN": "AE",
                    "USUBJID": s.usubjid,
                    "AETERM": ae.verbatim,
                    "AEDECOD": ae.pt,
                    "AEBODSYS": ae.soc,
                    "AESEV": sev,
                    "AESER": "Y" if ae.serious else "N",
                    "AEACN": {
                        "None": "DOSE NOT CHANGED",
                        "Dose reduced": "DOSE REDUCED",
                        "Drug withdrawn": "DRUG WITHDRAWN",
                    }[ae.action],
                    "AEREL": ae.rel.upper(),
                    "AEOUT": {
                        "Recovered": "RECOVERED/RESOLVED",
                        "Not recovered": "NOT RECOVERED/NOT RESOLVED",
                        "Recovering": "RECOVERING/RESOLVING",
                    }[ae.outcome],
                    "AESTDTC": st,
                    "AEENDTC": ae.end.iso,
                    "_other": ae.other,
                }
            )
        recs.sort(key=lambda r: (r["AESTDTC"] is None, r["AESTDTC"] or "", r["AETERM"]))
        for i, r in enumerate(recs, start=1):
            other = r.pop("_other")
            st_iso, en_iso = r["AESTDTC"], r["AEENDTC"]
            r["AESEQ"] = i
            r["EPOCH"] = _epoch(_sd(st_iso, rfst))
            r["AESTDY"] = _sd(st_iso, rfst)
            r["AEENDY"] = _sd(en_iso, rfst)
            gold["AE"].append(r)
            if other:
                gold["SUPPAE"].append(
                    {
                        "STUDYID": sid,
                        "RDOMAIN": "AE",
                        "USUBJID": s.usubjid,
                        "IDVAR": "AESEQ",
                        "IDVARVAL": str(i),
                        "QNAM": "AEOTHSP",
                        "QLABEL": "Other Specify",
                        "QVAL": other,
                        "QORIG": "CRF",
                        "QEVAL": "",
                    }
                )

    # CM
    for s in study.subjects:
        rfst = ref[s.usubjid]["RFSTDTC"]
        recs = []
        for c in s.cms:
            recs.append(
                {
                    "STUDYID": sid,
                    "DOMAIN": "CM",
                    "USUBJID": s.usubjid,
                    "CMTRT": c.verbatim,
                    "CMDECOD": c.decod,
                    "CMINDC": c.indication,
                    "CMDOSE": c.dose,
                    "CMDOSU": "mg",
                    "CMROUTE": "ORAL",
                    "CMSTDTC": c.start.iso,
                    "CMENDTC": c.end.iso,
                }
            )
        recs.sort(key=lambda r: (r["CMSTDTC"] is None, r["CMSTDTC"] or "", r["CMTRT"]))
        for i, r in enumerate(recs, start=1):
            r["CMSEQ"] = i
            r["EPOCH"] = _epoch(_sd(r["CMSTDTC"], rfst))
            r["CMSTDY"] = _sd(r["CMSTDTC"], rfst)
            r["CMENDY"] = _sd(r["CMENDTC"], rfst)
            gold["CM"].append(r)

    # EX
    for s in study.subjects:
        rfst = ref[s.usubjid]["RFSTDTC"]
        recs = []
        for e in s.exposure:
            recs.append(
                {
                    "STUDYID": sid,
                    "DOMAIN": "EX",
                    "USUBJID": s.usubjid,
                    "EXTRT": "PLACEBO" if e.dose == 0 else "STUDY DRUG X",
                    "EXDOSE": e.dose,
                    "EXDOSU": "mg",
                    "EXDOSFRM": "TABLET",
                    "EXROUTE": "ORAL",
                    "EXSTDTC": e.start.isoformat(),
                    "EXENDTC": e.end.isoformat(),
                }
            )
        recs.sort(key=lambda r: r["EXSTDTC"])
        for i, r in enumerate(recs, start=1):
            r["EXSEQ"] = i
            r["EPOCH"] = _epoch(_sd(r["EXSTDTC"], rfst))
            r["EXSTDY"] = _sd(r["EXSTDTC"], rfst)
            r["EXENDY"] = _sd(r["EXENDTC"], rfst)
            gold["EX"].append(r)

    # VS (from the same numbers the raw file carries, rendered then converted)
    for s in study.subjects:
        rfst = ref[s.usubjid]["RFSTDTC"]
        recs = []
        for v in s.visits:
            vals = s.vs.get(v.num)
            if vals is None:
                continue
            for code, name, std_u, _m, _sd_, _col, dec in VS_TESTS:
                val = vals[code]
                if L == "A":
                    orig, ounit = _num(val, dec), std_u
                else:
                    uom: str
                    if code == "TEMP":
                        if s.site in ("11", "12"):
                            val, uom = val * 9 / 5 + 32, "F"
                        else:
                            uom = "C"
                    elif code == "WEIGHT":
                        if s.site in ("11", "12"):
                            val, uom = val / 0.45359237, "LB"
                        else:
                            uom = "kg"
                    else:
                        uom = std_u
                    orig = _num(val, 1 if code in ("TEMP", "WEIGHT") else dec)
                    ounit = uom
                stres, sunit = units.convert(code, float(orig), ounit)
                dtc = v.when.isoformat()
                recs.append(
                    {
                        "STUDYID": sid,
                        "DOMAIN": "VS",
                        "USUBJID": s.usubjid,
                        "VSTESTCD": code,
                        "VSTEST": name,
                        "VSORRES": orig,
                        "VSORRESU": ounit,
                        "VSSTRESC": _fmt(stres),
                        "VSSTRESN": stres,
                        "VSSTRESU": sunit,
                        "VISITNUM": v.num,
                        "VISIT": v.name,
                        "VSDTC": dtc,
                    }
                )
        _flag_baseline(recs, "VSTESTCD", "VSDTC", "VSLOBXFL", rfst, compare_iso)
        recs.sort(key=lambda r: (r["VISITNUM"], r["VSTESTCD"]))
        for i, r in enumerate(recs, start=1):
            r["VSSEQ"] = i
            r["EPOCH"] = _epoch(_sd(r["VSDTC"], rfst))
            r["VSDY"] = _sd(r["VSDTC"], rfst)
            gold["VS"].append(r)

    # LB
    for s in study.subjects:
        rfst = ref[s.usubjid]["RFSTDTC"]
        recs = []
        conventional = L == "A" and s.site in ("101", "102")
        for v in s.visits:
            lab = s.lb.get(v.num)
            if lab is None:
                continue
            for t in LAB_TESTS:
                code = t[0]
                if code not in lab:
                    continue
                std_u, lo, hi, conv_u = t[4], t[7], t[8], t[9]
                if L == "A":
                    unit = conv_u if conventional else std_u
                    if conventional and unit != std_u:
                        a = units.ANALYTES[code]
                        factor, offset = a.conversions[unit]
                        val = (lab[code] - offset) / factor
                        lov, hiv = (lo - offset) / factor, (hi - offset) / factor
                    else:
                        val, lov, hiv = lab[code], lo, hi
                    dec = 1 if abs(val) >= 100 else 2
                    orig = _num(val, dec)
                    lo_s, hi_s = _num(lov, 2), _num(hiv, 2)
                else:
                    unit, orig, lo_s, hi_s = std_u, _num(lab[code], 2), None, None
                stres, sunit = units.convert(code, float(orig), unit)
                if lo_s is not None and hi_s is not None:
                    lo_std = units.convert(code, float(lo_s), unit)[0]
                    hi_std = units.convert(code, float(hi_s), unit)[0]
                else:
                    lo_std = hi_std = None
                if lo_std is None or hi_std is None:
                    nrind = None
                else:
                    nrind = "LOW" if stres < lo_std else ("HIGH" if stres > hi_std else "NORMAL")
                recs.append(
                    {
                        "STUDYID": sid,
                        "DOMAIN": "LB",
                        "USUBJID": s.usubjid,
                        "LBTESTCD": code,
                        "LBTEST": LBTEST_NAME[code],
                        "LBCAT": t[3],
                        "LBORRES": orig,
                        "LBORRESU": LB_ORRESU_CT.get(unit, unit),
                        "LBORNRLO": lo_s,
                        "LBORNRHI": hi_s,
                        "LBSTRESC": _fmt(stres),
                        "LBSTRESN": stres,
                        "LBSTRESU": sunit,
                        "LBSTNRLO": lo_std,
                        "LBSTNRHI": hi_std,
                        "LBNRIND": nrind,
                        "VISITNUM": v.num,
                        "VISIT": v.name,
                        "LBDTC": v.when.isoformat(),
                    }
                )
        _flag_baseline(recs, "LBTESTCD", "LBDTC", "LBLOBXFL", rfst, compare_iso)
        recs.sort(key=lambda r: (r["VISITNUM"], r["LBTESTCD"]))
        for i, r in enumerate(recs, start=1):
            r["LBSEQ"] = i
            r["EPOCH"] = _epoch(_sd(r["LBDTC"], rfst))
            r["LBDY"] = _sd(r["LBDTC"], rfst)
            gold["LB"].append(r)
    return gold


def _flag_baseline(
    recs: list[dict[str, Any]], test: str, dtc: str, flag: str, rfst: str | None, cmp: Any
) -> None:
    best: dict[str, int] = {}
    for i, r in enumerate(recs):
        r[flag] = None
        d = r[dtc]
        if rfst is None or d is None:
            continue
        c = cmp(d, rfst)
        if c is None or c > 0:
            continue
        k = r[test]
        cur = best.get(k)
        if cur is None or (r[dtc], i) >= (recs[cur][dtc], cur):
            best[k] = i
    for i in best.values():
        recs[i][flag] = "Y"
