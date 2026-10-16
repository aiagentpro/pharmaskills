# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""``pharmaskills pubmed``: alias of ``connectors pubmed`` for the query builder (decision D4)."""

from __future__ import annotations

from typing import Annotated

import typer

from pharmaskills.connectors.base import ConnectorResult  # noqa: F401  (documented public type)
from pharmaskills.connectors.http import ConnectorInputError
from pharmaskills.connectors.pubmed import build_query
from pharmaskills.util.output import Exit, Result, emit

JsonOpt = Annotated[bool, typer.Option("--json", help="Emit machine-readable JSON.")]

app = typer.Typer(help="PubMed helpers (alias of `connectors pubmed`).", no_args_is_help=True)


@app.command("build-query")
def pubmed_build_query(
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
        emit(Result(ok=False, summary=str(exc), exit_code=Exit.VALIDATION), json_out)
        return
    emit(Result(ok=True, summary=query, data={"query": query}), json_out)
