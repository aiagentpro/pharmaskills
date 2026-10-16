# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""openFDA connector: FAERS adverse event counts, drug labels, enforcement reports.

FAERS data are spontaneous reports. They are unverified, may be duplicated or incomplete, and
cannot establish causation or incidence. Every result carries that statement.
"""

from __future__ import annotations

from typing import Any

from pharmaskills.connectors.base import ConnectorResult
from pharmaskills.connectors.http import (
    ConnectorInputError,
    ConnectorNotFound,
    HttpConnector,
)

BASE_URL = "https://api.fda.gov"
FAERS_STATEMENT = (
    "FAERS data are spontaneous reports: unverified, subject to duplication, under-reporting and "
    "reporting bias. They do not establish causation and cannot give incidence rates."
)
REACTION_FIELD = "patient.reaction.reactionmeddrapt"
_ENDPOINTS = ("label", "event", "enforcement")


def _clean(text: str) -> str:
    return text.strip().replace('"', "").replace("\\", "")


def drug_clause(drug: str) -> str:
    d = _clean(drug)
    return (
        f'(patient.drug.openfda.generic_name:"{d}"'
        f' OR patient.drug.openfda.brand_name:"{d}"'
        f' OR patient.drug.openfda.substance_name:"{d}")'
    )


def event_clause(event: str) -> str:
    return f'{REACTION_FIELD}.exact:"{_clean(event).upper()}"'


class OpenFDAConnector(HttpConnector):
    name = "openfda"
    description = "openFDA: FAERS event counts and 2x2 tables, drug labels, enforcement reports"

    def _key(self) -> dict[str, Any]:
        key = self.settings.network.openfda_api_key
        return {"api_key": key} if key else {}

    def _meta(self, extra: dict[str, Any] | None = None) -> dict[str, Any]:
        meta: dict[str, Any] = {"faers_statement": FAERS_STATEMENT}
        meta.update(extra or {})
        return meta

    def _query(self, path: str, params: dict[str, Any]) -> ConnectorResult:
        return self.http.get(f"{BASE_URL}/{path}.json", params=params | self._key())

    def _total(self, search: str | None) -> tuple[int, ConnectorResult | None]:
        """Report count for ``search`` (all reports when None); 0 when openFDA returns 404."""
        params: dict[str, Any] = {"limit": 1}
        if search:
            params["search"] = search
        try:
            res = self._query("drug/event", params)
        except ConnectorNotFound:
            return 0, None
        return int(res.data.get("meta", {}).get("results", {}).get("total", 0)), res

    def two_by_two(self, drug: str, event: str) -> ConnectorResult:
        """FAERS 2x2 table for a drug and a MedDRA preferred term.

        a = drug and event, b = drug without event, c = event with other drugs,
        d = all other reports. Four count queries; each is cached.
        """
        d, e = drug_clause(drug), event_clause(event)
        n_drug, r1 = self._total(d)
        a, r2 = self._total(f"{d} AND {e}")
        n_event, _ = self._total(e)
        n_all, r4 = self._total(None)
        table = {
            "a": a,
            "b": n_drug - a,
            "c": n_event - a,
            "d": n_all - n_drug - n_event + a,
        }
        first = r2 or r1 or r4
        if first is None:
            raise ConnectorNotFound("openFDA returned no counts")
        last_updated = first.data.get("meta", {}).get("last_updated")
        return ConnectorResult(
            data={
                "drug": drug,
                "event": event.upper(),
                "table": table,
                "totals": {"drug": n_drug, "event": n_event, "all_reports": n_all},
                "statement": FAERS_STATEMENT,
            },
            source_url=f"{BASE_URL}/drug/event.json",
            retrieved_at=first.retrieved_at,
            cached=all(r.cached for r in (r1, r2, r4) if r is not None),
            meta=self._meta({"last_updated": last_updated}),
        )

    def search(self, query: str, **params: Any) -> ConnectorResult:
        """Query openFDA.

        Params: ``endpoint`` (label, event, enforcement; default label), ``limit`` (default 10),
        ``event`` (with endpoint=event returns a FAERS 2x2 table for ``query`` and the event;
        without it returns the top reactions for the drug).
        """
        endpoint = str(params.get("endpoint") or "label")
        if endpoint not in _ENDPOINTS:
            raise ConnectorInputError(f"endpoint must be one of {', '.join(_ENDPOINTS)}")
        if not query.strip():
            raise ConnectorInputError("empty openFDA query")
        limit = self.positive_int(params.get("limit"), 10, maximum=100)
        name = _clean(query)
        if endpoint == "event":
            if params.get("event"):
                return self.two_by_two(query, str(params["event"]))
            try:
                res = self._query(
                    "drug/event",
                    {
                        "search": drug_clause(query),
                        "count": f"{REACTION_FIELD}.exact",
                        "limit": limit,
                    },
                )
            except ConnectorNotFound:
                raise ConnectorNotFound(f"no FAERS reports found for {query!r}") from None
            return ConnectorResult(
                data={
                    "drug": query,
                    "reaction_counts": res.data.get("results", []),
                    "statement": FAERS_STATEMENT,
                },
                source_url=res.source_url,
                retrieved_at=res.retrieved_at,
                cached=res.cached,
                meta=self._meta({"last_updated": res.data.get("meta", {}).get("last_updated")}),
            )
        if endpoint == "enforcement":
            path, search = "drug/enforcement", f'product_description:"{name}"'
        else:
            path = "drug/label"
            search = f'(openfda.generic_name:"{name}" OR openfda.brand_name:"{name}")'
        try:
            res = self._query(path, {"search": search, "limit": limit})
        except ConnectorNotFound:
            return ConnectorResult(
                data={"results": [], "total": 0},
                source_url=f"{BASE_URL}/{path}.json",
                meta=self._meta({"citations": []}),
            )
        results = res.data.get("results", [])
        total = res.data.get("meta", {}).get("results", {}).get("total", len(results))
        if endpoint == "label":
            rows = [self._label_row(r) for r in results]
            citations = [f"setid:{r['set_id']}" for r in rows if r["set_id"]]
        else:
            rows = [
                {
                    "recall_number": r.get("recall_number"),
                    "status": r.get("status"),
                    "classification": r.get("classification"),
                    "product_description": r.get("product_description"),
                    "reason_for_recall": r.get("reason_for_recall"),
                    "recalling_firm": r.get("recalling_firm"),
                    "report_date": r.get("report_date"),
                }
                for r in results
            ]
            citations = [f"recall:{r['recall_number']}" for r in rows if r["recall_number"]]
        return ConnectorResult(
            data={"results": rows, "total": total},
            source_url=res.source_url,
            retrieved_at=res.retrieved_at,
            cached=res.cached,
            meta=self._meta({"citations": citations, "endpoint": endpoint}),
        )

    @staticmethod
    def _label_row(raw: dict[str, Any]) -> dict[str, Any]:
        def first(key: str) -> str:
            val = raw.get(key)
            return str(val[0]) if isinstance(val, list) and val else ""

        ofda = raw.get("openfda", {}) or {}
        return {
            "set_id": raw.get("set_id", ""),
            "version": raw.get("version", ""),
            "effective_time": raw.get("effective_time", ""),
            "brand_name": ofda.get("brand_name", []),
            "generic_name": ofda.get("generic_name", []),
            "manufacturer": ofda.get("manufacturer_name", []),
            "indications_and_usage": first("indications_and_usage"),
            "warnings": first("warnings") or first("warnings_and_cautions"),
            "boxed_warning": first("boxed_warning"),
            "adverse_reactions": first("adverse_reactions"),
            "dosage_and_administration": first("dosage_and_administration"),
        }

    def fetch(self, identifier: str, **params: Any) -> ConnectorResult:
        """Fetch one drug label by SPL set id."""
        set_id = _clean(identifier)
        if not set_id:
            raise ConnectorInputError("empty set id")
        res = self._query("drug/label", {"search": f'set_id:"{set_id}"', "limit": 1})
        results = res.data.get("results", [])
        if not results:
            raise ConnectorNotFound(f"not found: label set id {set_id}")
        row = self._label_row(results[0])
        return ConnectorResult(
            data=row,
            source_url=res.source_url,
            retrieved_at=res.retrieved_at,
            cached=res.cached,
            meta=self._meta({"citations": [f"setid:{set_id}"]}),
        )
