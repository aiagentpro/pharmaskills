# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""PubMed connector over NCBI E-utilities (esearch + efetch)."""

from __future__ import annotations

import re
from collections.abc import Sequence
from typing import Any

from lxml import etree

from pharmaskills.connectors.base import ConnectorResult
from pharmaskills.connectors.http import (
    ConnectorError,
    ConnectorInputError,
    ConnectorNotFound,
    HttpConnector,
)

BASE_URL = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"
PMID_RE = re.compile(r"^\d{1,9}$")
_DATE_RE = re.compile(r"^(\d{4})(?:[-/](\d{2}))?(?:[-/](\d{2}))?$")


def _quote(term: str) -> str:
    term = term.strip().replace('"', "")
    return f'"{term}"' if re.search(r"\s", term) else term


def _date_bound(text: str, end: bool) -> str:
    m = _DATE_RE.match(text.strip())
    if not m:
        raise ConnectorInputError(f"invalid date {text!r}; use YYYY, YYYY-MM or YYYY-MM-DD")
    year, month, day = m.groups()
    if month is None:
        return f"{year}/12/31" if end else f"{year}/01/01"
    if day is None:
        return f"{year}/{month}/28" if end else f"{year}/{month}/01"
    return f"{year}/{month}/{day}"


def build_query(
    question_terms: Sequence[str] = (),
    mesh_terms: Sequence[str] = (),
    date_range: tuple[str, str] | str | None = None,
) -> str:
    """Build a PubMed query string.

    Question terms become ``term[Title/Abstract]`` clauses, MeSH terms become
    ``"term"[MeSH Terms]`` clauses, and ``date_range`` (``(start, end)`` or ``"start:end"``) becomes
    a ``[Date - Publication]`` range. All clauses are joined with AND. A term that already contains
    a field tag (``[``) or a boolean operator is used as given (parenthesised).
    """
    clauses: list[str] = []
    for term in question_terms:
        if not term.strip():
            continue
        if "[" in term or re.search(r"\b(AND|OR|NOT)\b", term):
            clauses.append(f"({term.strip()})")
        else:
            clauses.append(f"{_quote(term)}[Title/Abstract]")
    for term in mesh_terms:
        if not term.strip():
            continue
        if "[" in term:
            clauses.append(f"({term.strip()})")
        else:
            clauses.append(f'"{term.strip().replace(chr(34), "")}"[MeSH Terms]')
    if date_range:
        if isinstance(date_range, str):
            parts = date_range.split(":")
            if len(parts) != 2:
                raise ConnectorInputError("date range must look like 2020:2024")
            start, end = parts[0], parts[1]
        else:
            start, end = date_range
        lo, hi = _date_bound(start, False), _date_bound(end, True)
        clauses.append(f'("{lo}"[Date - Publication] : "{hi}"[Date - Publication])')
    if not clauses:
        raise ConnectorInputError("build_query needs at least one term")
    return " AND ".join(clauses)


def _text(node: Any) -> str:
    return "".join(node.itertext()).strip() if node is not None else ""


def parse_pubmed_xml(xml: str) -> list[dict[str, Any]]:
    """Parse an efetch PubmedArticleSet into plain records."""
    parser = etree.XMLParser(resolve_entities=False, no_network=True, load_dtd=False)
    try:
        root = etree.fromstring(xml.encode("utf-8"), parser)
    except etree.XMLSyntaxError as exc:
        raise ConnectorError("PubMed returned malformed XML") from exc
    records: list[dict[str, Any]] = []
    for art in root.iter("PubmedArticle"):
        pmid = _text(art.find("MedlineCitation/PMID"))
        article = art.find("MedlineCitation/Article")
        if article is None:
            continue
        authors = []
        for au in article.findall("AuthorList/Author"):
            last, init = _text(au.find("LastName")), _text(au.find("Initials"))
            name = f"{last} {init}".strip() or _text(au.find("CollectiveName"))
            if name:
                authors.append(name)
        abstract = " ".join(
            (f"{t.get('Label')}: " if t.get("Label") else "") + _text(t)
            for t in article.findall("Abstract/AbstractText")
        )
        doi = ""
        for eid in art.findall("PubmedData/ArticleIdList/ArticleId"):
            if eid.get("IdType") == "doi":
                doi = _text(eid)
        year = _text(article.find("Journal/JournalIssue/PubDate/Year")) or _text(
            article.find("Journal/JournalIssue/PubDate/MedlineDate")
        )
        records.append(
            {
                "pmid": pmid,
                "title": _text(article.find("ArticleTitle")),
                "abstract": abstract,
                "journal": _text(article.find("Journal/Title")),
                "year": year,
                "authors": authors,
                "doi": doi,
                "publication_types": [
                    _text(p) for p in article.findall("PublicationTypeList/PublicationType")
                ],
                "mesh_terms": [
                    _text(m)
                    for m in art.findall(
                        "MedlineCitation/MeshHeadingList/MeshHeading/DescriptorName"
                    )
                ],
                "url": f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/",
            }
        )
    return records


class PubMedConnector(HttpConnector):
    name = "pubmed"
    description = "PubMed via NCBI E-utilities: search and fetch records by PMID"

    def _base_params(self) -> dict[str, Any]:
        net = self.settings.network
        params: dict[str, Any] = {"tool": net.ncbi_tool}
        if net.ncbi_email:
            params["email"] = net.ncbi_email
        if net.ncbi_api_key:
            params["api_key"] = net.ncbi_api_key
        return params

    def build_query(
        self,
        question_terms: Sequence[str] = (),
        mesh_terms: Sequence[str] = (),
        date_range: tuple[str, str] | str | None = None,
    ) -> str:
        return build_query(question_terms, mesh_terms, date_range)

    def _efetch(self, pmids: list[str]) -> ConnectorResult:
        params = self._base_params() | {"db": "pubmed", "id": ",".join(pmids), "retmode": "xml"}
        res = self.http.get(f"{BASE_URL}/efetch.fcgi", params=params, parse="text")
        return ConnectorResult(
            data=parse_pubmed_xml(res.data),
            source_url=res.source_url,
            retrieved_at=res.retrieved_at,
            cached=res.cached,
        )

    def search(self, query: str, **params: Any) -> ConnectorResult:
        """Search PubMed. Params: limit (default 20), sort (``relevance`` or ``date``)."""
        if not query.strip():
            raise ConnectorInputError("empty PubMed query")
        limit = self.positive_int(params.get("limit"), 20, maximum=200)
        sort = "pub_date" if params.get("sort") == "date" else "relevance"
        sparams = self._base_params() | {
            "db": "pubmed",
            "term": query,
            "retmax": limit,
            "retmode": "json",
            "sort": sort,
        }
        res = self.http.get(f"{BASE_URL}/esearch.fcgi", params=sparams)
        block = res.data.get("esearchresult", {})
        if "ERROR" in block:
            raise ConnectorInputError(f"PubMed rejected the query: {block['ERROR']}")
        pmids = [str(p) for p in block.get("idlist", [])]
        records: list[dict[str, Any]] = []
        cached = res.cached
        if pmids:
            fetched = self._efetch(pmids)
            records = fetched.data
            cached = cached and fetched.cached
        return ConnectorResult(
            data={
                "count": int(block.get("count", 0)),
                "pmids": pmids,
                "records": records,
                "query_translation": block.get("querytranslation", ""),
            },
            source_url=res.source_url,
            retrieved_at=res.retrieved_at,
            cached=cached,
            meta={"citations": [f"PMID:{p}" for p in pmids], "returned": len(pmids)},
        )

    def fetch(self, identifier: str, **params: Any) -> ConnectorResult:
        """Fetch one or more records by PMID (comma separated)."""
        pmids = [p.strip().removeprefix("PMID:") for p in identifier.split(",") if p.strip()]
        if not pmids or not all(PMID_RE.match(p) for p in pmids):
            raise ConnectorInputError(f"{identifier!r} is not a PMID list (digits only)")
        res = self._efetch(pmids)
        if not res.data:
            raise ConnectorNotFound(f"not found: PMID {identifier}")
        res.meta = {"citations": [f"PMID:{r['pmid']}" for r in res.data]}
        return res
