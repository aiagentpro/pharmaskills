# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""SAS XPORT v5 (transport) writer, deterministic and dependency free.

pyreadstat's writer embeds the current time and cannot be made byte-identical, so the format is
written here directly (SAS technical note TS-140). Round-trip is verified with pyreadstat in tests.
"""

from __future__ import annotations

import math
import struct
from datetime import datetime
from pathlib import Path
from typing import Any

import polars as pl

RECORD = 80
NAMESTR_SIZE = 140
MAX_NAME = 8
MAX_LABEL = 40
MAX_CHAR = 200
SAS_VERSION = "9.4"
SAS_OS = "PSK"


class XptError(ValueError):
    pass


def ieee_to_ibm(value: float) -> bytes:
    """Encode a float as an 8-byte IBM mainframe float (big endian)."""
    if value == 0.0:
        return b"\x00" * 8
    sign = 0
    x = value
    if x < 0:
        sign = 0x80
        x = -x
    if math.isnan(x) or math.isinf(x):
        return b"\x2e" + b"\x00" * 7
    mant, exp2 = math.frexp(x)
    exp16 = math.ceil(exp2 / 4)
    frac = mant * 2.0 ** (exp2 - 4 * exp16)
    m = int(round(frac * 2**56))
    if m >= 2**56:
        m >>= 4
        exp16 += 1
    char = exp16 + 64
    if not 0 <= char <= 127:
        raise XptError(f"value {value} out of IBM float range")
    return bytes([sign | char]) + m.to_bytes(7, "big")


def ibm_to_ieee(data: bytes) -> float | None:
    """Decode 8 IBM bytes; ``None`` for SAS missing values."""
    if data[1:] == b"\x00" * 7 and data[0] in (0x2E, 0x5F, *range(0x41, 0x5B)):
        return None
    if data == b"\x00" * 8:
        return 0.0
    sign = -1.0 if data[0] & 0x80 else 1.0
    exp = (data[0] & 0x7F) - 64
    mant = int.from_bytes(data[1:], "big") / 2**56
    return sign * mant * 16.0**exp


def _pad(text: str, width: int) -> bytes:
    return text.encode("ascii")[:width].ljust(width, b" ")


def _sas_datetime(stamp: str) -> str:
    dt = datetime.fromisoformat(stamp)
    return dt.strftime("%d%b%y:%H:%M:%S").upper()


def _ascii(value: str, where: str) -> bytes:
    try:
        return value.encode("ascii")
    except UnicodeEncodeError as exc:
        raise XptError(f"non-ASCII character in {where}: {value!r}") from exc


def write_xpt(
    df: pl.DataFrame,
    path: Path | str,
    name: str,
    label: str,
    column_labels: dict[str, str],
    stamp: str = "2000-01-01T00:00:00",
) -> Path:
    """Write one dataset as XPORT v5. Numeric columns become 8-byte numerics, others character."""
    if len(name) > MAX_NAME:
        raise XptError(f"dataset name {name!r} longer than {MAX_NAME}")
    dt = _sas_datetime(stamp)
    cols = df.columns
    for c in cols:
        if len(c) > MAX_NAME:
            raise XptError(f"variable name {c!r} longer than {MAX_NAME}")
        if not c.isascii() or not (c[0].isalpha() or c[0] == "_"):
            raise XptError(f"invalid variable name {c!r}")
    numeric = {c: df.schema[c].is_numeric() for c in cols}
    lengths: dict[str, int] = {}
    for c in cols:
        if numeric[c]:
            lengths[c] = 8
        else:
            longest = max((len(str(v)) for v in df[c].to_list() if v is not None), default=1)
            lengths[c] = max(1, min(MAX_CHAR, longest))
            if longest > MAX_CHAR:
                raise XptError(f"{c} has values longer than {MAX_CHAR} characters")

    out = bytearray()
    star = "HEADER RECORD*******"
    out += _pad(star + "LIBRARY HEADER RECORD!!!!!!!" + "0" * 30, RECORD)
    out += _pad(f"SAS     SAS     SASLIB  {SAS_VERSION:<8}{SAS_OS:<8}{'':<24}{dt}", RECORD)
    out += _pad(f"{dt}", RECORD)
    out += _pad(star + "MEMBER  HEADER RECORD!!!!!!!" + "000000000000000001600000000140", RECORD)
    out += _pad(star + "DSCRPTR HEADER RECORD!!!!!!!" + "0" * 30, RECORD)
    out += _pad(f"SAS     {name.upper():<8}SASDATA {SAS_VERSION:<8}{SAS_OS:<8}{'':<24}{dt}", RECORD)
    out += _pad(f"{dt}{'':<16}{label[:MAX_LABEL]:<40}{'':<8}", RECORD)
    out += _pad(star + "NAMESTR HEADER RECORD!!!!!!!" + f"000000{len(cols):04d}" + "0" * 20, RECORD)

    namestrs = bytearray()
    pos = 0
    for i, c in enumerate(cols, start=1):
        lab = column_labels.get(c, c)[:MAX_LABEL]
        namestrs += struct.pack(
            ">hhhh8s40s8shhh2s8shhl52s",
            1 if numeric[c] else 2,
            0,
            lengths[c],
            i,
            _pad(c, 8),
            _pad(_ascii(lab, f"label of {c}").decode("ascii"), 40),
            _pad("", 8),
            0,
            0,
            0,
            b"  ",
            _pad("", 8),
            0,
            0,
            pos,
            b"\x00" * 52,
        )
        pos += lengths[c]
    out += namestrs
    out += b" " * ((-len(namestrs)) % RECORD)
    out += _pad(star + "OBS     HEADER RECORD!!!!!!!" + "0" * 30, RECORD)

    obs = bytearray()
    columns: list[list[Any]] = [df[c].to_list() for c in cols]
    for r in range(df.height):
        for ci, c in enumerate(cols):
            v = columns[ci][r]
            if numeric[c]:
                obs += b"\x2e" + b"\x00" * 7 if v is None else ieee_to_ibm(float(v))
            else:
                text = "" if v is None else str(v)
                obs += _ascii(text, f"{c} row {r + 1}").ljust(lengths[c], b" ")
    out += obs
    out += b" " * ((-len(obs)) % RECORD)

    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(bytes(out))
    return p
