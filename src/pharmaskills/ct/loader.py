# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""CDISC controlled terminology: parse the NCI EVS tab-delimited package, cache and look up.

Source: NCI EVS CDISC terminology distribution. File format (tab delimited, header row)::

    Code, Codelist Code, Codelist Extensible (Yes/No), Codelist Name,
    CDISC Submission Value, CDISC Synonym(s), CDISC Definition, NCI Preferred Term

Codelist rows have an empty ``Codelist Code``; term rows point at their parent codelist.
"""

from __future__ import annotations

import csv
import hashlib
import json
from dataclasses import dataclass, field
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Any

import httpx

from pharmaskills._meta import USER_AGENT
from pharmaskills.config import Settings

EVS_LATEST_URL = "https://evs.nci.nih.gov/ftp1/CDISC/SDTM/SDTM%20Terminology.txt"
EVS_ARCHIVE_URL = (
    "https://evs.nci.nih.gov/ftp1/CDISC/SDTM/Archive/SDTM%20Terminology%20{version}.txt"
)
PACKAGE_FILE = "sdtm_terminology.txt"
META_FILE = "meta.json"
_REQUIRED_HEADERS = ("Code", "Codelist Code", "CDISC Submission Value")


class CTError(RuntimeError):
    """Controlled terminology is unavailable or malformed."""


@dataclass
class Term:
    code: str
    submission_value: str
    synonyms: tuple[str, ...] = ()
    definition: str = ""
    preferred_term: str = ""


@dataclass
class Codelist:
    code: str
    name: str
    submission_value: str
    extensible: bool
    terms: dict[str, Term] = field(default_factory=dict)

    def values(self) -> list[str]:
        return list(self.terms)


@dataclass
class LookupHit:
    codelist_code: str
    codelist_submission: str
    term_code: str
    submission_value: str
    match: str  # exact | case-insensitive | synonym


@dataclass
class CTPackage:
    version: str
    codelists: dict[str, Codelist]
    source: str = ""
    sha256: str = ""

    def by_submission(self, name: str) -> Codelist | None:
        for cl in self.codelists.values():
            if cl.submission_value.upper() == name.upper():
                return cl
        return None

    def codelist(self, key: str) -> Codelist | None:
        """Resolve by C-code (``C66769``) or by submission name (``AESEV`` is not a codelist
        name in CT; ``SEX`` and ``NY`` are)."""
        return self.codelists.get(key) or self.by_submission(key)

    def lookup(self, text: str, codelist: str | None = None) -> list[LookupHit]:
        wanted = self.codelist(codelist) if codelist else None
        if codelist and wanted is None:
            return []
        hits: list[LookupHit] = []
        low = text.strip().lower()
        for cl in [wanted] if wanted else self.codelists.values():
            assert cl is not None
            for term in cl.terms.values():
                kind = ""
                if term.submission_value == text:
                    kind = "exact"
                elif term.submission_value.lower() == low:
                    kind = "case-insensitive"
                elif any(s.lower() == low for s in term.synonyms):
                    kind = "synonym"
                if kind:
                    hits.append(
                        LookupHit(
                            cl.code, cl.submission_value, term.code, term.submission_value, kind
                        )
                    )
        order = {"exact": 0, "case-insensitive": 1, "synonym": 2}
        return sorted(hits, key=lambda h: (order[h.match], h.codelist_code))

    def validate_values(self, codelist: str, values: list[str]) -> dict[str, Any]:
        cl = self.codelist(codelist)
        if cl is None:
            raise CTError(f"codelist {codelist!r} not found in CT {self.version}")
        allowed = set(cl.terms)
        invalid = sorted({v for v in values if v not in allowed})
        return {
            "codelist": cl.code,
            "name": cl.name,
            "extensible": cl.extensible,
            "invalid": invalid,
            "ok": not invalid,
            "checked": len(values),
        }


def parse_package(path: Path | str, version: str = "") -> CTPackage:
    p = Path(path)
    raw = p.read_bytes()
    with p.open(encoding="utf-8", newline="") as fh:
        reader = csv.reader(fh, delimiter="\t")
        try:
            header = next(reader)
        except StopIteration as exc:
            raise CTError(f"{p} is empty") from exc
        if not all(h in header for h in _REQUIRED_HEADERS):
            raise CTError(f"{p} is not a CDISC CT package: header {header[:4]}")
        idx = {h: i for i, h in enumerate(header)}
        codelists: dict[str, Codelist] = {}
        terms: list[list[str]] = []
        for row in reader:
            if len(row) < len(header):
                row = row + [""] * (len(header) - len(row))
            if row[idx["Codelist Code"]] == "":
                codelists[row[idx["Code"]]] = Codelist(
                    code=row[idx["Code"]],
                    name=row[idx.get("Codelist Name", 3)],
                    submission_value=row[idx["CDISC Submission Value"]],
                    extensible=row[idx["Codelist Extensible (Yes/No)"]].strip().lower() == "yes",
                )
            else:
                terms.append(row)
    for row in terms:
        cl = codelists.get(row[idx["Codelist Code"]])
        if cl is None:
            continue
        syn = row[idx.get("CDISC Synonym(s)", 5)]
        value = row[idx["CDISC Submission Value"]]
        cl.terms[value] = Term(
            code=row[idx["Code"]],
            submission_value=value,
            synonyms=tuple(s.strip() for s in syn.split(";") if s.strip()),
            definition=row[idx.get("CDISC Definition", 6)],
            preferred_term=row[idx.get("NCI Preferred Term", 7)],
        )
    return CTPackage(
        version=version or "unversioned",
        codelists=codelists,
        source=str(p),
        sha256=hashlib.sha256(raw).hexdigest(),
    )


def ct_cache_root(settings: Settings) -> Path:
    return settings.resolved_cache_dir() / "ct"


def list_cached_versions(settings: Settings) -> list[str]:
    root = ct_cache_root(settings)
    if not root.is_dir():
        return []
    return sorted(p.name for p in root.iterdir() if (p / PACKAGE_FILE).is_file())


def load_cached(settings: Settings, version: str | None = None) -> CTPackage:
    """Load a cached CT version; ``None`` picks the configured version, else the newest cached."""
    versions = list_cached_versions(settings)
    wanted = version or settings.sdtm.ct_version or (versions[-1] if versions else "")
    if not wanted or wanted not in versions:
        raise CTError(
            f"CT version {wanted or '(none)'} is not cached; cached: {versions or 'none'}. "
            "Run `pharmaskills ct sync`."
        )
    return parse_package(ct_cache_root(settings) / wanted / PACKAGE_FILE, version=wanted)


def install_package(settings: Settings, source: Path | str, version: str) -> Path:
    """Copy a CT file into the cache under ``version`` (used by sync and by tests)."""
    dest = ct_cache_root(settings) / version
    dest.mkdir(parents=True, exist_ok=True)
    data = Path(source).read_bytes()
    (dest / PACKAGE_FILE).write_bytes(data)
    (dest / META_FILE).write_text(
        json.dumps(
            {
                "version": version,
                "sha256": hashlib.sha256(data).hexdigest(),
                "source": str(source),
                "installed_at": datetime.now(UTC).isoformat(timespec="seconds"),
            },
            indent=2,
        )
        + "\n"
    )
    return dest


def sync(
    settings: Settings, version: str | None = None, client: httpx.Client | None = None
) -> Path:
    """Download CT from NCI EVS. ``version`` is a release date (YYYY-MM-DD) or None for latest."""
    url = EVS_ARCHIVE_URL.format(version=version) if version else EVS_LATEST_URL
    own = client is None
    http = client or httpx.Client(
        timeout=settings.network.timeout_s,
        headers={"User-Agent": USER_AGENT},
        follow_redirects=True,
    )
    try:
        last: Exception | None = None
        resp = None
        for _ in range(max(1, settings.network.retries)):
            try:
                resp = http.get(url)
                if resp.status_code == 200:
                    break
            except httpx.HTTPError as exc:
                last = exc
        if resp is None or resp.status_code != 200:
            status = resp.status_code if resp is not None else last
            raise CTError(f"cannot download CT from {url}: {status}")
        label = version
        if not label:
            lm = resp.headers.get("last-modified")
            label = (
                parsedate_to_datetime(lm).date().isoformat()
                if lm
                else datetime.now(UTC).date().isoformat()
            )
        tmp = ct_cache_root(settings) / f".download-{label}"
        tmp.parent.mkdir(parents=True, exist_ok=True)
        tmp.write_bytes(resp.content)
        try:
            parse_package(tmp, version=label)  # validate before installing
            return install_package(settings, tmp, label)
        finally:
            tmp.unlink(missing_ok=True)
    finally:
        if own:
            http.close()
