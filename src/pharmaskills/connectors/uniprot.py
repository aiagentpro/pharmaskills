# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""UniProt REST connector (https://rest.uniprot.org)."""

from __future__ import annotations

import re
from typing import Any

from pharmaskills.connectors.base import ConnectorResult
from pharmaskills.connectors.http import ConnectorInputError, HttpConnector

BASE_URL = "https://rest.uniprot.org/uniprotkb"
ACCESSION_RE = re.compile(
    r"^([OPQ][0-9][A-Z0-9]{3}[0-9]|[A-NR-Z][0-9]([A-Z][A-Z0-9]{2}[0-9]){1,2})(-\d+)?$"
)


def normalise_entry(raw: dict[str, Any]) -> dict[str, Any]:
    desc = raw.get("proteinDescription", {})
    rec = desc.get("recommendedName") or (desc.get("submissionNames") or [{}])[0]
    genes = raw.get("genes") or []
    functions = [
        t.get("value", "")
        for c in raw.get("comments", [])
        if c.get("commentType") == "FUNCTION"
        for t in c.get("texts", [])
    ]
    return {
        "accession": raw.get("primaryAccession", ""),
        "entry_name": raw.get("uniProtkbId", ""),
        "reviewed": str(raw.get("entryType", "")).startswith("UniProtKB reviewed"),
        "protein_name": (rec.get("fullName") or {}).get("value", ""),
        "gene": (genes[0].get("geneName") or {}).get("value", "") if genes else "",
        "organism": (raw.get("organism") or {}).get("scientificName", ""),
        "taxon_id": (raw.get("organism") or {}).get("taxonId"),
        "length": (raw.get("sequence") or {}).get("length"),
        "function": functions[0] if functions else "",
    }


class UniProtConnector(HttpConnector):
    name = "uniprot"
    description = "UniProtKB: protein search and entries"

    def search(self, query: str, **params: Any) -> ConnectorResult:
        """Search UniProtKB with a UniProt query. Params: limit, organism (taxon id), reviewed."""
        if not query.strip():
            raise ConnectorInputError("empty query")
        limit = self.positive_int(params.get("limit"), 10, maximum=500)
        q = query.strip()
        if params.get("organism"):
            q += f" AND organism_id:{int(str(params['organism']))}"
        if str(params.get("reviewed", "")).lower() in ("1", "true", "yes"):
            q += " AND reviewed:true"
        res = self.http.get(
            f"{BASE_URL}/search", params={"query": q, "size": limit, "format": "json"}
        )
        entries = [normalise_entry(r) for r in res.data.get("results", [])]
        return ConnectorResult(
            data={"entries": entries},
            source_url=res.source_url,
            retrieved_at=res.retrieved_at,
            cached=res.cached,
            meta={"citations": [f"UniProt:{e['accession']}" for e in entries]},
        )

    def fetch(self, identifier: str, **params: Any) -> ConnectorResult:
        acc = identifier.strip().upper()
        if not ACCESSION_RE.match(acc):
            raise ConnectorInputError(f"{identifier!r} is not a UniProt accession")
        res = self.http.get(f"{BASE_URL}/{acc}.json")
        entry = normalise_entry(res.data)
        return ConnectorResult(
            data=entry,
            source_url=res.source_url,
            retrieved_at=res.retrieved_at,
            cached=res.cached,
            meta={"citations": [f"UniProt:{entry['accession'] or acc}"]},
        )
