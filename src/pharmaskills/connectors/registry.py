# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""Connector registry: built-ins plus the ``pharmaskills.connectors`` entry-point group."""

from __future__ import annotations

import importlib
import inspect
from dataclasses import dataclass
from importlib.metadata import entry_points
from typing import Any

from pharmaskills.config import Settings
from pharmaskills.connectors.base import Connector

ENTRY_POINT_GROUP = "pharmaskills.connectors"

# name -> (module, class)
BUILTIN: dict[str, tuple[str, str]] = {
    "clinicaltrials": ("pharmaskills.connectors.clinicaltrials", "ClinicalTrialsConnector"),
    "pubmed": ("pharmaskills.connectors.pubmed", "PubMedConnector"),
    "openfda": ("pharmaskills.connectors.openfda", "OpenFDAConnector"),
    "dailymed": ("pharmaskills.connectors.dailymed", "DailyMedConnector"),
    "opentargets": ("pharmaskills.connectors.opentargets", "OpenTargetsConnector"),
    "uniprot": ("pharmaskills.connectors.uniprot", "UniProtConnector"),
    "chembl": ("pharmaskills.connectors.chembl", "ChEMBLConnector"),
    "ct": ("pharmaskills.connectors.ctconnector", "CTConnector"),
    "cdisc_library": ("pharmaskills.connectors.cdisc_library", "CDISCLibraryConnector"),
}


class UnknownConnector(KeyError):  # noqa: N818
    """No connector with that name is registered."""


@dataclass
class ConnectorInfo:
    name: str
    description: str
    source: str  # builtin | entry-point
    configured: bool


def _entry_points() -> dict[str, Any]:
    found: dict[str, Any] = {}
    for ep in entry_points(group=ENTRY_POINT_GROUP):
        found.setdefault(ep.name, ep)
    return found


def list_connectors() -> list[str]:
    """Sorted names of every available connector (built-in and third-party)."""
    return sorted(set(BUILTIN) | set(_entry_points()))


def _instantiate(factory: Any, settings: Settings | None, http: Any) -> Connector:
    if not inspect.isclass(factory) and not callable(factory):
        return factory  # type: ignore[no-any-return]  # a ready instance
    kwargs: dict[str, Any] = {}
    try:
        accepted = inspect.signature(factory).parameters
    except (TypeError, ValueError):  # pragma: no cover - builtins without signatures
        accepted = {}  # type: ignore[assignment]
    var_kw = any(p.kind is inspect.Parameter.VAR_KEYWORD for p in accepted.values())
    if settings is not None and ("settings" in accepted or var_kw):
        kwargs["settings"] = settings
    if http is not None and ("http" in accepted or var_kw):
        kwargs["http"] = http
    return factory(**kwargs)  # type: ignore[no-any-return]


def get_connector(name: str, settings: Settings | None = None, http: Any = None) -> Connector:
    """Return a connector instance by name. Raises ``UnknownConnector``."""
    if name in BUILTIN:
        module, cls = BUILTIN[name]
        factory = getattr(importlib.import_module(module), cls)
        return _instantiate(factory, settings, http)
    eps = _entry_points()
    if name in eps:
        return _instantiate(eps[name].load(), settings, http)
    raise UnknownConnector(f"unknown connector {name!r}; available: {', '.join(list_connectors())}")


def connector_description(name: str) -> str:
    """One-line description of a built-in connector without instantiating it."""
    if name not in BUILTIN:
        return ""
    module, cls = BUILTIN[name]
    return str(getattr(getattr(importlib.import_module(module), cls), "description", ""))


def connector_info(settings: Settings | None = None) -> list[ConnectorInfo]:
    """Describe every connector, including whether it is configured."""
    out: list[ConnectorInfo] = []
    builtin = set(BUILTIN)
    for name in list_connectors():
        try:
            conn = get_connector(name, settings)
        except Exception as exc:  # a broken third-party plugin must not hide the others
            out.append(ConnectorInfo(name, f"failed to load: {exc}", "entry-point", False))
            continue
        configured = getattr(conn, "is_configured", lambda: True)()
        out.append(
            ConnectorInfo(
                name=name,
                description=str(getattr(conn, "description", "")),
                source="builtin" if name in builtin else "entry-point",
                configured=bool(configured),
            )
        )
    return out
