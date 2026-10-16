# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""Public connector interface (PRD s22 extension points)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any, Protocol, runtime_checkable


@dataclass
class ConnectorResult:
    """Structured result with the source URL for citation."""

    data: Any
    source_url: str
    retrieved_at: str = field(
        default_factory=lambda: datetime.now(UTC).isoformat(timespec="seconds")
    )
    cached: bool = False
    meta: dict[str, Any] = field(default_factory=dict)


@runtime_checkable
class Connector(Protocol):
    name: str

    def search(self, query: str, **params: Any) -> ConnectorResult: ...

    def fetch(self, identifier: str, **params: Any) -> ConnectorResult: ...
