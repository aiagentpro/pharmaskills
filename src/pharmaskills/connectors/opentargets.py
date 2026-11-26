# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""Open Targets Platform GraphQL connector (target-disease associations, tractability)."""

from __future__ import annotations

import re
from typing import Any

from pharmaskills.connectors.base import ConnectorResult
from pharmaskills.connectors.http import (
    ConnectorError,
    ConnectorInputError,
    ConnectorNotFound,
    HttpConnector,
)

URL = "https://api.platform.opentargets.org/api/v4/graphql"
ENSG_RE = re.compile(r"^ENSG\d{11}$")
_ENTITIES = ("target", "disease", "drug")
_META = "meta { apiVersion { x y z } dataVersion { year month iteration } }"

SEARCH_QUERY = (
    "query($q:String!,$n:Int!,$e:[String!]){ "
    + _META
    + " search(queryString:$q, entityNames:$e, page:{index:0,size:$n})"
    " { total hits { id name entity description } } }"
)
ASSOC_QUERY = (
    "query($id:String!,$n:Int!){ "
    + _META
    + " target(ensemblId:$id){ id approvedSymbol approvedName"
    " associatedDiseases(page:{index:0,size:$n}){ count rows { score disease { id name } } } } }"
)
TRACT_QUERY = (
    "query($id:String!){ " + _META + " target(ensemblId:$id){ id approvedSymbol approvedName"
    " tractability { label modality value } } }"
)
DISEASE_QUERY = (
    "query($id:String!,$n:Int!){ "
    + _META
    + " disease(efoId:$id){ id name associatedTargets(page:{index:0,size:$n})"
    "{ count rows { score target { id approvedSymbol } } } } }"
)


def _release(meta: dict[str, Any] | None) -> str:
    if not meta:
        return ""
    dv = meta.get("dataVersion") or {}
    api = meta.get("apiVersion") or {}
    data = f"{dv.get('year', '')}.{dv.get('month', '')}"
    if dv.get("iteration"):
        data += f".{dv['iteration']}"
    return f"{data} (API {api.get('x', '')}.{api.get('y', '')}.{api.get('z', '')})"


class OpenTargetsConnector(HttpConnector):
    name = "opentargets"
    description = "Open Targets Platform: target search, associations, tractability"

    def _graphql(self, query: str, variables: dict[str, Any]) -> ConnectorResult:
        res = self.http.post(URL, json_body={"query": query, "variables": variables})
        payload = res.data
        if payload.get("errors"):
            msg = "; ".join(str(e.get("message", e)) for e in payload["errors"])
            raise ConnectorError(f"Open Targets GraphQL error: {msg}")
        return res

    def search(self, query: str, **params: Any) -> ConnectorResult:
        """Free-text search. Params: entity (target, disease, drug; default target), limit."""
        if not query.strip():
            raise ConnectorInputError("empty query")
        entity = str(params.get("entity") or "target")
        if entity not in _ENTITIES:
            raise ConnectorInputError(f"entity must be one of {', '.join(_ENTITIES)}")
        limit = self.positive_int(params.get("limit"), 10, maximum=100)
        res = self._graphql(SEARCH_QUERY, {"q": query, "n": limit, "e": [entity]})
        data = res.data["data"]
        hits = data["search"]["hits"]
        return ConnectorResult(
            data={"hits": hits, "total": data["search"]["total"]},
            source_url=URL,
            retrieved_at=res.retrieved_at,
            cached=res.cached,
            meta={
                "platform_release": _release(data.get("meta")),
                "citations": [h["id"] for h in hits],
            },
        )

    def fetch(self, identifier: str, **params: Any) -> ConnectorResult:
        """Fetch by id. Params: view (associations or tractability; targets only), limit.

        An Ensembl gene id (ENSG...) returns a target; any other id is treated as an EFO/MONDO
        disease id and returns its associated targets.
        """
        ident = identifier.strip()
        if not ident:
            raise ConnectorInputError("empty identifier")
        limit = self.positive_int(params.get("limit"), 25, maximum=500)
        view = str(params.get("view") or "associations")
        if view not in ("associations", "tractability"):
            raise ConnectorInputError("view must be associations or tractability")
        if ENSG_RE.match(ident):
            if view == "tractability":
                res = self._graphql(TRACT_QUERY, {"id": ident})
            else:
                res = self._graphql(ASSOC_QUERY, {"id": ident, "n": limit})
            node = res.data["data"].get("target")
            kind = "target"
        else:
            res = self._graphql(DISEASE_QUERY, {"id": ident, "n": limit})
            node = res.data["data"].get("disease")
            kind = "disease"
        if node is None:
            raise ConnectorNotFound(f"not found: Open Targets {kind} {ident}")
        out: dict[str, Any] = {"kind": kind, "id": node["id"], "view": view}
        if kind == "target":
            out["symbol"] = node.get("approvedSymbol")
            out["name"] = node.get("approvedName")
            if view == "tractability":
                out["tractability"] = node.get("tractability", [])
            else:
                block = node.get("associatedDiseases", {})
                out["association_count"] = block.get("count", 0)
                out["associations"] = [
                    {
                        "disease_id": r["disease"]["id"],
                        "disease": r["disease"]["name"],
                        "score": r["score"],
                    }
                    for r in block.get("rows", [])
                ]
        else:
            out["name"] = node.get("name")
            block = node.get("associatedTargets", {})
            out["association_count"] = block.get("count", 0)
            out["associations"] = [
                {
                    "target_id": r["target"]["id"],
                    "symbol": r["target"]["approvedSymbol"],
                    "score": r["score"],
                }
                for r in block.get("rows", [])
            ]
        return ConnectorResult(
            data=out,
            source_url=f"https://platform.opentargets.org/{kind}/{ident}",
            retrieved_at=res.retrieved_at,
            cached=res.cached,
            meta={
                "platform_release": _release(res.data["data"].get("meta")),
                "citations": [ident],
            },
        )
