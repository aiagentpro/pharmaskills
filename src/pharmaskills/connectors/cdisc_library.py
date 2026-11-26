# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""CDISC Library API connector. Needs a (free) API key in ``CDISC_LIBRARY_API_KEY``.

Without a key the connector reports ``not configured`` and the rest of the toolkit keeps working
from bundled and cached standards.

Uncertain details (verify against https://library.cdisc.org/api docs when a key is available):
the base URL ``https://library.cdisc.org/api``, the ``api-key`` request header, and the
``/mdr/products`` and ``/search`` paths. The path-style ``fetch`` accepts any ``/mdr/...`` path so
that a wrong guess here cannot block use of a documented endpoint.
"""

from __future__ import annotations

from typing import Any

from pharmaskills.connectors.base import ConnectorResult
from pharmaskills.connectors.http import (
    ConnectorInputError,
    ConnectorUnavailable,
    HttpConnector,
)

BASE_URL = "https://library.cdisc.org/api"
NOT_CONFIGURED = (
    "cdisc_library is not configured: set CDISC_LIBRARY_API_KEY (free key from "
    "https://library.cdisc.org). Bundled standards and cached CT still work."
)


class CDISCLibraryConnector(HttpConnector):
    name = "cdisc_library"
    description = "CDISC Library API (needs CDISC_LIBRARY_API_KEY)"

    def is_configured(self) -> bool:
        return bool(self.settings.network.cdisc_library_api_key)

    def _headers(self) -> dict[str, str]:
        key = self.settings.network.cdisc_library_api_key
        if not key:
            raise ConnectorUnavailable(NOT_CONFIGURED)
        return {"api-key": key, "Accept": "application/json"}

    def search(self, query: str, **params: Any) -> ConnectorResult:
        """Full-text search of the library. Params: limit (applied client side)."""
        headers = self._headers()
        if not query.strip():
            raise ConnectorInputError("empty query")
        limit = self.positive_int(params.get("limit"), 20, maximum=500)
        res = self.http.get(f"{BASE_URL}/search", params={"q": query.strip()}, headers=headers)
        data = res.data
        if isinstance(data, dict) and isinstance(data.get("items"), list):
            data = dict(data, items=data["items"][:limit])
        return ConnectorResult(
            data=data,
            source_url=res.source_url,
            retrieved_at=res.retrieved_at,
            cached=res.cached,
            meta={"citations": [f"CDISC Library: {query.strip()}"]},
        )

    def fetch(self, identifier: str, **params: Any) -> ConnectorResult:
        """Fetch a library resource by path, for example ``/mdr/sdtmig/3-4/datasets/AE``."""
        headers = self._headers()
        path = identifier.strip()
        if not path.startswith("/"):
            path = "/" + path
        if not path.startswith("/mdr/") or ".." in path or "?" in path or "#" in path:
            raise ConnectorInputError("identifier must be a library path starting with /mdr/")
        res = self.http.get(f"{BASE_URL}{path}", headers=headers)
        return ConnectorResult(
            data=res.data,
            source_url=res.source_url,
            retrieved_at=res.retrieved_at,
            cached=res.cached,
            meta={"citations": [f"CDISC Library {path}"]},
        )
