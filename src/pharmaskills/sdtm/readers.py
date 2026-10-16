# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""Read raw EDC exports (CSV, XLSX, SAS7BDAT, XPT) into all-string polars frames."""

from __future__ import annotations

from pathlib import Path

import polars as pl

RAW_SUFFIXES = {".csv", ".xlsx", ".sas7bdat", ".xpt"}


class RawReadError(ValueError):
    pass


def _normalise(df: pl.DataFrame) -> pl.DataFrame:
    """All columns as stripped strings; empty strings become null; names stripped."""
    df = df.rename({c: c.strip() for c in df.columns})
    exprs = [
        pl.when(pl.col(c).cast(pl.Utf8).str.strip_chars() == "")
        .then(None)
        .otherwise(pl.col(c).cast(pl.Utf8).str.strip_chars())
        .alias(c)
        for c in df.columns
    ]
    return df.select(exprs) if exprs else df


def read_raw_file(path: Path | str) -> pl.DataFrame:
    p = Path(path)
    suffix = p.suffix.lower()
    try:
        if suffix == ".csv":
            df = pl.read_csv(p, infer_schema=False, encoding="utf8-lossy", comment_prefix="#")
        elif suffix == ".xlsx":
            from openpyxl import load_workbook

            wb = load_workbook(p, read_only=True, data_only=True)
            rows = list(wb.active.iter_rows(values_only=True))
            if not rows:
                return pl.DataFrame()
            header = [str(h) if h is not None else f"col{i}" for i, h in enumerate(rows[0])]
            body = [[None if v is None else str(v) for v in r] for r in rows[1:]]
            df = pl.DataFrame(
                {h: [r[i] if i < len(r) else None for r in body] for i, h in enumerate(header)},
                schema=dict.fromkeys(header, pl.Utf8),
            )
        elif suffix in (".sas7bdat", ".xpt"):
            import pyreadstat

            if suffix == ".xpt":
                pdf, _ = pyreadstat.read_xport(str(p))
            else:
                pdf, _ = pyreadstat.read_sas7bdat(str(p))
            df = pl.DataFrame(
                {
                    c: [None if v is None or v != v else str(v) for v in pdf[c].tolist()]
                    for c in pdf.columns
                }
            )
        else:
            raise RawReadError(f"unsupported raw file type: {p.name}")
    except RawReadError:
        raise
    except Exception as exc:
        raise RawReadError(f"cannot read {p.name}: {exc}") from exc
    return _normalise(df)


def file_key(path: Path | str) -> str:
    return Path(path).stem.lower()


def load_raw_dir(raw_dir: Path | str) -> dict[str, pl.DataFrame]:
    """Load every raw file in a directory; the key is the lower-case file stem."""
    base = Path(raw_dir)
    if not base.is_dir():
        raise RawReadError(f"raw directory not found: {base}")
    out: dict[str, pl.DataFrame] = {}
    for p in sorted(base.iterdir()):
        if p.is_file() and p.suffix.lower() in RAW_SUFFIXES:
            key = file_key(p)
            if key in out:
                raise RawReadError(f"duplicate raw file key {key!r} ({p.name})")
            out[key] = read_raw_file(p)
    if not out:
        raise RawReadError(f"no raw files found in {base}")
    return out
