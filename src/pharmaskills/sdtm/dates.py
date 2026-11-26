# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""ISO 8601 handling for SDTM: parse raw dates (incl. partial), study day, comparisons."""

from __future__ import annotations

import re
from datetime import date, datetime

_MONTHS = {
    m: i
    for i, m in enumerate(
        ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"], 1
    )
}
_UNKNOWN_TOKENS = {"UN", "UNK", "UNKNOWN", "UNKN", "NK", "--", "??", "XX", "XXX"}
_ISO_PARTIAL = re.compile(r"^(\d{4})(?:-(\d{2})(?:-(\d{2})(?:T(\d{2}):(\d{2})(?::(\d{2}))?)?)?)?$")


class DateParseError(ValueError):
    pass


def _fmt_tokens(fmt: str) -> list[str]:
    return re.findall(r"%[a-zA-Z]|[^%]+", fmt)


def parse_with_format(text: str, fmt: str) -> tuple[int | None, int | None, int | None] | None:
    """Parse ``text`` with a strptime-like ``fmt`` allowing unknown tokens (``UN``, ``UNK``).

    Supported directives: %d %m %b %B %y %Y. Returns (year, month, day) with None for unknown
    parts, or None when the text does not fit the format.
    """
    regex = ""
    order: list[str] = []
    for tok in _fmt_tokens(fmt):
        if tok == "%d":
            regex += r"(\d{1,2}|[A-Za-z?-]{2,3})"
            order.append("d")
        elif tok == "%m":
            regex += r"(\d{1,2}|[A-Za-z?-]{2,3})"
            order.append("m")
        elif tok in ("%b", "%B"):
            regex += r"([A-Za-z]{3,9}|[?-]{2,3})"
            order.append("b")
        elif tok == "%Y":
            regex += r"(\d{4}|[A-Za-z?-]{2,4})"
            order.append("Y")
        elif tok == "%y":
            regex += r"(\d{2})"
            order.append("y")
        else:
            regex += re.escape(tok)
    m = re.fullmatch(regex, text.strip())
    if not m:
        return None
    year = month = day = None
    for kind, raw in zip(order, m.groups(), strict=True):
        up = raw.upper()
        unknown = up in _UNKNOWN_TOKENS
        if kind == "d":
            if unknown:
                continue
            if not raw.isdigit():
                return None
            day = int(raw)
        elif kind == "m":
            if unknown:
                continue
            if not raw.isdigit():
                return None
            month = int(raw)
        elif kind == "b":
            if unknown:
                continue
            key = up[:3]
            if key not in _MONTHS:
                return None
            month = _MONTHS[key]
        elif kind == "Y":
            if unknown:
                continue
            if not raw.isdigit():
                return None
            year = int(raw)
        elif kind == "y":
            yy = int(raw)
            year = 2000 + yy if yy < 70 else 1900 + yy
    return year, month, day


def to_iso(year: int | None, month: int | None, day: int | None) -> str | None:
    """Render a possibly partial date; reject impossible calendar dates and gaps."""
    if year is None:
        return None
    if month is None:
        return f"{year:04d}" if day is None else None
    if not 1 <= month <= 12:
        return None
    if day is None:
        return f"{year:04d}-{month:02d}"
    try:
        date(year, month, day)
    except ValueError:
        return None
    return f"{year:04d}-{month:02d}-{day:02d}"


def parse_date_value(text: str | None, formats: list[str]) -> str | None:
    """First format that fits wins. Already-ISO text (full or partial) is accepted as is."""
    if text is None:
        return None
    s = str(text).strip()
    if not s:
        return None
    for fmt in formats:
        parts = parse_with_format(s, fmt)
        if parts is not None:
            iso = to_iso(*parts)
            if iso is not None:
                return iso
    iso_m = _ISO_PARTIAL.match(s)
    if iso_m and to_iso(
        int(iso_m.group(1)),
        int(iso_m.group(2)) if iso_m.group(2) else None,
        int(iso_m.group(3)) if iso_m.group(3) else None,
    ):
        return s[:10] if "T" in s else s
    return None


def parse_time(text: str | None) -> str | None:
    if text is None:
        return None
    s = str(text).strip()
    m = re.fullmatch(r"(\d{1,2}):(\d{2})(?::(\d{2}))?", s)
    if not m:
        return None
    hh, mm = int(m.group(1)), int(m.group(2))
    if hh > 23 or mm > 59:
        return None
    ss = m.group(3)
    return f"{hh:02d}:{mm:02d}" + (f":{int(ss):02d}" if ss else "")


def combine_date_time(iso_date: str | None, time_text: str | None) -> str | None:
    if iso_date is None:
        return None
    t = parse_time(time_text)
    if t is not None and len(iso_date) == 10:
        return f"{iso_date}T{t}"
    return iso_date


def full_date(iso: str | None) -> date | None:
    """Return a date only when ``iso`` carries year, month and day (time ignored)."""
    if not iso or len(iso) < 10:
        return None
    try:
        return date.fromisoformat(iso[:10])
    except ValueError:
        return None


def study_day(dtc: str | None, ref: str | None) -> int | None:
    """SDTM study day: no day 0. Needs complete dates for both ``dtc`` and ``ref``."""
    d, r = full_date(dtc), full_date(ref)
    if d is None or r is None:
        return None
    delta = (d - r).days
    return delta + 1 if delta >= 0 else delta


def days_between(start: str | None, end: str | None) -> int | None:
    a, b = full_date(start), full_date(end)
    if a is None or b is None:
        return None
    return (b - a).days


def years_between(start: str | None, end: str | None) -> int | None:
    a, b = full_date(start), full_date(end)
    if a is None or b is None:
        return None
    years = b.year - a.year
    if (b.month, b.day) < (a.month, a.day):
        years -= 1
    return years


def is_valid_iso(value: str) -> bool:
    """Accepts full or partial ISO 8601 date, with optional time."""
    m = _ISO_PARTIAL.match(value)
    if not m:
        return False
    y, mo, d = m.group(1), m.group(2), m.group(3)
    return to_iso(int(y), int(mo) if mo else None, int(d) if d else None) is not None and (
        m.group(4) is None or (int(m.group(4)) < 24 and int(m.group(5) or 0) < 60)
    )


def iso_sort_key(value: str | None) -> tuple[int, str]:
    """Sort key: missing sorts last; partial dates sort before full dates with that prefix."""
    return (1, "") if not value else (0, value)


def compare_iso(a: str | None, b: str | None) -> int | None:
    """Compare on the common precision; None when either side is missing."""
    if not a or not b:
        return None
    n = min(len(a), len(b), 10)
    pa, pb = a[:n], b[:n]
    return (pa > pb) - (pa < pb)


def parse_datetime(value: str) -> datetime | None:
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return None
