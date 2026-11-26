# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""CDISC controlled terminology exposed through the connector protocol (no HTTP)."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from pharmaskills.config import Settings, load_settings
from pharmaskills.connectors.base import ConnectorResult
from pharmaskills.connectors.http import ConnectorError, ConnectorInputError, ConnectorNotFound
from pharmaskills.ct import CTError, CTPackage, load_cached


class CTConnector:
    name = "ct"
    description = "CDISC controlled terminology from the local cache (run `pharmaskills ct sync`)"

    def __init__(self, settings: Settings | None = None, **_: Any) -> None:
        self.settings = settings or load_settings()

    def is_configured(self) -> bool:
        return True

    def _package(self, version: Any) -> CTPackage:
        try:
            return load_cached(self.settings, str(version) if version else None)
        except CTError as exc:
            raise ConnectorError(str(exc)) from exc

    @staticmethod
    def _now() -> str:
        return datetime.now(UTC).isoformat(timespec="seconds")

    def search(self, query: str, **params: Any) -> ConnectorResult:
        """Resolve a term or synonym. Params: codelist, version."""
        if not query.strip():
            raise ConnectorInputError("empty term")
        pkg = self._package(params.get("version"))
        hits = pkg.lookup(query, params.get("codelist"))
        return ConnectorResult(
            data={"version": pkg.version, "hits": [h.__dict__ for h in hits]},
            source_url=pkg.source,
            retrieved_at=self._now(),
            cached=True,
            meta={"ct_version": pkg.version, "citations": [f"CDISC CT {pkg.version}"]},
        )

    def fetch(self, identifier: str, **params: Any) -> ConnectorResult:
        """Return a codelist by C-code or submission name. Params: version."""
        pkg = self._package(params.get("version"))
        cl = pkg.codelist(identifier.strip())
        if cl is None:
            raise ConnectorNotFound(f"not found: codelist {identifier!r} in CT {pkg.version}")
        return ConnectorResult(
            data={
                "code": cl.code,
                "name": cl.name,
                "submission_value": cl.submission_value,
                "extensible": cl.extensible,
                "terms": [
                    {"code": t.code, "value": t.submission_value, "synonyms": list(t.synonyms)}
                    for t in cl.terms.values()
                ],
                "version": pkg.version,
            },
            source_url=pkg.source,
            retrieved_at=self._now(),
            cached=True,
            meta={"ct_version": pkg.version, "citations": [f"CDISC CT {pkg.version} {cl.code}"]},
        )
