# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""SEND dataset validation: CDISC CORE (sendig 3-1) when configured, else native checks.

Native checks are structural and approximate; they are NOT CDISC CORE rules and the report says
so. Only XPT v5 files are accepted as input.
"""

from __future__ import annotations

from collections import defaultdict
from pathlib import Path

import polars as pl

from pharmaskills._meta import VERSION
from pharmaskills.config import Settings, load_settings
from pharmaskills.sdtm import core
from pharmaskills.sdtm.metadata import load_metadata
from pharmaskills.sdtm.validate import read_xpt_dataset
from pharmaskills.validators import ValidationIssue, ValidationReport

ENGINE = "pharmaskills-native-send"
NOTE = (
    "CDISC CORE did NOT run for this report. These are PharmaSkills native structural SEND "
    "checks, not CORE rules. Configure PHARMASKILLS_CORE_PATH and re-run for submission-grade "
    "SEND conformance."
)
SEND_STANDARD = "sendig"
SEND_VERSION = "3-1"

RULES: dict[str, tuple[str, str]] = {
    "SEND-0001": ("error", "Input is not an XPT v5 file; only SAS XPORT v5 is accepted"),
    "SEND-0002": ("error", "No XPT datasets were found in the folder"),
    "SEND-0003": ("error", "DOMAIN value does not equal the dataset name"),
    "SEND-0004": ("error", "Required variable is missing"),
    "SEND-0005": ("error", "Required variable contains null values"),
    "SEND-0006": ("error", "--SEQ is not unique within the subject"),
    "SEND-0007": ("error", "SEX value is not in the controlled terminology"),
    "SEND-0008": ("warning", "Value is outside the built-in code list sanity check"),
    "SEND-0009": ("error", "Variable name is longer than 8 characters or not valid"),
    "SEND-0010": ("error", "Variable label is longer than 40 characters"),
    "SEND-0011": ("error", "Dataset could not be read as XPT"),
}

NOT_SUBJECT_LEVEL = {"TS", "TX", "TA", "TE", "TSLIST", "POOLDEF", "RELREC"}
NO_DOMAIN_COLUMN = {"POOLDEF", "RELREC", "TSLIST"}
SEQ_DOMAINS = {
    "BG", "BW", "CL", "CO", "CV", "DD", "DS", "EG", "EX", "FW", "LB", "MA", "MI", "OM", "PC",
    "PM", "PP", "PY", "RE", "SC", "TF", "TS", "TX", "VS",
}  # fmt: skip
SEX_VALUES = {"M", "F", "U", "UNDIFFERENTIATED"}
SANITY: dict[str, dict[str, set[str]]] = {
    "BW": {"BWSTRESU": {"g", "kg", "mg"}},
    "EX": {
        "EXROUTE": {
            "ORAL", "INTRAVENOUS", "SUBCUTANEOUS", "INTRAMUSCULAR", "INHALATION", "TOPICAL",
            "INTRAPERITONEAL", "INTRADERMAL", "DERMAL", "OCULAR", "RECTAL", "NASAL",
            "ORAL GAVAGE", "INTRATRACHEAL", "INTRAVITREAL",
        }
    },
}  # fmt: skip
XPT_LIMITS_NOTE = "XPT v5: variable names up to 8 characters, labels up to 40 characters."


def _add(
    acc: dict[tuple[str, str, str, str], ValidationIssue],
    rule: str,
    domain: str,
    variable: str,
    count: int = 1,
    detail: str = "",
) -> None:
    if count <= 0:
        return  # a check that found nothing is not an issue
    sev, msg = RULES[rule]
    message = msg + (f": {detail}" if detail else "")
    key = (rule, domain, variable, message)
    if key in acc:
        acc[key].count += count
    else:
        acc[key] = ValidationIssue(rule, sev, message, domain, variable, count)


def _labels(path: Path) -> dict[str, str]:
    import pyreadstat

    _, meta = pyreadstat.read_xport(str(path), metadataonly=True)
    return {
        str(n): str(lab or "")
        for n, lab in zip(meta.column_names, meta.column_labels, strict=False)
    }


def _check_dataset(
    acc: dict[tuple[str, str, str, str], ValidationIssue], name: str, df: pl.DataFrame, path: Path
) -> None:
    base = name[4:] if name.startswith("SUPP") and len(name) > 4 else name
    cols = set(df.columns)
    supp = name.startswith("SUPP")

    required = ["STUDYID"]
    if not supp and name not in NO_DOMAIN_COLUMN:
        required.append("DOMAIN")
    subject_level = base not in NOT_SUBJECT_LEVEL
    has_pool = "POOLID" in cols
    if subject_level and not has_pool:
        required.append("USUBJID")
    seq_var = f"{base}SEQ"
    needs_seq = (not supp) and base in SEQ_DOMAINS
    if needs_seq:
        required.append(seq_var)
    if name == "DM":
        required += ["SUBJID", "SEX"]
    for var in required:
        if var not in cols:
            _add(acc, "SEND-0004", name, var)
        elif df[var].null_count() > 0 or (
            df.schema[var] == pl.String and (df[var].str.strip_chars() == "").sum() > 0
        ):
            nulls = df[var].null_count() + (
                int((df[var].str.strip_chars() == "").sum()) if df.schema[var] == pl.String else 0
            )
            _add(acc, "SEND-0005", name, var, nulls)

    if "DOMAIN" in cols and not supp and name not in NO_DOMAIN_COLUMN:
        bad_dom = df.filter(pl.col("DOMAIN").is_null() | (pl.col("DOMAIN") != name)).height
        _add(acc, "SEND-0003", name, "DOMAIN", bad_dom)

    if seq_var in cols and not supp:
        keys: list[str] = [k for k in ("USUBJID", "POOLID") if k in cols] or ["STUDYID"]
        sub = df.select([*keys, seq_var]).filter(pl.col(seq_var).is_not_null())
        dup = sub.height - sub.unique().height
        _add(acc, "SEND-0006", name, seq_var, dup)

    if name == "DM" and "SEX" in cols:
        bad_sex = df.filter(pl.col("SEX").is_not_null() & ~pl.col("SEX").is_in(sorted(SEX_VALUES)))
        _add(acc, "SEND-0007", name, "SEX", bad_sex.height)
    for var, allowed in SANITY.get(base, {}).items():
        if var in cols and not supp:
            vals = df[var].drop_nulls()
            bad_n = int((~vals.is_in(sorted(allowed))).sum())
            _add(acc, "SEND-0008", name, var, bad_n)

    labels = _labels(path)
    for var in df.columns:
        if len(var) > 8 or not var.isascii() or not (var[0].isalpha() or var[0] == "_"):
            _add(acc, "SEND-0009", name, var)
    for var, label in labels.items():
        if len(label) > 40:
            _add(acc, "SEND-0010", name, var)


def native_checks(folder: Path) -> ValidationReport:
    """Native structural SEND checks over a folder of XPT files."""
    report = ValidationReport(engine=ENGINE, engine_version=VERSION, target=str(folder))
    acc: dict[tuple[str, str, str, str], ValidationIssue] = {}
    files = sorted(f for f in folder.iterdir() if f.is_file() and not f.name.startswith("."))
    xpts = [f for f in files if f.suffix.lower() == ".xpt"]
    others = [f for f in files if f.suffix.lower() != ".xpt"]
    data_like = {".csv", ".sas7bdat", ".json", ".xlsx", ".xls", ".txt", ".tsv", ".parquet", ".xml"}
    for f in others:
        if f.suffix.lower() in data_like and f.name != "define.xml":
            _add(acc, "SEND-0001", f.name, "", 1, f"{f.name} is {f.suffix.lower()}")
    if not xpts and not any(k[0] == "SEND-0001" for k in acc):
        _add(acc, "SEND-0002", "", "")
    md = load_metadata()
    counts: dict[str, int] = defaultdict(int)
    for f in xpts:
        name = f.stem.upper()
        counts[name] += 1
        try:
            ds = read_xpt_dataset(f, md)
            _check_dataset(acc, name, ds.df, f)
        except Exception as exc:  # noqa: BLE001 - corrupt or non-XPT content
            _add(acc, "SEND-0011", name, "", 1, type(exc).__name__)
    report.issues = sorted(acc.values(), key=lambda i: (i.domain, i.rule, i.variable))
    report.notes += [NOTE, XPT_LIMITS_NOTE]
    report.notes.append(f"Datasets checked: {', '.join(sorted(counts)) or 'none'}")
    return report


def validate_send_dir(folder: Path | str, settings: Settings | None = None) -> ValidationReport:
    """Validate a folder of SEND XPT datasets. Uses CORE when configured, else native checks."""
    path = Path(folder)
    if not path.is_dir():
        raise FileNotFoundError(f"not a directory: {path}")
    cfg = settings or load_settings()
    native = native_checks(path)
    gate = [i for i in native.issues if i.rule in {"SEND-0001", "SEND-0002"}]
    if gate:
        native.notes = [n for n in native.notes if n != NOTE]
        native.notes.append("CORE did not run because the input was rejected (XPT v5 only).")
        return native
    if core.find_executable(cfg.core):
        core_cfg = cfg.core.model_copy(update={"standard": SEND_STANDARD, "version": SEND_VERSION})
        try:
            report = core.run_core(core_cfg, path)
            report.target = str(path)
            report.notes.append(f"Validated with CDISC CORE ({SEND_STANDARD} {SEND_VERSION}).")
            return report
        except core.CoreUnavailable as exc:
            native.notes.append(f"CORE did not run: {exc}")
            return native
    native.notes.append(
        "No CORE executable is configured (set PHARMASKILLS_CORE_PATH or [core] executable)."
    )
    return native
