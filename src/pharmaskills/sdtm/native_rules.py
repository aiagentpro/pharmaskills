# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""PharmaSkills native conformance checks for SDTM datasets (offline, deterministic).

These are NOT CDISC CORE rules. They cover the structural and terminology checks that can be
verified from the datasets, the SDTMIG metadata and the controlled terminology alone, and every
report says which engine produced it. Use CDISC CORE for submission-grade validation.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass

from pharmaskills._meta import VERSION
from pharmaskills.ct.loader import CTPackage
from pharmaskills.sdtm import dates
from pharmaskills.sdtm.engine import Dataset
from pharmaskills.sdtm.metadata import SdtmigMetadata, load_metadata
from pharmaskills.validators import ValidationIssue, ValidationReport

ENGINE = "pharmaskills-native"
NOTE = (
    "Produced by the PharmaSkills native conformance checks, not by CDISC CORE. "
    "Run CDISC CORE for submission-grade validation."
)

RULES: dict[str, tuple[str, str]] = {
    "PSK-0001": ("error", "Required variable is missing from the dataset"),
    "PSK-0002": ("warning", "Expected variable is missing from the dataset"),
    "PSK-0003": ("error", "Required variable contains null values"),
    "PSK-0004": ("error", "Variable is not defined in the SDTMIG domain; use SUPP--"),
    "PSK-0005": ("error", "Value is not in the controlled terminology codelist"),
    "PSK-0006": ("error", "DOMAIN value does not match the dataset name"),
    "PSK-0007": ("error", "USUBJID is not present in DM"),
    "PSK-0008": ("error", "--SEQ is missing or not unique within USUBJID"),
    "PSK-0009": ("error", "Date/time value is not valid ISO 8601"),
    "PSK-0010": ("error", "Name or label exceeds the XPT v5 length limits"),
    "PSK-0011": ("error", "Start date/time is after end date/time"),
    "PSK-0012": ("error", "Study day is inconsistent with the date and RFSTDTC"),
    "PSK-0013": ("warning", "Duplicate records on the domain key variables"),
    "PSK-0014": ("error", "Character value contains non-ASCII characters"),
    "PSK-0015": ("error", "Supplemental qualifier record is not valid"),
    "PSK-0016": ("warning", "Variable order differs from the SDTMIG order"),
    "PSK-0017": ("error", "Variable type does not match the SDTMIG type"),
    "PSK-0018": ("warning", "Standardised numeric result has no standard unit"),
    "PSK-0019": ("error", "Character value is longer than 200 characters"),
    "PSK-0020": ("error", "More than one DM record for a subject"),
    "PSK-0021": ("warning", "Value is not in the extensible codelist (sponsor extension, review)"),
    "PSK-0022": ("info", "Expected variable not collected; justification recorded in the spec"),
}


@dataclass
class _Acc:
    rule: str
    domain: str
    variable: str
    message: str
    count: int = 0


class _Collector:
    def __init__(self) -> None:
        self.acc: dict[tuple[str, str, str, str], _Acc] = {}

    def add(self, rule: str, domain: str, variable: str, count: int = 1, detail: str = "") -> None:
        if count <= 0:
            return
        msg = RULES[rule][1] + (f": {detail}" if detail else "")
        key = (rule, domain, variable, msg)
        entry = self.acc.get(key)
        if entry is None:
            self.acc[key] = _Acc(rule, domain, variable, msg, count)
        else:
            entry.count += count

    def issues(self) -> list[ValidationIssue]:
        return [
            ValidationIssue(
                rule=a.rule,
                severity=RULES[a.rule][0],
                message=a.message,
                domain=a.domain,
                variable=a.variable,
                count=a.count,
            )
            for a in sorted(
                self.acc.values(), key=lambda x: (x.rule, x.domain, x.variable, x.message)
            )
        ]


def _is_dtc(name: str) -> bool:
    return name.endswith("DTC")


def validate_native(
    datasets: dict[str, Dataset],
    ct: CTPackage | None = None,
    metadata: SdtmigMetadata | None = None,
    justified: dict[str, dict[str, str]] | None = None,
) -> ValidationReport:
    md = metadata or load_metadata()
    col = _Collector()
    dm = datasets.get("DM")
    dm_subjects: set[str] = set()
    ref: dict[str, str | None] = {}
    if dm is not None and "USUBJID" in dm.df.columns:
        dm_subjects = {u for u in dm.df["USUBJID"].to_list() if u is not None}
        if "RFSTDTC" in dm.df.columns:
            ref = dict(zip(dm.df["USUBJID"].to_list(), dm.df["RFSTDTC"].to_list(), strict=True))
        counts: dict[str, int] = defaultdict(int)
        for u in dm.df["USUBJID"].to_list():
            if u is not None:
                counts[u] += 1
        col.add("PSK-0020", "DM", "USUBJID", sum(1 for c in counts.values() if c > 1))

    for name in sorted(datasets):
        ds = datasets[name]
        if ds.supp:
            _check_supp(col, ds, datasets)
            _check_lengths(col, name, ds)
            continue
        meta = md.domain(ds.domain)
        if meta is None:
            continue
        _check_domain(
            col, ds, meta.names(), md, ct, dm_subjects, ref, (justified or {}).get(name, {})
        )
        _check_lengths(col, name, ds)
    report = ValidationReport(engine=ENGINE, engine_version=VERSION, target="datasets")
    report.issues = col.issues()
    return report


def _check_lengths(col: _Collector, name: str, ds: Dataset) -> None:
    if len(name) > 8:
        col.add("PSK-0010", name, "", detail=f"dataset name {name!r} longer than 8")
    for c in ds.df.columns:
        if len(c) > 8:
            col.add("PSK-0010", name, c, detail="variable name longer than 8")
        if ds.df.schema[c].is_numeric():
            continue
        values = [v for v in ds.df[c].to_list() if v is not None]
        col.add("PSK-0014", name, c, sum(1 for v in values if not str(v).isascii()))
        col.add("PSK-0019", name, c, sum(1 for v in values if len(str(v)) > 200))


def _check_domain(
    col: _Collector,
    ds: Dataset,
    order: list[str],
    md: SdtmigMetadata,
    ct: CTPackage | None,
    dm_subjects: set[str],
    ref: dict[str, str | None],
    justified: dict[str, str],
) -> None:
    name = ds.domain
    meta = md.domain(name)
    assert meta is not None
    df = ds.df
    cols = set(df.columns)
    for v in meta.required():
        if v not in cols:
            col.add("PSK-0001", name, v)
        else:
            nulls = df[v].null_count()
            if not df.schema[v].is_numeric():
                nulls += sum(1 for x in df[v].to_list() if x == "")
            col.add("PSK-0003", name, v, nulls)
    for v in meta.expected():
        if v not in cols:
            if v in justified:
                col.add("PSK-0022", name, v, detail=justified[v])
            else:
                col.add("PSK-0002", name, v)
    for c in df.columns:
        vm = meta.var(c)
        if vm is None:
            col.add("PSK-0004", name, c)
            continue
        if vm.is_num != df.schema[c].is_numeric():
            col.add("PSK-0017", name, c)
        if vm.codelist and ct is not None and not vm.is_num:
            cl = ct.codelist(vm.codelist)
            if cl is not None:
                bad = sum(1 for v in df[c].to_list() if v is not None and str(v) not in cl.terms)
                if bad:
                    detail = f"{cl.code} {cl.name}"
                    col.add("PSK-0021" if cl.extensible else "PSK-0005", name, c, bad, detail)
    # DOMAIN
    if "DOMAIN" in cols:
        col.add("PSK-0006", name, "DOMAIN", sum(1 for v in df["DOMAIN"].to_list() if v != name))
    # subjects exist in DM
    if "USUBJID" in cols and dm_subjects and name != "DM":
        col.add(
            "PSK-0007",
            name,
            "USUBJID",
            sum(1 for u in df["USUBJID"].to_list() if u is not None and u not in dm_subjects),
        )
    # SEQ uniqueness
    seq = f"{name}SEQ"
    if seq in cols and "USUBJID" in cols:
        seen: set[tuple[object, object]] = set()
        dupes = 0
        for u, s in zip(df["USUBJID"].to_list(), df[seq].to_list(), strict=True):
            if s is None or (u, s) in seen:
                dupes += 1
            seen.add((u, s))
        col.add("PSK-0008", name, seq, dupes)
    # dates
    for c in df.columns:
        if _is_dtc(c):
            bad = sum(
                1 for v in df[c].to_list() if v is not None and not dates.is_valid_iso(str(v))
            )
            col.add("PSK-0009", name, c, bad)
    prefix = name[:2]
    st, en = f"{prefix}STDTC", f"{prefix}ENDTC"
    if st in cols and en in cols:
        late = 0
        for s, e in zip(df[st].to_list(), df[en].to_list(), strict=True):
            cmp = dates.compare_iso(s, e)
            if cmp is not None and cmp > 0:
                late += 1
        col.add("PSK-0011", name, st, late)
    # study day consistency
    if "USUBJID" in cols:
        for dtc_name in [c for c in df.columns if _is_dtc(c) and not c.startswith("RF")]:
            dy_name = dtc_name[:-3] + "DY"
            if dy_name not in cols:
                continue
            wrong = 0
            for u, d, y in zip(
                df["USUBJID"].to_list(), df[dtc_name].to_list(), df[dy_name].to_list(), strict=True
            ):
                want = dates.study_day(d, ref.get(u))
                if want != (None if y is None else int(y)):
                    wrong += 1
            col.add("PSK-0012", name, dy_name, wrong)
    # duplicate keys
    keys = [k for k in meta.keys if k in cols]
    if len(keys) >= 3 and df.height:
        counts: dict[tuple[object, ...], int] = defaultdict(int)
        for row in df.select(keys).iter_rows():
            counts[row] += 1
        col.add("PSK-0013", name, ",".join(keys), sum(c - 1 for c in counts.values() if c > 1))
    # variable order
    present = [c for c in order if c in cols]
    actual = [c for c in df.columns if c in order]
    if present != actual:
        col.add("PSK-0016", name, "")
    # units for numeric standard results
    for c in df.columns:
        if c.endswith("STRESN"):
            unit = c[:-1] + "U"
            if unit in cols:
                missing = sum(
                    1
                    for n, u in zip(df[c].to_list(), df[unit].to_list(), strict=True)
                    if n is not None and u is None
                )
                col.add("PSK-0018", name, unit, missing)


def _check_supp(col: _Collector, ds: Dataset, datasets: dict[str, Dataset]) -> None:
    df = ds.df
    name = ds.name
    parent = datasets.get(ds.domain)
    for v in (
        "STUDYID",
        "RDOMAIN",
        "USUBJID",
        "IDVAR",
        "IDVARVAL",
        "QNAM",
        "QLABEL",
        "QVAL",
        "QORIG",
    ):
        if v not in df.columns:
            col.add("PSK-0001", name, v)
    if df.height == 0 or "QNAM" not in df.columns:
        return
    col.add(
        "PSK-0015",
        name,
        "QNAM",
        sum(1 for q in df["QNAM"].to_list() if q is None or len(q) > 8),
        detail="QNAM missing or longer than 8",
    )
    col.add("PSK-0006", name, "RDOMAIN", sum(1 for r in df["RDOMAIN"].to_list() if r != ds.domain))
    if parent is None:
        col.add("PSK-0015", name, "RDOMAIN", df.height, detail="parent domain dataset not found")
        return
    idvar_set = {v for v in df["IDVAR"].to_list() if v}
    for idvar in idvar_set:
        if idvar not in parent.df.columns:
            col.add("PSK-0015", name, "IDVAR", detail=f"{idvar} not in {parent.name}")
            continue
        wanted = {
            (u, v)
            for u, i, v in zip(
                df["USUBJID"].to_list(),
                df["IDVAR"].to_list(),
                df["IDVARVAL"].to_list(),
                strict=True,
            )
            if i == idvar
        }
        have = {
            (u, str(int(s)) if isinstance(s, float) and s == int(s) else str(s))
            for u, s in zip(parent.df["USUBJID"].to_list(), parent.df[idvar].to_list(), strict=True)
        }
        col.add(
            "PSK-0015",
            name,
            "IDVARVAL",
            len(wanted - have),
            detail=f"IDVARVAL without a parent {parent.name} record",
        )
    subjects = set(parent.df["USUBJID"].to_list()) if "USUBJID" in parent.df.columns else set()
    col.add(
        "PSK-0007", name, "USUBJID", sum(1 for u in df["USUBJID"].to_list() if u not in subjects)
    )
