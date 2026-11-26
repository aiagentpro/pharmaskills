# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""DailyMed connector (NLM SPL web services v2)."""

from __future__ import annotations

import re
from typing import Any

from lxml import etree

from pharmaskills.connectors.base import ConnectorResult
from pharmaskills.connectors.http import (
    ConnectorError,
    ConnectorInputError,
    HttpConnector,
)

BASE_URL = "https://dailymed.nlm.nih.gov/dailymed/services/v2"
SETID_RE = re.compile(
    r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$"
)
_NS = {"h": "urn:hl7-org:v3"}
SECTION_TEXT_LIMIT = 4000


def _flat(node: Any) -> str:
    if node is None:
        return ""
    return " ".join(" ".join(str(t) for t in node.itertext()).split())


def parse_spl(xml: str) -> dict[str, Any]:
    """Extract identity, version and section texts from an SPL document."""
    parser = etree.XMLParser(resolve_entities=False, no_network=True, load_dtd=False)
    try:
        root = etree.fromstring(xml.encode("utf-8"), parser)
    except etree.XMLSyntaxError as exc:
        raise ConnectorError("DailyMed returned malformed SPL XML") from exc

    def attr(path: str, name: str) -> str:
        found = root.find(path, _NS)
        return str(found.get(name, "")) if found is not None else ""

    sections: list[dict[str, str]] = []
    for sec in root.iterfind(".//h:structuredBody/h:component/h:section", _NS):
        code = sec.find("h:code", _NS)
        sections.append(
            {
                "loinc": str(code.get("code", "")) if code is not None else "",
                "title": _flat(sec.find("h:title", _NS)),
                "text": _flat(sec)[:SECTION_TEXT_LIMIT],
            }
        )
    title = _flat(root.find("h:title", _NS))
    org = root.find(".//h:author//h:representedOrganization/h:name", _NS)
    return {
        "set_id": attr("h:setId", "root"),
        "version": attr("h:versionNumber", "value"),
        "effective_time": attr("h:effectiveTime", "value"),
        "title": title,
        "organization": org.text.strip() if org is not None and org.text else "",
        "sections": sections,
    }


class DailyMedConnector(HttpConnector):
    name = "dailymed"
    description = "DailyMed SPL labels: search by drug name, fetch by set id"

    def search(self, query: str, **params: Any) -> ConnectorResult:
        if not query.strip():
            raise ConnectorInputError("empty drug name")
        limit = self.positive_int(params.get("limit"), 20, maximum=100)
        res = self.http.get(
            f"{BASE_URL}/spls.json", params={"drug_name": query.strip(), "pagesize": limit}
        )
        spls = [
            {
                "set_id": r.get("setid", ""),
                "version": r.get("spl_version"),
                "title": r.get("title", ""),
                "published_date": r.get("published_date", ""),
            }
            for r in res.data.get("data", [])
        ]
        total = res.data.get("metadata", {}).get("total_elements", len(spls))
        return ConnectorResult(
            data={"spls": spls, "total": total},
            source_url=res.source_url,
            retrieved_at=res.retrieved_at,
            cached=res.cached,
            meta={"citations": [f"setid:{s['set_id']} v{s['version']}" for s in spls]},
        )

    def fetch(self, identifier: str, **params: Any) -> ConnectorResult:
        set_id = identifier.strip().lower()
        if not SETID_RE.match(set_id):
            raise ConnectorInputError(f"{identifier!r} is not an SPL set id (a UUID)")
        res = self.http.get(f"{BASE_URL}/spls/{set_id}.xml", parse="text")
        spl = parse_spl(res.data)
        return ConnectorResult(
            data=spl,
            source_url=res.source_url,
            retrieved_at=res.retrieved_at,
            cached=res.cached,
            meta={"citations": [f"setid:{spl['set_id'] or set_id} v{spl['version']}"]},
        )
