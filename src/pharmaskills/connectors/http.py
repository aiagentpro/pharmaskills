# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""Shared HTTP client for connectors: retries, rate limiting, disk cache, user agent.

Connector requests carry only the query parameters the caller supplies. Nothing is sent to any
service on import, and there is no telemetry.
"""

from __future__ import annotations

import hashlib
import json
import time
from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import httpx

from pharmaskills._meta import USER_AGENT
from pharmaskills.config import Settings, load_settings
from pharmaskills.connectors.base import ConnectorResult

#: Query parameter names that carry secrets; they are removed from cache keys, citations and
#: error messages.
SECRET_PARAMS = frozenset({"api_key", "api-key", "apikey", "key"})
NCBI_HOST = "eutils.ncbi.nlm.nih.gov"
_MAX_RETRY_AFTER_S = 30.0


class ConnectorError(RuntimeError):
    """A connector request failed. The message is safe to show to the user."""


class ConnectorNotFound(ConnectorError):  # noqa: N818
    """The remote service has no record for the requested identifier (HTTP 404)."""


class ConnectorUnavailable(ConnectorError):  # noqa: N818
    """The connector is not configured (for example a missing API key)."""


class ConnectorInputError(ConnectorError):
    """The caller supplied an invalid query or identifier (validation failure, exit code 2)."""


def redact_url(url: str) -> str:
    """Return ``url`` without secret query parameters."""
    parts = urlsplit(url)
    if not parts.query:
        return url
    kept = [
        pair
        for pair in parts.query.split("&")
        if pair.split("=", 1)[0].lower() not in SECRET_PARAMS
    ]
    base = f"{parts.scheme}://{parts.netloc}{parts.path}"
    return base + ("?" + "&".join(kept) if kept else "")


class RateLimiter:
    """Minimum interval between requests per host, with an injectable clock and sleep."""

    def __init__(
        self,
        intervals: Mapping[str, float],
        default_interval: float,
        clock: Callable[[], float] = time.time,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._intervals = dict(intervals)
        self._default = default_interval
        self._clock = clock
        self._sleep = sleep
        self._last: dict[str, float] = {}

    def interval_for(self, host: str) -> float:
        return self._intervals.get(host, self._default)

    def wait(self, host: str) -> float:
        """Block until a request to ``host`` is allowed; return the seconds waited."""
        interval = self.interval_for(host)
        waited = 0.0
        last = self._last.get(host)
        if last is not None:
            gap = last + interval - self._clock()
            if gap > 0:
                self._sleep(gap)
                waited = gap
        self._last[host] = self._clock()
        return waited


class DiskCache:
    """JSON files under ``<cache_dir>/http`` keyed by a hash of the full request."""

    def __init__(self, root: Path, clock: Callable[[], float] = time.time) -> None:
        self.root = root
        self._clock = clock

    @staticmethod
    def key(method: str, url: str, params: Mapping[str, Any] | None, body: Any) -> str:
        safe_params = {k: v for k, v in (params or {}).items() if k.lower() not in SECRET_PARAMS}
        blob = json.dumps(
            [method.upper(), redact_url(url), safe_params, body], sort_keys=True, default=str
        )
        return hashlib.sha256(blob.encode("utf-8")).hexdigest()

    def get(self, key: str, ttl_s: float) -> dict[str, Any] | None:
        path = self.root / f"{key}.json"
        try:
            entry = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        if not isinstance(entry, dict) or "stored_at" not in entry:
            return None
        if self._clock() - float(entry["stored_at"]) > ttl_s:
            return None
        return entry

    def put(self, key: str, entry: dict[str, Any]) -> None:
        try:
            self.root.mkdir(parents=True, exist_ok=True)
            tmp = self.root / f"{key}.tmp"
            tmp.write_text(json.dumps(entry), encoding="utf-8")
            tmp.replace(self.root / f"{key}.json")
        except OSError:
            return  # a read-only cache must never break a lookup


def _default_intervals(settings: Settings) -> dict[str, float]:
    net = settings.network
    return {
        NCBI_HOST: 1 / 10 if net.ncbi_api_key else 1 / 3,
        "api.fda.gov": 0.25 if net.openfda_api_key else 1.5,
        "clinicaltrials.gov": 0.5,
        "dailymed.nlm.nih.gov": 0.5,
        "api.platform.opentargets.org": 0.5,
        "rest.uniprot.org": 0.34,
        "www.ebi.ac.uk": 0.5,
        "api.library.cdisc.org": 1.0,
    }


class HttpClient:
    """Retrying, rate-limited, cached JSON/text HTTP client returning ``ConnectorResult``."""

    def __init__(
        self,
        settings: Settings | None = None,
        *,
        transport: httpx.BaseTransport | None = None,
        clock: Callable[[], float] = time.time,
        sleep: Callable[[float], None] = time.sleep,
        cache_dir: Path | None = None,
        rate_limits: Mapping[str, float] | None = None,
        default_interval: float = 0.5,
    ) -> None:
        self.settings = settings or load_settings()
        self._clock = clock
        self._sleep = sleep
        net = self.settings.network
        self.timeout_s = net.timeout_s
        self.attempts = max(1, net.retries)
        self.backoff_s = net.backoff_s
        self.default_ttl_hours = net.cache_ttl_hours
        intervals = _default_intervals(self.settings)
        intervals.update(rate_limits or {})
        self.limiter = RateLimiter(intervals, default_interval, clock, sleep)
        root = cache_dir if cache_dir is not None else self.settings.resolved_cache_dir() / "http"
        self.cache = DiskCache(root, clock)
        self._client = httpx.Client(
            timeout=net.timeout_s,
            headers={"User-Agent": USER_AGENT},
            transport=transport,
            follow_redirects=True,
        )

    def close(self) -> None:
        self._client.close()

    def request(
        self,
        method: str,
        url: str,
        *,
        params: Mapping[str, Any] | None = None,
        json_body: Any = None,
        headers: Mapping[str, str] | None = None,
        ttl_hours: float | None = None,
        parse: str = "json",
    ) -> ConnectorResult:
        """Perform a request. ``parse`` is ``json`` or ``text``.

        Raises ``ConnectorNotFound`` on 404 and ``ConnectorError`` for every other failure; a
        connection failure message starts with ``network unavailable:``.
        """
        ttl = self.default_ttl_hours if ttl_hours is None else ttl_hours
        key = DiskCache.key(method, url, params, json_body)
        if ttl > 0:
            hit = self.cache.get(key, ttl * 3600.0)
            if hit is not None:
                return self._result(
                    hit["body"], hit["source_url"], hit["retrieved_at"], True, parse
                )
        response = self._send(method, url, params, json_body, headers)
        source = redact_url(str(response.url))
        retrieved = datetime.fromtimestamp(self._clock(), UTC).isoformat(timespec="seconds")
        body = response.text
        result = self._result(body, source, retrieved, False, parse)
        if ttl > 0:
            self.cache.put(
                key,
                {
                    "stored_at": self._clock(),
                    "body": body,
                    "source_url": source,
                    "retrieved_at": retrieved,
                },
            )
        return result

    def get(self, url: str, **kwargs: Any) -> ConnectorResult:
        return self.request("GET", url, **kwargs)

    def post(self, url: str, **kwargs: Any) -> ConnectorResult:
        return self.request("POST", url, **kwargs)

    @staticmethod
    def _result(
        body: str, source: str, retrieved: str, cached: bool, parse: str
    ) -> ConnectorResult:
        data: Any = body
        if parse == "json":
            try:
                data = json.loads(body)
            except ValueError as exc:
                raise ConnectorError(f"invalid JSON in response from {source}") from exc
        return ConnectorResult(data=data, source_url=source, retrieved_at=retrieved, cached=cached)

    def _send(
        self,
        method: str,
        url: str,
        params: Mapping[str, Any] | None,
        json_body: Any,
        headers: Mapping[str, str] | None,
    ) -> httpx.Response:
        host = urlsplit(url).netloc
        shown = redact_url(url)
        last_problem = ""
        for attempt in range(self.attempts):
            if attempt:
                self._sleep(self.backoff_s * (2 ** (attempt - 1)))
            self.limiter.wait(host)
            try:
                response = self._client.request(
                    method, url, params=params, json=json_body, headers=headers
                )
            except httpx.TransportError as exc:
                last_problem = f"network unavailable: {type(exc).__name__} contacting {host}"
                continue
            status = response.status_code
            if status == 404:
                raise ConnectorNotFound(f"not found: {shown} (HTTP 404)")
            if status == 429 or status >= 500:
                last_problem = f"HTTP {status} from {host}"
                retry_after = response.headers.get("Retry-After", "")
                if status == 429 and retry_after.isdigit() and attempt + 1 < self.attempts:
                    self._sleep(min(float(retry_after), _MAX_RETRY_AFTER_S))
                continue
            if status >= 400:
                raise ConnectorError(f"HTTP {status} from {shown}")
            return response
        raise ConnectorError(f"{last_problem} after {self.attempts} attempts")


class HttpConnector:
    """Convenience base: settings, shared client and a limit helper for HTTP connectors."""

    name = ""
    description = ""

    def __init__(self, settings: Settings | None = None, http: HttpClient | None = None) -> None:
        self.settings = settings or (http.settings if http else load_settings())
        self.http = http or HttpClient(self.settings)

    def is_configured(self) -> bool:
        return True

    @staticmethod
    def positive_int(value: Any, default: int, name: str = "limit", maximum: int = 1000) -> int:
        if value is None or value == "":
            return default
        try:
            number = int(value)
        except (TypeError, ValueError) as exc:
            raise ConnectorInputError(f"{name} must be an integer, got {value!r}") from exc
        if number < 1 or number > maximum:
            raise ConnectorInputError(f"{name} must be between 1 and {maximum}, got {number}")
        return number
