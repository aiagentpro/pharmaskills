# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""Public data connectors (PRD s22 extension point)."""

from pharmaskills.connectors.base import Connector, ConnectorResult
from pharmaskills.connectors.http import (
    ConnectorError,
    ConnectorInputError,
    ConnectorNotFound,
    ConnectorUnavailable,
    HttpClient,
    HttpConnector,
    RateLimiter,
)
from pharmaskills.connectors.registry import (
    ConnectorInfo,
    UnknownConnector,
    connector_info,
    get_connector,
    list_connectors,
)

__all__ = [
    "Connector",
    "ConnectorError",
    "ConnectorInfo",
    "ConnectorInputError",
    "ConnectorNotFound",
    "ConnectorResult",
    "ConnectorUnavailable",
    "HttpClient",
    "HttpConnector",
    "RateLimiter",
    "UnknownConnector",
    "connector_info",
    "get_connector",
    "list_connectors",
]
