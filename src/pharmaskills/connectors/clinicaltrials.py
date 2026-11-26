# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""ClinicalTrials.gov API v2 connector (https://clinicaltrials.gov/data-api/api)."""

from __future__ import annotations

import re
from typing import Any

from pharmaskills.connectors.base import ConnectorResult
from pharmaskills.connectors.http import ConnectorInputError, HttpConnector

BASE_URL = "https://clinicaltrials.gov/api/v2"
NCT_RE = re.compile(r"^NCT\d{8}$")
MAX_PAGE_SIZE = 100

_PHASE_WORDS = {
    "0": "EARLY_PHASE1",
    "EARLY1": "EARLY_PHASE1",
    "EARLY": "EARLY_PHASE1",
    "1": "PHASE1",
    "I": "PHASE1",
    "2": "PHASE2",
    "II": "PHASE2",
    "3": "PHASE3",
    "III": "PHASE3",
    "4": "PHASE4",
    "IV": "PHASE4",
    "NA": "NA",
    "NOTAPPLICABLE": "NA",
}
_STATUSES = {
    "RECRUITING",
    "NOT_YET_RECRUITING",
    "ACTIVE_NOT_RECRUITING",
    "ENROLLING_BY_INVITATION",
    "COMPLETED",
    "SUSPENDED",
    "TERMINATED",
    "WITHDRAWN",
    "UNKNOWN",
    "AVAILABLE",
    "NO_LONGER_AVAILABLE",
    "TEMPORARILY_NOT_AVAILABLE",
    "APPROVED_FOR_MARKETING",
    "WITHHELD",
}


def normalise_phase(value: str) -> list[str]:
    """``'2'``, ``'Phase 2'``, ``'phase 1/2'`` -> API enum values (``['PHASE1', 'PHASE2']``)."""
    out: list[str] = []
    for token in re.split(r"[/,;|]+", value):
        key = re.sub(r"[\s_\-]+", "", token.upper()).replace("PHASE", "")
        mapped = _PHASE_WORDS.get(key)
        if mapped is None:
            raise ConnectorInputError(f"unknown phase {value!r}; use 1, 2, 3, 4, 1/2, 2/3 or NA")
        if mapped not in out:
            out.append(mapped)
    return out


def normalise_status(value: str) -> str:
    key = re.sub(r"[\s\-]+", "_", value.strip().upper())
    if key not in _STATUSES:
        raise ConnectorInputError(f"unknown status {value!r}; use e.g. recruiting or completed")
    return key


def phase_label(phases: list[str]) -> str:
    names = {
        "EARLY_PHASE1": "Early Phase 1",
        "PHASE1": "Phase 1",
        "PHASE2": "Phase 2",
        "PHASE3": "Phase 3",
        "PHASE4": "Phase 4",
        "NA": "Not applicable",
    }
    nums = [p[-1] for p in phases if p.startswith("PHASE")]
    if len(nums) > 1:
        return "Phase " + "/".join(nums)
    return "; ".join(names.get(p, p) for p in phases)


def normalise_study(raw: dict[str, Any], detail: bool = False) -> dict[str, Any]:
    proto = raw.get("protocolSection", {})
    ident = proto.get("identificationModule", {})
    status = proto.get("statusModule", {})
    design = proto.get("designModule", {})
    nct = ident.get("nctId", "")
    phases = list(design.get("phases", []) or [])
    study: dict[str, Any] = {
        "nct_id": nct,
        "title": ident.get("briefTitle", ""),
        "official_title": ident.get("officialTitle", ""),
        "status": str(status.get("overallStatus", "")).lower().replace("_", " "),
        "status_code": status.get("overallStatus", ""),
        "phases": phases,
        "phase": phase_label(phases),
        "study_type": design.get("studyType", ""),
        "conditions": proto.get("conditionsModule", {}).get("conditions", []),
        "interventions": [
            {"name": i.get("name", ""), "type": i.get("type", "")}
            for i in proto.get("armsInterventionsModule", {}).get("interventions", []) or []
        ],
        "sponsor": proto.get("sponsorCollaboratorsModule", {}).get("leadSponsor", {}).get("name"),
        "enrollment": design.get("enrollmentInfo", {}).get("count"),
        "start_date": status.get("startDateStruct", {}).get("date"),
        "completion_date": status.get("completionDateStruct", {}).get("date"),
        "has_results": bool(raw.get("hasResults", False)),
        "url": f"https://clinicaltrials.gov/study/{nct}" if nct else "",
    }
    locations = proto.get("contactsLocationsModule", {}).get("locations", []) or []
    # site_count counts listed locations; None (not 0) when the record lists none, so that
    # feasibility tools can tell "unknown" from "no sites"
    study["site_count"] = len(locations) if locations else None
    study["countries"] = sorted({loc.get("country", "") for loc in locations if loc.get("country")})
    study["eligibility"] = proto.get("eligibilityModule", {}).get("eligibilityCriteria", "")
    if detail:
        study["summary"] = proto.get("descriptionModule", {}).get("briefSummary", "")
        study["eligibility"] = proto.get("eligibilityModule", {}).get("eligibilityCriteria", "")
        outcomes = proto.get("outcomesModule", {})
        study["primary_outcomes"] = [
            o.get("measure", "") for o in outcomes.get("primaryOutcomes", [])
        ]
        study["secondary_outcomes"] = [
            o.get("measure", "") for o in outcomes.get("secondaryOutcomes", [])
        ]
    return study


class ClinicalTrialsConnector(HttpConnector):
    name = "clinicaltrials"
    description = "ClinicalTrials.gov API v2: search studies, fetch by NCT id"

    def search(self, query: str, **params: Any) -> ConnectorResult:
        """Search studies. Params: condition, intervention, phase, status, limit (default 20)."""
        limit = self.positive_int(params.get("limit"), 20)
        query_params: dict[str, Any] = {"format": "json", "countTotal": "true"}
        if query:
            query_params["query.term"] = query
        if params.get("condition"):
            query_params["query.cond"] = params["condition"]
        if params.get("intervention"):
            query_params["query.intr"] = params["intervention"]
        if params.get("status"):
            statuses = [normalise_status(s) for s in str(params["status"]).split(",") if s.strip()]
            query_params["filter.overallStatus"] = ",".join(statuses)
        if params.get("phase"):
            phases = normalise_phase(str(params["phase"]))
            expr = phases[0] if len(phases) == 1 else "(" + " AND ".join(phases) + ")"
            query_params["filter.advanced"] = f"AREA[Phase]{expr}"
        if len(query_params) == 2:
            raise ConnectorInputError(
                "give a query or at least one of condition, intervention, phase, status"
            )
        studies: list[dict[str, Any]] = []
        total: int | None = None
        token: str | None = None
        first: ConnectorResult | None = None
        cached = True
        while len(studies) < limit:
            page = dict(query_params)
            page["pageSize"] = min(limit - len(studies), MAX_PAGE_SIZE)
            if token:
                page["pageToken"] = token
            res = self.http.get(f"{BASE_URL}/studies", params=page)
            first = first or res
            cached = cached and res.cached
            payload = res.data
            total = payload.get("totalCount", total)
            studies += [normalise_study(s) for s in payload.get("studies", [])]
            token = payload.get("nextPageToken")
            if not token:
                break
        assert first is not None
        studies = studies[:limit]
        return ConnectorResult(
            data={"studies": studies, "total": total},
            source_url=first.source_url,
            retrieved_at=first.retrieved_at,
            cached=cached,
            meta={"citations": [s["nct_id"] for s in studies], "returned": len(studies)},
        )

    def fetch(self, identifier: str, **params: Any) -> ConnectorResult:
        nct = identifier.strip().upper()
        if not NCT_RE.match(nct):
            raise ConnectorInputError(f"{identifier!r} is not an NCT id (expected NCT + 8 digits)")
        res = self.http.get(f"{BASE_URL}/studies/{nct}", params={"format": "json"})
        study = normalise_study(res.data, detail=True)
        return ConnectorResult(
            data=study,
            source_url=f"https://clinicaltrials.gov/study/{nct}",
            retrieved_at=res.retrieved_at,
            cached=res.cached,
            meta={"citations": [nct], "api_url": res.source_url},
        )
