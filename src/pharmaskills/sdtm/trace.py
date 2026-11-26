# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""Record-level traceability: every SDTM record back to the raw file and row it came from."""

from __future__ import annotations

from pathlib import Path

import polars as pl

from pharmaskills.history import safe_write_text
from pharmaskills.sdtm.engine import FILE_COL, ROW_COL, BuildResult, Dataset

TRACE_COLUMNS = ["raw_file", "raw_row", "domain", "usubjid", "seq", "qnam"]
_SCHEMA: dict[str, pl.DataType | type[pl.DataType]] = {
    "raw_file": pl.Utf8,
    "raw_row": pl.Int64,
    "domain": pl.Utf8,
    "usubjid": pl.Utf8,
    "seq": pl.Int64,
    "qnam": pl.Utf8,
}
_SORT = ["domain", "usubjid", "seq", "qnam", "raw_file", "raw_row"]


def _empty() -> pl.DataFrame:
    return pl.DataFrame(schema=_SCHEMA)


def _seq_column(ds: Dataset) -> str | None:
    for c in (f"{ds.name}SEQ", "TSSEQ"):
        if ds.lineage is not None and c in ds.lineage.columns:
            return c
    return None


def _parent_lineage(result: BuildResult, ds: Dataset) -> Dataset | None:
    parent = result.datasets.get(ds.domain)
    if parent is None or parent.lineage is None or parent.supp:
        return None
    return parent


def _standard_rows(ds: Dataset) -> pl.DataFrame:
    n = ds.df.height
    lin = ds.lineage
    if lin is None or lin.height != n:
        return pl.DataFrame(
            {
                "raw_file": [None] * n,
                "raw_row": [None] * n,
                "domain": [ds.name] * n,
                "usubjid": ds.df["USUBJID"].to_list() if "USUBJID" in ds.df.columns else [None] * n,
                "seq": [None] * n,
                "qnam": [None] * n,
            },
            schema=_SCHEMA,
        )
    seq_col = _seq_column(ds)
    usubjid = lin["USUBJID"] if "USUBJID" in lin.columns else pl.Series([None] * n, dtype=pl.Utf8)
    seq = (
        lin[seq_col].cast(pl.Int64, strict=False)
        if seq_col
        else pl.Series([None] * n, dtype=pl.Int64)
    )
    return pl.DataFrame(
        {
            "raw_file": lin[FILE_COL].cast(pl.Utf8),
            "raw_row": lin[ROW_COL].cast(pl.Int64, strict=False),
            "domain": pl.Series([ds.name] * n, dtype=pl.Utf8),
            "usubjid": usubjid.cast(pl.Utf8),
            "seq": seq,
            "qnam": pl.Series([None] * n, dtype=pl.Utf8),
        },
        schema=_SCHEMA,
    )


def _supp_rows(result: BuildResult, ds: Dataset) -> pl.DataFrame:
    """One row per (SUPP record, parent raw row); unmatched records keep null raw fields."""
    base = (
        ds.df.select(
            pl.col("USUBJID").cast(pl.Utf8).alias("usubjid"),
            pl.col("IDVARVAL").cast(pl.Int64, strict=False).alias("seq"),
            pl.col("QNAM").cast(pl.Utf8).alias("qnam"),
        )
        if ds.df.height
        else pl.DataFrame(schema={"usubjid": pl.Utf8, "seq": pl.Int64, "qnam": pl.Utf8})
    )
    base = base.with_row_index("_i")
    parent = _parent_lineage(result, ds)
    if parent is None or parent.lineage is None or "USUBJID" not in parent.lineage.columns:
        joined = base.with_columns(
            pl.lit(None, dtype=pl.Utf8).alias("raw_file"),
            pl.lit(None, dtype=pl.Int64).alias("raw_row"),
        )
    else:
        lin = parent.lineage
        seq_col = _seq_column(parent)
        keys = ["usubjid"]
        sel = [
            pl.col("USUBJID").cast(pl.Utf8).alias("usubjid"),
            pl.col(FILE_COL).cast(pl.Utf8).alias("raw_file"),
            pl.col(ROW_COL).cast(pl.Int64, strict=False).alias("raw_row"),
        ]
        if parent.name != "DM" and seq_col is not None:
            keys.append("seq")
            sel.append(pl.col(seq_col).cast(pl.Int64, strict=False).alias("seq"))
        right = lin.select(sel).unique(maintain_order=True)
        joined = base.join(right, on=keys, how="left")
    joined = joined.sort("_i", maintain_order=True).drop("_i")
    return joined.with_columns(pl.lit(ds.name).alias("domain")).select(TRACE_COLUMNS)


def build_traceability(result: BuildResult) -> pl.DataFrame:
    """Trace every SDTM record (incl. SUPP records) to raw file and 1-based raw row."""
    frames: list[pl.DataFrame] = []
    for name in sorted(result.datasets):
        ds = result.datasets[name]
        frames.append(_supp_rows(result, ds) if ds.supp else _standard_rows(ds))
    frames = [f.select(TRACE_COLUMNS).cast(_SCHEMA) for f in frames]  # type: ignore[arg-type]
    if not frames:
        return _empty()
    return pl.concat(frames).sort(_SORT, nulls_last=True, maintain_order=True)


def write_traceability(df: pl.DataFrame, path: Path | str) -> Path:
    """Write the traceability table as deterministic CSV (LF line endings)."""
    text = df.write_csv(line_terminator="\n")
    return safe_write_text(path, text)


def verify_traceability(result: BuildResult) -> list[str]:
    """Problems that stop a record from tracing to a raw row; empty means fully traceable."""
    problems: list[str] = []
    for name in sorted(result.datasets):
        ds = result.datasets[name]
        n = ds.df.height
        if n == 0:
            continue
        if ds.supp:
            parent = _parent_lineage(result, ds)
            if parent is None:
                problems.append(f"{name}: parent dataset {ds.domain} with lineage not found")
                continue
            t = _supp_rows(result, ds)
            bad = t.filter(pl.col("raw_file").is_null())
            for r in bad.head(5).iter_rows(named=True):
                problems.append(
                    f"{name}: {r['qnam']} for {r['usubjid']} seq {r['seq']} "
                    f"has no parent record in {ds.domain}"
                )
            if bad.height > 5:
                problems.append(f"{name}: {bad.height - 5} further SUPP records without parent")
            continue
        lin = ds.lineage
        if lin is None:
            problems.append(f"{name}: {n} records without lineage")
        elif lin.height != n:
            problems.append(f"{name}: lineage has {lin.height} rows for {n} records")
        else:
            missing = lin.filter(pl.col(FILE_COL).is_null() | pl.col(ROW_COL).is_null()).height
            if missing:
                problems.append(f"{name}: {missing} records without lineage")
    return problems
