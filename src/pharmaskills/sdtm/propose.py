# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""Spec proposal: a deterministic skeleton plus optional model refinement (pipeline step 3)."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from importlib import resources
from typing import Any

import polars as pl
import yaml

from pharmaskills.ct.loader import CTPackage
from pharmaskills.sdtm.classify import Classification, classify_files
from pharmaskills.sdtm.metadata import SdtmigMetadata, load_metadata
from pharmaskills.sdtm.models import ModelClient
from pharmaskills.sdtm.profile import profile_frame
from pharmaskills.sdtm.prompts import render
from pharmaskills.sdtm.spec import (
    DomainSpec,
    Spec,
    StudyConfig,
    TransposeSpec,
    VarSpec,
    dump_spec,
)
from pharmaskills.sdtm.validate_spec import SpecReport, raw_columns_of, validate_spec

# target variable -> regex on raw column names, per domain (first match wins, case-insensitive)
SYNONYMS: dict[str, dict[str, str]] = {
    "DM": {
        "SUBJID": r"^(subj|subject|subjid|patient|patid|pt_?id)$",
        "SITEID": r"^(site|site_?no|site_?id)$",
        "BRTHDTC": r"(birth|brth|dob)",
        "SEX": r"^(sex|gender)",
        "RACE": r"^race",
        "ETHNIC": r"^ethnic",
        "COUNTRY": r"^(country|ctry)$",
    },
    "AE": {
        "AETERM": r"(verbatim|aeterm|ae_?text|event_?term)",
        "AESTDTC": r"^(start|onset)",
        "AEENDTC": r"^(end|resolv|stop)",
        "AESEV": r"^(sev|grade|intens)",
        "AESER": r"^(serious|sae)",
        "AEREL": r"^(rel|causal)",
        "AEOUT": r"^(outcome|result)$",
        "AEACN": r"^(action|trt_action)",
    },
    "CM": {
        "CMTRT": r"^(med|drug|cmtrt|medication)",
        "CMINDC": r"^(indic|reason)",
        "CMDOSE": r"^(dose|amount|amt)$",
        "CMDOSU": r"^(dose_?unit|amount_?uom|uom|unit)",
        "CMROUTE": r"route",
        "CMSTDTC": r"^(start|began|from)",
        "CMENDTC": r"^(end|stop)",
    },
    "EX": {
        "EXTRT": r"^(product|treatment|trt)",
        "EXDOSE": r"^(dose|amt|amount)$",
        "EXDOSU": r"^(dose_?unit|amt_?uom|uom|unit)",
        "EXSTDTC": r"(start|from)",
        "EXENDTC": r"(end|to$)",
    },
    "VS": {
        "VSTESTCD": r"^(test|testcode|param)",
        "VSORRES": r"^(value|result)$",
        "VSORRESU": r"^(unit|uom)$",
        "VSDTC": r"(date|dat)$",
        "VISIT": r"^visit$",
    },
    "LB": {
        "LBTESTCD": r"^(test_?name|testcode|test)$",
        "LBORRES": r"^(result|value)$",
        "LBORRESU": r"^(unit|uom)$",
        "LBORNRLO": r"(ref_?low|lower)",
        "LBORNRHI": r"(ref_?high|upper)",
        "LBDTC": r"(samp|coll)",
        "VISIT": r"^visit$",
    },
}
SEQ_SORT = {
    "AE": ["AESTDTC", "AETERM"],
    "CM": ["CMSTDTC", "CMTRT"],
    "EX": ["EXSTDTC"],
    "VS": ["VISITNUM", "VSTESTCD"],
    "LB": ["VISITNUM", "LBTESTCD"],
}
DATE_VARS = {
    "AE": ["AESTDTC", "AEENDTC"],
    "CM": ["CMSTDTC", "CMENDTC"],
    "EX": ["EXSTDTC", "EXENDTC"],
    "VS": ["VSDTC"],
    "LB": ["LBDTC"],
}
SUBJECT_RX = re.compile(r"^(subj|subject|subjid|patient|patid)$", re.I)
SITE_RX = re.compile(r"^(site|site_?no|site_?id)$", re.I)


@dataclass
class ProposalResult:
    spec: Spec
    skeleton: Spec
    classification: dict[str, Classification]
    report: SpecReport
    attempts: int = 0
    notes: list[str] = field(default_factory=list)


def dsl_reference() -> str:
    return (resources.files("pharmaskills.sdtm.prompts") / "dsl.txt").read_text(encoding="utf-8")


def _find(cols: list[str], rx: str) -> str | None:
    pat = re.compile(rx, re.I)
    return next((c for c in cols if pat.search(c)), None)


def _distinct(df: pl.DataFrame, col: str, cap: int = 200) -> list[str]:
    return sorted({str(v) for v in df[col].to_list() if v is not None})[:cap]


def _formats_for(df: pl.DataFrame, col: str) -> list[str]:
    prof = profile_frame("x", df.select(col))
    for c in prof["columns"]:
        if c["name"] == col and "date_formats" in c:
            return [f.replace(" (partial)", "") for f in c["date_formats"]["formats"]]
    return []


def skeleton_spec(
    study: StudyConfig,
    raw: dict[str, pl.DataFrame],
    ct: CTPackage | None,
    metadata: SdtmigMetadata | None = None,
) -> tuple[Spec, dict[str, Classification]]:
    md = metadata or load_metadata()
    cols = {
        k: [c for c in v.columns if not c.startswith("__")]
        for k, v in raw.items()
        if not k.startswith("psk_dict") and not k.startswith("dict_")
    }
    cls = classify_files(cols)
    domains: dict[str, DomainSpec] = {}
    # choose one file per domain: the highest-confidence classification
    best: dict[str, Classification] = {}
    for c in cls.values():
        if c.domain in SYNONYMS and (
            c.domain not in best or c.confidence > best[c.domain].confidence
        ):
            best[c.domain] = c
    aux = {c.role: c.file for c in cls.values() if c.domain == "AUX"}
    dm_file = best["DM"].file if "DM" in best else None
    site_col = subj_col = None
    if dm_file:
        site_col = next((c for c in cols[dm_file] if SITE_RX.match(c)), None)
        subj_col = next((c for c in cols[dm_file] if SUBJECT_RX.match(c)), None)
    for dom, c in best.items():
        df = raw[c.file]
        fcols = cols[c.file]
        meta = md.domain(dom)
        if meta is None:
            continue
        v: dict[str, VarSpec] = {
            "STUDYID": VarSpec(
                op="constant", value=study.studyid, confidence=1.0, rationale="from study.yaml"
            ),
            "DOMAIN": VarSpec(op="constant", value=dom, confidence=1.0, rationale="domain code"),
        }
        s_col = next((x for x in fcols if SITE_RX.match(x)), site_col)
        u_col = next((x for x in fcols if SUBJECT_RX.match(x)), subj_col)
        if s_col and u_col:
            v["USUBJID"] = VarSpec(
                op="concat",
                src=["STUDYID", s_col, u_col],
                sep="-",
                confidence=0.7,
                rationale="STUDYID-SITE-SUBJECT convention",
            )
        elif u_col:
            v["USUBJID"] = VarSpec(
                op="concat",
                src=["STUDYID", u_col],
                sep="-",
                confidence=0.6,
                rationale="STUDYID-SUBJECT convention (no site column found)",
            )
        dspec = DomainSpec(source=c.file, variables=v, confidence=c.confidence, rationale=c.reason)
        v = dspec.variables  # pydantic copies the dict passed in; mutate the model's own
        used: set[str] = set()
        for target, rx in SYNONYMS[dom].items():
            col = _find([x for x in fcols if x not in used], rx)
            if col is None or target in v and target not in ("VISIT",):
                continue
            used.add(col)
            vm = meta.var(target)
            if target == "VISIT":
                v["VISIT"] = VarSpec(
                    op="direct",
                    src=col,
                    confidence=0.5,
                    rationale="visit label copied; map to SDTM VISIT names",
                )
                continue
            if vm is None:
                continue
            if target.endswith("DTC"):
                fmts = _formats_for(df, col)
                v[target] = VarSpec(
                    op="iso8601",
                    src=[col],
                    formats=fmts or ["%Y-%m-%d"],
                    confidence=0.8 if fmts else 0.4,
                    rationale=f"date column; formats detected in data: {fmts or 'none'}",
                )
            elif vm.codelist and ct is not None and (cl := ct.codelist(vm.codelist)) is not None:
                values: dict[str, str] = {}
                unresolved: list[str] = []
                for raw_value in _distinct(df, col):
                    hits = ct.lookup(raw_value, cl.code)
                    if hits:
                        values[raw_value] = hits[0].submission_value
                    else:
                        unresolved.append(raw_value)
                v[target] = VarSpec(
                    op="ct_map",
                    src=col,
                    codelist=cl.code,
                    values=values,
                    confidence=0.85 if not unresolved else 0.45,
                    rationale="values resolved against CT"
                    + (f"; unresolved: {unresolved[:8]}" if unresolved else ""),
                )
            else:
                v[target] = VarSpec(
                    op="direct",
                    src=col,
                    confidence=0.7,
                    rationale=f"column name match for {target}",
                )
        seq_name = f"{dom}SEQ"
        sort = [s for s in SEQ_SORT.get(dom, []) if s in v or s in ("VISITNUM",)]
        if "USUBJID" in v and seq_name in [x.name for x in meta.variables]:
            v[seq_name] = VarSpec(
                op="seq",
                by=["USUBJID"],
                sort=[s for s in sort if s in v],
                confidence=0.8,
                rationale="sequence within subject",
            )
        for dtc in DATE_VARS.get(dom, []):
            if dtc in v and "USUBJID" in v:
                dy = dtc[:-3] + "DY"
                if meta.var(dy):
                    v[dy] = VarSpec(
                        op="study_day",
                        dtc=dtc,
                        confidence=0.8,
                        rationale="study day from DM.RFSTDTC",
                    )
        first_dtc = next((d for d in DATE_VARS.get(dom, []) if d in v), None)
        if first_dtc and study.epochs and meta.var("EPOCH"):
            v["EPOCH"] = VarSpec(
                op="epoch",
                dtc=first_dtc,
                confidence=0.7,
                rationale="epoch from study.yaml element ranges",
            )
        # wide findings: columns whose names are test codes in the CT codelist
        tc_var = f"{dom}TESTCD"
        if dom in ("VS", "LB") and meta.var(tc_var) and ct is not None:
            tc_meta = meta.var(tc_var)
            cl = ct.codelist(tc_meta.codelist) if tc_meta else None
            if cl is not None:
                wide = [x for x in fcols if x in cl.terms]
                if len(wide) >= 3:
                    ids = [x for x in fcols if x not in wide]
                    dspec.transpose = TransposeSpec(id=ids, columns={w: {tc_var: w} for w in wide})
                    dspec.rationale += "; wide layout detected, units must be supplied"
                    v[tc_var] = VarSpec(
                        op="direct",
                        src=tc_var,
                        confidence=0.6,
                        rationale="test code taken from the transposed column name",
                    )
                    v[f"{dom}ORRES"] = VarSpec(
                        op="direct",
                        src="_VALUE",
                        confidence=0.6,
                        rationale="value column of the transposition",
                    )
        if dom == "DM":
            for tgt, role in (("RFICDTC", "consent"),):
                f = aux.get(role)
                if f and s_col and u_col:
                    fc = cols[f]
                    dcol = next((x for x in fc if re.search(r"(dt|date|dat)$", x, re.I)), None)
                    if dcol:
                        v[tgt] = VarSpec(
                            op="lookup",
                            from_=f"{f}.{dcol}",
                            on={s_col: s_col, u_col: u_col},
                            agg="first",
                            formats=_formats_for(raw[f], dcol) or ["%Y-%m-%d"],
                            confidence=0.65,
                            rationale="consent date from the consent form",
                        )
        domains[dom] = dspec
    return Spec(studyid=study.studyid, sdtmig=md.version, domains=domains), cls


def _codelists_text(spec: Spec, ct: CTPackage | None, md: SdtmigMetadata, cap: int = 25) -> str:
    if ct is None:
        return "(no controlled terminology available)"
    wanted: dict[str, list[str]] = {}
    for dname in spec.domains:
        meta = md.domain(dname)
        if meta is None:
            continue
        for var in meta.variables:
            if var.codelist and var.codelist not in wanted:
                cl = ct.codelist(var.codelist)
                if cl is not None:
                    wanted[var.codelist] = [
                        f"{cl.name} ({'extensible' if cl.extensible else 'closed'})"
                    ] + cl.values()[:cap]
    return json.dumps(wanted, indent=1)


def _metadata_text(domains: list[str], md: SdtmigMetadata) -> str:
    out: dict[str, Any] = {}
    for d in domains:
        meta = md.domain(d)
        if meta:
            out[d] = [
                f"{v.name} ({v.core}, {v.type}{', ' + v.codelist if v.codelist else ''})"
                for v in meta.variables
            ]
    return json.dumps(out, indent=1)


def _extract_yaml(text: str) -> Any:
    m = re.search(r"```(?:yaml|yml)?\s*\n(.*?)```", text, re.S)
    body = m.group(1) if m else text
    return yaml.safe_load(body)


def refine_with_model(
    client: ModelClient,
    study: StudyConfig,
    raw: dict[str, pl.DataFrame],
    skeleton: Spec,
    ct: CTPackage | None,
    metadata: SdtmigMetadata | None = None,
    max_attempts: int = 2,
) -> tuple[Spec | None, int, str]:
    md = metadata or load_metadata()
    profiles = {
        k: {
            "rows": v.height,
            "columns": [
                {"name": c["name"], "type": c["inferred_type"], "samples": c["samples"][:8]}
                for c in profile_frame(k, v)["columns"]
            ],
        }
        for k, v in raw.items()
    }
    raw_cols = raw_columns_of(raw)
    errors = ""
    last = ""
    for attempt in range(1, max_attempts + 1):
        system, user = render(
            "propose",
            study=json.dumps(
                {
                    "studyid": study.studyid,
                    "arms": [a.model_dump() for a in study.arms],
                    "epochs": [e.model_dump() for e in study.epochs],
                },
                indent=1,
            ),
            profile=json.dumps(profiles, indent=1)[:60000],
            metadata=_metadata_text(sorted(skeleton.domains), md),
            codelists=_codelists_text(skeleton, ct, md),
            dsl=dsl_reference(),
            skeleton=dump_spec(skeleton),
            errors=errors or "(none)",
        )
        text = client.complete(system, user)
        try:
            data = _extract_yaml(text)
            spec = Spec.model_validate(data)
        except Exception as exc:
            errors = f"The previous answer was not a valid spec: {exc}"
            last = errors
            continue
        report = validate_spec(spec, raw_cols, ct, md)
        if report.ok:
            return spec, attempt, ""
        errors = "\n".join(
            f"{i.domain}.{i.variable}: {i.code} {i.message}" for i in report.errors[:40]
        )
        last = errors
    return None, max_attempts, last


def propose_spec(
    study: StudyConfig,
    raw: dict[str, pl.DataFrame],
    ct: CTPackage | None,
    client: ModelClient | None = None,
    metadata: SdtmigMetadata | None = None,
) -> ProposalResult:
    md = metadata or load_metadata()
    skeleton, cls = skeleton_spec(study, raw, ct, md)
    notes: list[str] = []
    spec = skeleton
    attempts = 0
    if client is not None:
        refined, attempts, err = refine_with_model(client, study, raw, skeleton, ct, md)
        if refined is not None:
            spec = refined
            notes.append(f"model {client.name} refined the skeleton in {attempts} attempt(s)")
        else:
            notes.append(
                f"model proposal rejected after {attempts} attempt(s); kept skeleton: {err}"
            )
    else:
        notes.append("no model configured: deterministic skeleton only, review every row")
    report = validate_spec(spec, raw_columns_of(raw), ct, md)
    return ProposalResult(spec, skeleton, cls, report, attempts, notes)
