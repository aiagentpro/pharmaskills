# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""ChEMBL web services connector (molecule and activity)."""

from __future__ import annotations

import re
from typing import Any

from pharmaskills.connectors.base import ConnectorResult
from pharmaskills.connectors.http import (
    ConnectorError,
    ConnectorInputError,
    HttpConnector,
)

BASE_URL = "https://www.ebi.ac.uk/chembl/api/data"
CHEMBL_RE = re.compile(r"^CHEMBL\d+$")
_KINDS = ("molecule", "activity")


def normalise_molecule(raw: dict[str, Any]) -> dict[str, Any]:
    props = raw.get("molecule_properties") or {}
    struct = raw.get("molecule_structures") or {}
    return {
        "chembl_id": raw.get("molecule_chembl_id", ""),
        "pref_name": raw.get("pref_name"),
        "max_phase": raw.get("max_phase"),
        "molecule_type": raw.get("molecule_type"),
        "first_approval": raw.get("first_approval"),
        "full_mwt": props.get("full_mwt"),
        "alogp": props.get("alogp"),
        "canonical_smiles": struct.get("canonical_smiles"),
        "standard_inchi_key": struct.get("standard_inchi_key"),
    }


def normalise_activity(raw: dict[str, Any]) -> dict[str, Any]:
    return {
        "activity_id": raw.get("activity_id"),
        "molecule_chembl_id": raw.get("molecule_chembl_id"),
        "target_chembl_id": raw.get("target_chembl_id"),
        "assay_chembl_id": raw.get("assay_chembl_id"),
        "standard_type": raw.get("standard_type"),
        "standard_relation": raw.get("standard_relation"),
        "standard_value": raw.get("standard_value"),
        "standard_units": raw.get("standard_units"),
        "document_chembl_id": raw.get("document_chembl_id"),
    }


class ChEMBLConnector(HttpConnector):
    name = "chembl"
    description = "ChEMBL: molecule search, molecule records and bioactivities"

    def _release(self) -> str:
        try:
            res = self.http.get(f"{BASE_URL}/status.json")
        except ConnectorError:
            return ""
        return str(res.data.get("chembl_db_version", ""))

    def search(self, query: str, **params: Any) -> ConnectorResult:
        """Params: kind (molecule: text search; activity: query is a CHEMBL molecule id), limit,
        target (CHEMBL target id filter for activities)."""
        kind = str(params.get("kind") or "molecule")
        if kind not in _KINDS:
            raise ConnectorInputError(f"kind must be one of {', '.join(_KINDS)}")
        limit = self.positive_int(params.get("limit"), 10, maximum=1000)
        if kind == "molecule":
            if not query.strip():
                raise ConnectorInputError("empty query")
            res = self.http.get(
                f"{BASE_URL}/molecule/search.json", params={"q": query.strip(), "limit": limit}
            )
            rows = [normalise_molecule(m) for m in res.data.get("molecules", [])]
            key = "molecules"
            cites = [r["chembl_id"] for r in rows]
        else:
            q: dict[str, Any] = {"limit": limit}
            if query.strip():
                mol = query.strip().upper()
                if not CHEMBL_RE.match(mol):
                    raise ConnectorInputError(f"{query!r} is not a CHEMBL molecule id")
                q["molecule_chembl_id"] = mol
            if params.get("target"):
                tgt = str(params["target"]).upper()
                if not CHEMBL_RE.match(tgt):
                    raise ConnectorInputError(f"{tgt!r} is not a CHEMBL target id")
                q["target_chembl_id"] = tgt
            if len(q) == 1:
                raise ConnectorInputError("give a molecule id or a --param target=CHEMBL...")
            res = self.http.get(f"{BASE_URL}/activity.json", params=q)
            rows = [normalise_activity(a) for a in res.data.get("activities", [])]
            key = "activities"
            cites = sorted({str(r["molecule_chembl_id"]) for r in rows if r["molecule_chembl_id"]})
        total = res.data.get("page_meta", {}).get("total_count", len(rows))
        return ConnectorResult(
            data={key: rows, "total": total},
            source_url=res.source_url,
            retrieved_at=res.retrieved_at,
            cached=res.cached,
            meta={"citations": cites, "chembl_release": self._release()},
        )

    def fetch(self, identifier: str, **params: Any) -> ConnectorResult:
        cid = identifier.strip().upper()
        if not CHEMBL_RE.match(cid):
            raise ConnectorInputError(f"{identifier!r} is not a CHEMBL id")
        res = self.http.get(f"{BASE_URL}/molecule/{cid}.json")
        return ConnectorResult(
            data=normalise_molecule(res.data),
            source_url=res.source_url,
            retrieved_at=res.retrieved_at,
            cached=res.cached,
            meta={"citations": [cid], "chembl_release": self._release()},
        )
