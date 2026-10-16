# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""``pharmaskills connectors``: public data connectors (search, fetch, list, build-query).

Layout: ``connectors <name> search QUERY`` and ``connectors <name> fetch ID`` for every registered
connector, ``connectors list`` and ``connectors pubmed build-query``. A ``pharmaskills pubmed
build-query`` alias belongs in the top-level CLI and is left to the integrator.

Exit codes: 0 ok, 1 runtime error (including ``network unavailable: ...``), 2 validation failure
(bad arguments, unknown identifier).
"""

from __future__ import annotations

from typing import Annotated, Any

import typer

from pharmaskills.config import load_settings
from pharmaskills.connectors.base import ConnectorResult
from pharmaskills.connectors.http import (
    ConnectorError,
    ConnectorInputError,
    ConnectorNotFound,
)
from pharmaskills.connectors.pubmed import build_query
from pharmaskills.connectors.registry import (
    connector_description,
    connector_info,
    get_connector,
    list_connectors,
)
from pharmaskills.util.output import Exit, Result, emit

JsonOpt = Annotated[bool, typer.Option("--json", help="Emit machine-readable JSON.")]
LimitOpt = Annotated[int, typer.Option("--limit", "-n", min=1, help="Maximum records to return.")]
ParamOpt = Annotated[
    list[str] | None,
    typer.Option("--param", "-p", help="Connector parameter as key=value (repeatable)."),
]

app = typer.Typer(help="Public data connectors.", no_args_is_help=True)

_TITLE_KEYS = ("title", "protein_name", "pref_name", "name", "product_description", "symbol")
_ID_KEYS = (
    "nct_id",
    "pmid",
    "set_id",
    "accession",
    "chembl_id",
    "id",
    "recall_number",
    "activity_id",
    "code",
)


def parse_params(items: list[str] | None) -> dict[str, str]:
    out: dict[str, str] = {}
    for item in items or []:
        key, sep, value = item.partition("=")
        if not sep or not key.strip():
            raise ConnectorInputError(f"--param must look like key=value, got {item!r}")
        out[key.strip()] = value
    return out


def _lines(data: Any, limit: int = 15) -> list[str]:
    """One line per record for the first list of records found in ``data``."""
    rows: list[Any] = []
    if isinstance(data, list):
        rows = data
    elif isinstance(data, dict):
        for value in data.values():
            if isinstance(value, list) and value and isinstance(value[0], dict):
                rows = value
                break
    lines = []
    for row in rows[:limit]:
        if not isinstance(row, dict):
            continue
        ident = next((str(row[k]) for k in _ID_KEYS if row.get(k)), "")
        title = next((str(row[k]) for k in _TITLE_KEYS if row.get(k)), "")
        lines.append(f"{ident}  {title}".strip()[:160])
    return lines


def summarise(name: str, op: str, res: ConnectorResult) -> str:
    head = (
        f"{name} {op}: {res.source_url} ({'cache' if res.cached else 'live'}, {res.retrieved_at})"
    )
    body = _lines(res.data)
    if not body and isinstance(res.data, dict):
        scalars = {
            k: v for k, v in res.data.items() if isinstance(v, str | int | float | bool) and v != ""
        }
        body = [f"{k}: {str(v)[:200]}" for k, v in list(scalars.items())[:12]]
    cites = res.meta.get("citations") or []
    tail = [f"citations: {', '.join(map(str, cites[:10]))}"] if cites else []
    stmt = res.meta.get("faers_statement")
    if stmt:
        tail.append(f"note: {stmt}")
    return "\n".join([head, *body, *tail])


def _failure(exc: ConnectorError, json_out: bool) -> None:
    code = (
        Exit.VALIDATION if isinstance(exc, ConnectorInputError | ConnectorNotFound) else Exit.ERROR
    )
    emit(Result(ok=False, summary=str(exc), exit_code=code), json_out)


def _run(name: str, op: str, call: str, arg: str, params: dict[str, Any], json_out: bool) -> None:
    try:
        conn = get_connector(name, load_settings())
        res: ConnectorResult = getattr(conn, call)(arg, **params)
    except ConnectorError as exc:
        _failure(exc, json_out)
        return
    emit(
        Result(
            ok=True,
            summary=summarise(name, op, res),
            data={
                "connector": name,
                "data": res.data,
                "source_url": res.source_url,
                "retrieved_at": res.retrieved_at,
                "cached": res.cached,
                "meta": res.meta,
            },
        ),
        json_out,
    )


def _make_group(name: str) -> typer.Typer:
    desc = connector_description(name) or f"The {name} connector"
    group = typer.Typer(help=f"{desc}.", no_args_is_help=True)

    @group.command("search", help=f"Search {name}: {desc}. Returns records with citations.")
    def search(
        query: Annotated[str, typer.Argument(help="Search text or connector-specific query.")],
        limit: LimitOpt = 20,
        param: ParamOpt = None,
        json_out: JsonOpt = False,
    ) -> None:
        try:
            params: dict[str, Any] = {**parse_params(param), "limit": limit}
        except ConnectorInputError as exc:
            _failure(exc, json_out)
            return
        _run(name, "search", "search", query, params, json_out)

    @group.command("fetch", help=f"Fetch one {name} record by identifier ({desc}).")
    def fetch(
        identifier: Annotated[str, typer.Argument(help="Record identifier.", metavar="ID")],
        param: ParamOpt = None,
        json_out: JsonOpt = False,
    ) -> None:
        try:
            params = dict(parse_params(param))
        except ConnectorInputError as exc:
            _failure(exc, json_out)
            return
        _run(name, "fetch", "fetch", identifier, params, json_out)

    if name == "pubmed":

        @group.command("build-query")
        def build_query_cmd(
            term: Annotated[
                list[str] | None, typer.Option("--term", "-t", help="Question term (repeatable).")
            ] = None,
            mesh: Annotated[
                list[str] | None, typer.Option("--mesh", "-m", help="MeSH term (repeatable).")
            ] = None,
            date_range: Annotated[
                str | None, typer.Option("--date-range", help="Publication range, e.g. 2020:2024.")
            ] = None,
            json_out: JsonOpt = False,
        ) -> None:
            """Build a PubMed query string with field tags (no network access)."""
            try:
                query = build_query(term or [], mesh or [], date_range)
            except ConnectorInputError as exc:
                _failure(exc, json_out)
                return
            emit(Result(ok=True, summary=query, data={"query": query}), json_out)

    return group


@app.command("list")
def connectors_list(json_out: JsonOpt = False) -> None:
    """List available connectors and whether each is configured."""
    infos = connector_info(load_settings())
    lines = [
        f"{i.name:16s} {'ready' if i.configured else 'not configured':15s} {i.description}"
        for i in infos
    ]
    emit(
        Result(
            ok=True,
            summary="\n".join(lines),
            data={"connectors": [i.__dict__ for i in infos]},
        ),
        json_out,
    )


for _name in list_connectors():
    app.add_typer(_make_group(_name), name=_name.replace("_", "-"))
