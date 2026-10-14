"""Connector tests: recorded fixtures through httpx.MockTransport, no live network."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import httpx
import pytest
from typer.testing import CliRunner

from pharmaskills import cli_connectors
from pharmaskills.config import Settings, load_settings
from pharmaskills.connectors import (
    ConnectorError,
    ConnectorInputError,
    ConnectorNotFound,
    ConnectorResult,
    ConnectorUnavailable,
    HttpClient,
    RateLimiter,
    UnknownConnector,
    connector_info,
    get_connector,
    list_connectors,
)
from pharmaskills.connectors import registry as registry_mod
from pharmaskills.connectors.base import Connector
from pharmaskills.connectors.cdisc_library import CDISCLibraryConnector
from pharmaskills.connectors.chembl import ChEMBLConnector
from pharmaskills.connectors.clinicaltrials import (
    ClinicalTrialsConnector,
    normalise_phase,
    normalise_status,
    phase_label,
)
from pharmaskills.connectors.ctconnector import CTConnector
from pharmaskills.connectors.dailymed import DailyMedConnector
from pharmaskills.connectors.http import DiskCache, redact_url
from pharmaskills.connectors.openfda import FAERS_STATEMENT, OpenFDAConnector
from pharmaskills.connectors.opentargets import OpenTargetsConnector
from pharmaskills.connectors.pubmed import PubMedConnector, build_query, parse_pubmed_xml
from pharmaskills.connectors.uniprot import UniProtConnector
from pharmaskills.ct import install_package

FIX = Path(__file__).resolve().parents[1] / "fixtures" / "http"
CT_FILE = Path(__file__).resolve().parents[1] / "fixtures" / "ct" / "sdtm_terminology_subset.txt"
runner = CliRunner()


def fx(name: str) -> str:
    return (FIX / name).read_text(encoding="utf-8")


class Net:
    """Mock network: records requests, answers from a router function."""

    def __init__(self, router: Callable[[httpx.Request], httpx.Response]) -> None:
        self.requests: list[httpx.Request] = []
        self._router = router

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        return self._router(request)


def json_resp(name: str, status: int = 200) -> httpx.Response:
    return httpx.Response(status, text=fx(name), headers={"content-type": "application/json"})


def settings_for(tmp_path: Path, **network: Any) -> Settings:
    return Settings.model_validate(
        {"cache_dir": str(tmp_path / "cache"), "network": {"backoff_s": 0.5, **network}}
    )


def make_http(
    tmp_path: Path,
    router: Callable[[httpx.Request], httpx.Response],
    *,
    clock: Callable[[], float] | None = None,
    sleep: Callable[[float], None] | None = None,
    **network: Any,
) -> tuple[HttpClient, Net]:
    net = Net(router)
    kwargs: dict[str, Any] = {"transport": httpx.MockTransport(net), "default_interval": 0.0}
    kwargs["sleep"] = sleep or (lambda s: None)
    if clock:
        kwargs["clock"] = clock
    return HttpClient(settings_for(tmp_path, **network), **kwargs), net


# ---------------------------------------------------------------- http client


def test_redact_url_removes_secret_params() -> None:
    url = "https://x.org/a?term=asp&api_key=SECRET&tool=t"
    assert redact_url(url) == "https://x.org/a?term=asp&tool=t"
    assert redact_url("https://x.org/a?api_key=S") == "https://x.org/a"
    assert redact_url("https://x.org/a") == "https://x.org/a"


def test_user_agent_and_json_result(tmp_path: Path) -> None:
    http, net = make_http(tmp_path, lambda r: httpx.Response(200, json={"a": 1}))
    res = http.get("https://example.org/x", params={"q": "1"})
    assert res.data == {"a": 1} and res.cached is False
    assert res.source_url == "https://example.org/x?q=1"
    assert net.requests[0].headers["user-agent"].startswith("pharmaskills/")
    assert "T" in res.retrieved_at


def test_cache_hit_avoids_second_request(tmp_path: Path) -> None:
    http, net = make_http(tmp_path, lambda r: httpx.Response(200, json={"a": 1}))
    first = http.get("https://example.org/x", params={"q": "1"})
    second = http.get("https://example.org/x", params={"q": "1"})
    assert len(net.requests) == 1
    assert first.cached is False and second.cached is True
    assert second.data == {"a": 1} and second.retrieved_at == first.retrieved_at
    http.get("https://example.org/x", params={"q": "2"})
    assert len(net.requests) == 2


def test_cache_ttl_expiry_and_disable(tmp_path: Path) -> None:
    now = [1_000_000.0]
    http, net = make_http(
        tmp_path, lambda r: httpx.Response(200, json={"n": len(net.requests)}), clock=lambda: now[0]
    )
    http.get("https://example.org/x")
    now[0] += 23 * 3600
    assert http.get("https://example.org/x").cached is True
    now[0] += 2 * 3600
    assert http.get("https://example.org/x").cached is False
    assert len(net.requests) == 2
    http.get("https://example.org/y", ttl_hours=0)
    http.get("https://example.org/y", ttl_hours=0)
    assert len(net.requests) == 4
    http.get("https://example.org/z", ttl_hours=1)
    now[0] += 3601
    assert http.get("https://example.org/z", ttl_hours=1).cached is False


def test_cache_ignores_corrupt_entries_and_secret_params(tmp_path: Path) -> None:
    http, net = make_http(tmp_path, lambda r: httpx.Response(200, json={"a": 1}))
    http.get("https://example.org/x", params={"q": "1", "api_key": "AAA"})
    res = http.get("https://example.org/x", params={"q": "1", "api_key": "BBB"})
    assert res.cached is True and len(net.requests) == 1
    assert "api_key" not in res.source_url
    key = DiskCache.key("GET", "https://example.org/x", {"q": "1"}, None)
    (tmp_path / "cache" / "http" / f"{key}.json").write_text("{not json")
    assert http.get("https://example.org/x", params={"q": "1"}).cached is False


def test_retry_then_success_uses_exponential_backoff(tmp_path: Path) -> None:
    sleeps: list[float] = []
    answers = iter([503, 500, 200])
    http, net = make_http(
        tmp_path,
        lambda r: httpx.Response(next(answers), json={"ok": True}),
        sleep=sleeps.append,
    )
    res = http.get("https://example.org/x")
    assert res.data == {"ok": True} and len(net.requests) == 3
    assert sleeps == [0.5, 1.0]


def test_retry_exhaustion_raises_clear_error(tmp_path: Path) -> None:
    http, net = make_http(tmp_path, lambda r: httpx.Response(503))
    with pytest.raises(ConnectorError, match=r"HTTP 503 from example.org after 3 attempts"):
        http.get("https://example.org/x")
    assert len(net.requests) == 3


def test_429_honours_retry_after(tmp_path: Path) -> None:
    sleeps: list[float] = []
    answers = iter([429, 200])

    def router(r: httpx.Request) -> httpx.Response:
        status = next(answers)
        return httpx.Response(status, json={"x": 1}, headers={"Retry-After": "4"})

    http, _ = make_http(tmp_path, router, sleep=sleeps.append)
    assert http.get("https://example.org/x").data == {"x": 1}
    assert 4.0 in sleeps


def test_404_and_other_4xx(tmp_path: Path) -> None:
    http, net = make_http(tmp_path, lambda r: httpx.Response(404))
    with pytest.raises(ConnectorNotFound, match="not found"):
        http.get("https://example.org/missing?api_key=SECRET")
    assert len(net.requests) == 1  # no retry on 404
    http2, _ = make_http(tmp_path / "b", lambda r: httpx.Response(400))
    with pytest.raises(ConnectorError, match="HTTP 400") as err:
        http2.get("https://example.org/bad?api_key=SECRET")
    assert "SECRET" not in str(err.value)


def test_offline_message(tmp_path: Path) -> None:
    def router(r: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("no route", request=r)

    http, net = make_http(tmp_path, router)
    with pytest.raises(ConnectorError, match=r"^network unavailable: ConnectError"):
        http.get("https://example.org/x")
    assert len(net.requests) == 3


def test_invalid_json_body(tmp_path: Path) -> None:
    http, _ = make_http(tmp_path, lambda r: httpx.Response(200, text="<html>"))
    with pytest.raises(ConnectorError, match="invalid JSON"):
        http.get("https://example.org/x")
    assert http.get("https://example.org/x", parse="text", ttl_hours=0).data == "<html>"


def test_post_cache_keyed_by_body(tmp_path: Path) -> None:
    http, net = make_http(tmp_path, lambda r: httpx.Response(200, json={"a": 1}))
    http.post("https://example.org/g", json_body={"q": 1})
    http.post("https://example.org/g", json_body={"q": 1})
    http.post("https://example.org/g", json_body={"q": 2})
    assert len(net.requests) == 2


def test_rate_limiter_with_injected_clock() -> None:
    now = [100.0]
    slept: list[float] = []

    def sleep(s: float) -> None:
        slept.append(s)
        now[0] += s

    rl = RateLimiter({"ncbi": 1 / 3}, 0.5, clock=lambda: now[0], sleep=sleep)
    assert rl.wait("ncbi") == 0.0
    waits = [rl.wait("ncbi") for _ in range(3)]
    assert all(abs(w - 1 / 3) < 1e-9 for w in waits)
    now[0] += 10
    assert rl.wait("ncbi") == 0.0
    assert rl.wait("other") == 0.0 and rl.interval_for("other") == 0.5
    assert len(slept) == 3


def test_ncbi_rate_depends_on_api_key(tmp_path: Path) -> None:
    without = HttpClient(settings_for(tmp_path))
    with_key = HttpClient(settings_for(tmp_path, ncbi_api_key="K"))
    host = "eutils.ncbi.nlm.nih.gov"
    assert abs(without.limiter.interval_for(host) - 1 / 3) < 1e-9
    assert abs(with_key.limiter.interval_for(host) - 1 / 10) < 1e-9


def test_http_client_spaces_requests(tmp_path: Path) -> None:
    now = [0.0]
    slept: list[float] = []

    def sleep(s: float) -> None:
        slept.append(s)
        now[0] += s

    http, _ = make_http(
        tmp_path,
        lambda r: httpx.Response(200, json={}),
        clock=lambda: now[0],
        sleep=sleep,
    )
    for i in range(3):
        http.get("https://eutils.ncbi.nlm.nih.gov/x", params={"i": i})
    assert len(slept) == 2 and all(abs(s - 1 / 3) < 1e-9 for s in slept)


# ---------------------------------------------------------------- clinicaltrials


def ct_router(r: httpx.Request) -> httpx.Response:
    if r.url.path.endswith("/studies/NCT00000620"):
        return json_resp("clinicaltrials_NCT00000620.json")
    if r.url.params.get("pageToken"):
        return json_resp("clinicaltrials_search_page2.json")
    return json_resp("clinicaltrials_search_page1.json")


def test_clinicaltrials_search_params_and_paging(tmp_path: Path) -> None:
    http, net = make_http(tmp_path, ct_router)
    conn = ClinicalTrialsConnector(http=http)
    assert isinstance(conn, Connector)
    res = conn.search("", condition="asthma", status="recruiting", phase="2", limit=3)
    first = net.requests[0].url.params
    assert first["query.cond"] == "asthma"
    assert first["filter.overallStatus"] == "RECRUITING"
    assert first["filter.advanced"] == "AREA[Phase]PHASE2"
    assert first["pageSize"] == "3" and first["format"] == "json"
    assert len(net.requests) == 2 and net.requests[1].url.params["pageToken"]
    assert net.requests[1].url.params["pageSize"] == "1"
    studies = res.data["studies"]
    assert [s["nct_id"] for s in studies] == ["NCT06163807", "NCT05831566", "NCT06681545"]
    assert res.meta["citations"] == [s["nct_id"] for s in studies]
    assert studies[0]["status"] == "recruiting" and studies[0]["status_code"] == "RECRUITING"
    assert studies[0]["url"].endswith("NCT06163807")
    assert res.data["total"] is not None


def test_clinicaltrials_limit_stops_paging(tmp_path: Path) -> None:
    http, net = make_http(tmp_path, ct_router)
    res = ClinicalTrialsConnector(http=http).search("asthma", limit=1)
    assert len(res.data["studies"]) == 1 and len(net.requests) == 1


def test_clinicaltrials_fetch_and_validation(tmp_path: Path) -> None:
    http, _ = make_http(tmp_path, ct_router)
    conn = ClinicalTrialsConnector(http=http)
    res = conn.fetch("nct00000620")
    assert res.data["nct_id"] == "NCT00000620"
    assert res.meta["citations"] == ["NCT00000620"]
    assert "primary_outcomes" in res.data and res.data["phase"]
    with pytest.raises(ConnectorInputError):
        conn.fetch("12345")
    with pytest.raises(ConnectorInputError):
        conn.search("")
    with pytest.raises(ConnectorInputError):
        conn.search("x", status="nonsense")
    with pytest.raises(ConnectorInputError):
        conn.search("x", limit=0)
    with pytest.raises(ConnectorInputError):
        conn.search("x", limit="abc")


@pytest.mark.parametrize(
    ("text", "want"),
    [
        ("2", ["PHASE2"]),
        ("Phase 3", ["PHASE3"]),
        ("phase2/phase3", ["PHASE2", "PHASE3"]),
        ("1/2", ["PHASE1", "PHASE2"]),
        ("Early Phase 1", ["EARLY_PHASE1"]),
        ("iv", ["PHASE4"]),
        ("NA", ["NA"]),
    ],
)
def test_normalise_phase(text: str, want: list[str]) -> None:
    assert normalise_phase(text) == want


def test_normalise_phase_status_errors_and_labels() -> None:
    with pytest.raises(ConnectorInputError):
        normalise_phase("phase 9")
    assert normalise_status("Not yet recruiting") == "NOT_YET_RECRUITING"
    assert phase_label(["PHASE1", "PHASE2"]) == "Phase 1/2"
    assert phase_label(["PHASE3"]) == "Phase 3"
    assert phase_label([]) == ""


def test_clinicaltrials_combined_phase_filter(tmp_path: Path) -> None:
    http, net = make_http(tmp_path, ct_router)
    ClinicalTrialsConnector(http=http).search("x", phase="1/2", intervention="drug", limit=1)
    params = net.requests[0].url.params
    assert params["filter.advanced"] == "AREA[Phase](PHASE1 AND PHASE2)"
    assert params["query.intr"] == "drug" and params["query.term"] == "x"


# ---------------------------------------------------------------- pubmed


def pm_router(r: httpx.Request) -> httpx.Response:
    if r.url.path.endswith("esearch.fcgi"):
        return json_resp("pubmed_esearch.json")
    return httpx.Response(200, text=fx("pubmed_efetch.xml"))


def test_build_query_tags() -> None:
    q = build_query(["aspirin", "heart failure"], ["Cardiovascular Diseases"], "2020:2024")
    assert q == (
        'aspirin[Title/Abstract] AND "heart failure"[Title/Abstract] AND '
        '"Cardiovascular Diseases"[MeSH Terms] AND '
        '("2020/01/01"[Date - Publication] : "2024/12/31"[Date - Publication])'
    )
    assert build_query(["a OR b"]) == "(a OR b)"
    assert build_query(["x[ti]"], ["y[mh]"]) == "(x[ti]) AND (y[mh])"
    assert build_query(date_range=("2021-03", "2021-06-15"), question_terms=["x"]).endswith(
        '("2021/03/01"[Date - Publication] : "2021/06/15"[Date - Publication])'
    )
    assert "2021/06/28" in build_query(["x"], date_range=("2021", "2021-06"))


def test_build_query_errors() -> None:
    with pytest.raises(ConnectorInputError):
        build_query()
    with pytest.raises(ConnectorInputError):
        build_query(["x"], date_range="2020")
    with pytest.raises(ConnectorInputError):
        build_query(["x"], date_range="abc:2020")


def test_pubmed_search_and_parse(tmp_path: Path) -> None:
    http, net = make_http(tmp_path, pm_router, ncbi_email="me@example.org", ncbi_api_key="KEY")
    conn = PubMedConnector(settings=http.settings, http=http)
    res = conn.search(conn.build_query(["aspirin"]), limit=2, sort="date")
    sp = net.requests[0].url.params
    assert sp["db"] == "pubmed" and sp["retmax"] == "2" and sp["sort"] == "pub_date"
    assert sp["tool"] == "pharmaskills" and sp["email"] == "me@example.org"
    assert sp["api_key"] == "KEY"
    assert "api_key" not in res.source_url
    assert res.data["pmids"] and res.meta["citations"][0].startswith("PMID:")
    assert len(net.requests) == 2
    rec = res.data["records"][0]
    assert rec["pmid"] == "31452104" and rec["title"].startswith("Molegro")
    assert rec["doi"].startswith("10.1007") and rec["authors"]
    assert rec["url"].endswith("/31452104/")


def test_pubmed_fetch_and_errors(tmp_path: Path) -> None:
    http, _ = make_http(tmp_path, pm_router)
    conn = PubMedConnector(http=http)
    res = conn.fetch("PMID:31452104, 31452105")
    assert {r["pmid"] for r in res.data} == {"31452104", "31452105"}
    assert res.meta["citations"] == ["PMID:31452104", "PMID:31452105"]
    with pytest.raises(ConnectorInputError):
        conn.fetch("abc")
    with pytest.raises(ConnectorInputError):
        conn.search("  ")
    empty, _ = make_http(tmp_path / "e", lambda r: httpx.Response(200, text="<PubmedArticleSet/>"))
    with pytest.raises(ConnectorNotFound):
        PubMedConnector(http=empty).fetch("1")
    with pytest.raises(ConnectorError, match="malformed"):
        parse_pubmed_xml("<a>")


def test_pubmed_query_error_and_empty(tmp_path: Path) -> None:
    def router(r: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"esearchresult": {"ERROR": "bad term"}})

    http, _ = make_http(tmp_path, router)
    with pytest.raises(ConnectorInputError, match="bad term"):
        PubMedConnector(http=http).search("x")
    http2, net2 = make_http(
        tmp_path / "b",
        lambda r: httpx.Response(200, json={"esearchresult": {"count": "0", "idlist": []}}),
    )
    res = PubMedConnector(http=http2).search("zzzz")
    assert res.data["records"] == [] and len(net2.requests) == 1


# ---------------------------------------------------------------- openfda


def fda_router(r: httpx.Request) -> httpx.Response:
    search = r.url.params.get("search", "")
    path = r.url.path
    if path.endswith("event.json"):
        if r.url.params.get("count"):
            return json_resp("openfda_event_counts.json")
        if not search:
            return json_resp("openfda_total_all.json")
        if "AND" in search:
            return json_resp("openfda_total_drug_event.json")
        if "reactionmeddrapt" in search:
            return json_resp("openfda_total_event.json")
        return json_resp("openfda_total_drug.json")
    if path.endswith("label.json"):
        return json_resp("openfda_label.json")
    if path.endswith("enforcement.json"):
        return json_resp("openfda_enforcement.json")
    return httpx.Response(404)


def test_openfda_two_by_two_table(tmp_path: Path) -> None:
    http, net = make_http(tmp_path, fda_router)
    res = OpenFDAConnector(http=http).search("aspirin", endpoint="event", event="nausea")
    t = res.data["table"]
    n_drug, n_event, n_all, a = 785457, 778556, 20692690, 28870
    assert t == {"a": a, "b": n_drug - a, "c": n_event - a, "d": n_all - n_drug - n_event + a}
    assert sum(t.values()) == n_all
    assert res.data["event"] == "NAUSEA" and res.data["statement"] == FAERS_STATEMENT
    assert res.meta["faers_statement"] == FAERS_STATEMENT
    assert len(net.requests) == 4


def test_openfda_event_counts_and_statement(tmp_path: Path) -> None:
    http, net = make_http(tmp_path, fda_router, openfda_api_key="FDAKEY")
    res = OpenFDAConnector(settings=http.settings, http=http).search(
        "aspirin", endpoint="event", limit=3
    )
    assert res.data["reaction_counts"][0]["term"]
    assert res.meta["faers_statement"] == FAERS_STATEMENT
    p = net.requests[0].url.params
    assert p["count"] == "patient.reaction.reactionmeddrapt.exact" and p["api_key"] == "FDAKEY"
    assert "FDAKEY" not in res.source_url


def test_openfda_label_enforcement_fetch(tmp_path: Path) -> None:
    http, _ = make_http(tmp_path, fda_router)
    conn = OpenFDAConnector(http=http)
    label = conn.search("aspirin")
    assert label.data["total"] >= 1
    row = label.data["results"][0]
    assert row["set_id"] and label.meta["citations"][0] == f"setid:{row['set_id']}"
    enf = conn.search("aspirin", endpoint="enforcement")
    assert enf.data["results"][0]["recall_number"]
    assert enf.meta["citations"][0].startswith("recall:")
    one = conn.fetch(row["set_id"])
    assert one.data["set_id"] == row["set_id"]
    assert one.meta["faers_statement"] == FAERS_STATEMENT


def test_openfda_no_results_and_validation(tmp_path: Path) -> None:
    http, _ = make_http(tmp_path, lambda r: httpx.Response(404, json={"error": {}}))
    conn = OpenFDAConnector(http=http)
    empty = conn.search("nosuchdrug")
    assert empty.data == {"results": [], "total": 0}
    with pytest.raises(ConnectorNotFound):
        conn.search("nosuchdrug", endpoint="event")
    with pytest.raises(ConnectorNotFound):
        conn.fetch("abc")
    with pytest.raises(ConnectorNotFound):
        conn.search("x", endpoint="event", event="y")
    with pytest.raises(ConnectorInputError):
        conn.search("x", endpoint="bogus")
    with pytest.raises(ConnectorInputError):
        conn.search("")
    with pytest.raises(ConnectorInputError):
        conn.fetch('""')


# ---------------------------------------------------------------- dailymed


def dm_router(r: httpx.Request) -> httpx.Response:
    if r.url.path.endswith(".xml"):
        return httpx.Response(200, text=fx("dailymed_spl.xml"))
    return json_resp("dailymed_spls.json")


def test_dailymed_search_and_fetch(tmp_path: Path) -> None:
    http, net = make_http(tmp_path, dm_router)
    conn = DailyMedConnector(http=http)
    res = conn.search("aspirin", limit=2)
    assert net.requests[0].url.params["drug_name"] == "aspirin"
    assert res.data["spls"][0]["set_id"] and res.data["total"] > 2
    assert res.meta["citations"][0].startswith("setid:") and " v" in res.meta["citations"][0]
    set_id = res.data["spls"][0]["set_id"]
    spl = conn.fetch(set_id.upper())
    assert spl.data["set_id"] == "03774690-662b-1c30-e063-6294a90a3488"
    assert spl.data["version"] == "5" and spl.data["title"]
    assert spl.data["sections"] and spl.data["effective_time"]
    assert spl.meta["citations"] == ["setid:03774690-662b-1c30-e063-6294a90a3488 v5"]
    assert net.requests[1].url.path.endswith(f"{set_id.lower()}.xml")


def test_dailymed_validation_and_bad_xml(tmp_path: Path) -> None:
    http, _ = make_http(tmp_path, lambda r: httpx.Response(200, text="<a>"))
    conn = DailyMedConnector(http=http)
    with pytest.raises(ConnectorInputError):
        conn.fetch("not-a-uuid")
    with pytest.raises(ConnectorInputError):
        conn.search(" ")
    with pytest.raises(ConnectorError, match="malformed"):
        conn.fetch("03774690-662b-1c30-e063-6294a90a3488")


# ---------------------------------------------------------------- opentargets


def ot_router(r: httpx.Request) -> httpx.Response:
    query = json.loads(r.content)["query"]
    if "search(" in query:
        return json_resp("opentargets_search.json")
    if "tractability" in query:
        return json_resp("opentargets_tractability.json")
    if "disease(" in query:
        return json_resp("opentargets_disease.json")
    return json_resp("opentargets_associations.json")


def test_opentargets_search_records_release(tmp_path: Path) -> None:
    http, net = make_http(tmp_path, ot_router)
    res = OpenTargetsConnector(http=http).search("EGFR", entity="target", limit=2)
    body = json.loads(net.requests[0].content)
    assert body["variables"] == {"q": "EGFR", "n": 2, "e": ["target"]}
    assert res.data["hits"][0]["id"] == "ENSG00000146648"
    assert res.meta["platform_release"].startswith("26.09")
    assert res.meta["citations"][0] == "ENSG00000146648"


def test_opentargets_fetch_views(tmp_path: Path) -> None:
    http, _ = make_http(tmp_path, ot_router)
    conn = OpenTargetsConnector(http=http)
    assoc = conn.fetch("ENSG00000146648", limit=2)
    assert assoc.data["symbol"] == "EGFR" and assoc.data["associations"]
    assert {"disease_id", "disease", "score"} <= set(assoc.data["associations"][0])
    tract = conn.fetch("ENSG00000146648", view="tractability")
    assert tract.data["tractability"][0]["modality"]
    dis = conn.fetch("MONDO_0004979", limit=2)
    assert dis.data["kind"] == "disease" and dis.data["associations"][0]["symbol"]
    assert dis.meta["platform_release"]


def test_opentargets_errors(tmp_path: Path) -> None:
    def gql_error(r: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"errors": [{"message": "boom"}]})

    http, _ = make_http(tmp_path, gql_error)
    conn = OpenTargetsConnector(http=http)
    with pytest.raises(ConnectorError, match="boom"):
        conn.search("x")
    http2, _ = make_http(
        tmp_path / "b", lambda r: httpx.Response(200, json={"data": {"target": None}})
    )
    with pytest.raises(ConnectorNotFound):
        OpenTargetsConnector(http=http2).fetch("ENSG00000000000")
    with pytest.raises(ConnectorInputError):
        conn.search("x", entity="gene")
    with pytest.raises(ConnectorInputError):
        conn.fetch("ENSG00000146648", view="x")
    with pytest.raises(ConnectorInputError):
        conn.fetch(" ")
    with pytest.raises(ConnectorInputError):
        conn.search("")


# ---------------------------------------------------------------- uniprot, chembl


def test_uniprot_search_and_fetch(tmp_path: Path) -> None:
    def router(r: httpx.Request) -> httpx.Response:
        if r.url.path.endswith("P00533.json"):
            return json_resp("uniprot_P00533.json")
        return json_resp("uniprot_search.json")

    http, net = make_http(tmp_path, router)
    conn = UniProtConnector(http=http)
    res = conn.search("gene_exact:EGFR", organism="9606", reviewed="true", limit=1)
    q = net.requests[0].url.params["query"]
    assert q == "gene_exact:EGFR AND organism_id:9606 AND reviewed:true"
    first = json.loads(fx("uniprot_search.json"))["results"][0]
    assert res.data["entries"][0]["accession"] == first["primaryAccession"]
    assert res.data["entries"][0]["protein_name"]
    entry = conn.fetch("p00533")
    assert entry.data["reviewed"] is True and entry.data["entry_name"] == "EGFR_HUMAN"
    assert entry.data["function"] and entry.data["organism"] == "Homo sapiens"
    assert entry.meta["citations"] == ["UniProt:P00533"]
    with pytest.raises(ConnectorInputError):
        conn.fetch("not an accession")
    with pytest.raises(ConnectorInputError):
        conn.search("")


def test_chembl_molecule_activity_fetch(tmp_path: Path) -> None:
    def router(r: httpx.Request) -> httpx.Response:
        p = r.url.path
        if p.endswith("status.json"):
            return json_resp("chembl_status.json")
        if p.endswith("molecule/search.json"):
            return json_resp("chembl_molecule_search.json")
        if p.endswith("activity.json"):
            return json_resp("chembl_activity.json")
        return json_resp("chembl_molecule_CHEMBL25.json")

    http, net = make_http(tmp_path, router)
    conn = ChEMBLConnector(http=http)
    mol = conn.search("aspirin", limit=2)
    assert mol.data["molecules"][0]["chembl_id"] == "CHEMBL25"
    assert mol.meta["chembl_release"].startswith("ChEMBL_")
    act = conn.search("chembl25", kind="activity", limit=2)
    activity_calls = [q for q in net.requests if q.url.path.endswith("activity.json")]
    assert activity_calls[0].url.params["molecule_chembl_id"] == "CHEMBL25"
    assert act.data["activities"] and act.meta["citations"] == ["CHEMBL25"]
    one = conn.fetch("CHEMBL25")
    assert one.data["chembl_id"] == "CHEMBL25" and one.meta["citations"] == ["CHEMBL25"]
    for bad in (
        lambda: conn.fetch("aspirin"),
        lambda: conn.search("x", kind="target"),
        lambda: conn.search("", kind="activity"),
        lambda: conn.search("abc", kind="activity"),
        lambda: conn.search("CHEMBL25", kind="activity", target="zz"),
        lambda: conn.search(""),
    ):
        with pytest.raises(ConnectorInputError):
            bad()
    tgt = conn.search("", kind="activity", target="CHEMBL203")
    assert "activities" in tgt.data


def test_chembl_release_failure_is_not_fatal(tmp_path: Path) -> None:
    def router(r: httpx.Request) -> httpx.Response:
        if r.url.path.endswith("status.json"):
            return httpx.Response(500)
        return json_resp("chembl_molecule_CHEMBL25.json")

    http, _ = make_http(tmp_path, router)
    assert ChEMBLConnector(http=http).fetch("CHEMBL25").meta["chembl_release"] == ""


# ---------------------------------------------------------------- ct and cdisc library


def test_ct_connector(tmp_path: Path) -> None:
    settings = settings_for(tmp_path)
    conn = CTConnector(settings=settings)
    with pytest.raises(ConnectorError, match="not cached"):
        conn.search("MALE")
    install_package(settings, CT_FILE, "2024-03-29")
    hit = conn.search("MALE", codelist="SEX")
    assert hit.data["hits"] and hit.cached is True
    assert hit.meta["ct_version"] == "2024-03-29"
    cl = conn.fetch("SEX")
    assert cl.data["terms"] and cl.meta["citations"][0].startswith("CDISC CT 2024-03-29")
    with pytest.raises(ConnectorNotFound):
        conn.fetch("NOPE")
    with pytest.raises(ConnectorInputError):
        conn.search(" ")
    assert isinstance(conn, Connector) and conn.is_configured()


def test_cdisc_library_not_configured(tmp_path: Path) -> None:
    http, net = make_http(tmp_path, lambda r: httpx.Response(200, json={}))
    conn = CDISCLibraryConnector(http=http)
    assert conn.is_configured() is False
    with pytest.raises(ConnectorUnavailable, match="not configured"):
        conn.search("AE")
    with pytest.raises(ConnectorUnavailable):
        conn.fetch("/mdr/products")
    assert net.requests == []


def test_cdisc_library_configured(tmp_path: Path) -> None:
    http, net = make_http(
        tmp_path, lambda r: json_resp("cdisc_library_search.json"), cdisc_library_api_key="K1"
    )
    conn = CDISCLibraryConnector(settings=http.settings, http=http)
    res = conn.search("adverse", limit=1)
    assert net.requests[0].headers["api-key"] == "K1"
    assert len(res.data["items"]) == 1
    got = conn.fetch("mdr/sdtmig/3-4/datasets/AE")
    assert got.source_url.endswith("/mdr/sdtmig/3-4/datasets/AE")
    for bad in ("/other/x", "/mdr/../x", "/mdr/a?b=1"):
        with pytest.raises(ConnectorInputError):
            conn.fetch(bad)
    with pytest.raises(ConnectorInputError):
        conn.search("")


# ---------------------------------------------------------------- registry


def test_registry_builtins_and_unknown() -> None:
    names = list_connectors()
    for n in (
        "clinicaltrials",
        "pubmed",
        "openfda",
        "dailymed",
        "opentargets",
        "uniprot",
        "chembl",
        "ct",
        "cdisc_library",
    ):
        assert n in names
        assert isinstance(get_connector(n, Settings()), Connector)
    with pytest.raises(UnknownConnector):
        get_connector("nope")
    infos = {i.name: i for i in connector_info(Settings())}
    assert infos["pubmed"].configured and infos["pubmed"].source == "builtin"
    assert infos["cdisc_library"].configured is False


def test_registry_entry_point_plugin(monkeypatch: pytest.MonkeyPatch) -> None:
    class Plugin:
        name = "plugin"
        description = "third party"

        def __init__(self, settings: Settings | None = None) -> None:
            self.settings = settings

        def search(self, query: str, **params: Any) -> ConnectorResult:
            return ConnectorResult(data=query, source_url="x://plugin")

        def fetch(self, identifier: str, **params: Any) -> ConnectorResult:
            return ConnectorResult(data=identifier, source_url="x://plugin")

    class EP:
        name = "plugin"

        def load(self) -> Any:
            return Plugin

    class Broken:
        name = "broken"

        def load(self) -> Any:
            raise ImportError("missing dependency")

    monkeypatch.setattr(registry_mod, "_entry_points", lambda: {"plugin": EP(), "broken": Broken()})
    assert "plugin" in list_connectors()
    conn = get_connector("plugin", Settings())
    assert conn.search("q").data == "q"
    infos = {i.name: i for i in connector_info(Settings())}
    assert infos["plugin"].source == "entry-point" and infos["plugin"].description == "third party"
    assert infos["broken"].configured is False and "failed to load" in infos["broken"].description


def test_default_settings_used_when_none(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("PHARMASKILLS_CACHE_DIR", str(tmp_path / "c"))
    conn = ClinicalTrialsConnector()
    assert conn.settings.resolved_cache_dir() == tmp_path / "c"
    assert load_settings().resolved_cache_dir() == tmp_path / "c"


# ---------------------------------------------------------------- CLI


@pytest.fixture
def cli_net(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Net:
    """Route CLI connector construction onto a mock transport."""
    holder: dict[str, Net] = {}

    def router(r: httpx.Request) -> httpx.Response:
        host = r.url.host
        if host == "clinicaltrials.gov":
            return ct_router(r)
        if host == "eutils.ncbi.nlm.nih.gov":
            return pm_router(r)
        if host == "offline.example":
            raise httpx.ConnectError("down", request=r)
        return httpx.Response(404)

    net = Net(router)
    holder["net"] = net
    http = HttpClient(
        settings_for(tmp_path),
        transport=httpx.MockTransport(net),
        sleep=lambda s: None,
    )
    real = get_connector

    def fake_get(name: str, settings: Settings | None = None, http_: Any = None) -> Connector:
        return real(name, settings or http.settings, http)

    monkeypatch.setattr(cli_connectors, "get_connector", fake_get)
    monkeypatch.setenv("PHARMASKILLS_CACHE_DIR", str(tmp_path / "cache"))
    return net


def test_cli_search_json_and_text(cli_net: Net) -> None:
    from pharmaskills.cli import app

    out = runner.invoke(
        app,
        [
            "connectors",
            "clinicaltrials",
            "search",
            "asthma",
            "--limit",
            "2",
            "--param",
            "status=recruiting",
            "--json",
        ],
    )
    assert out.exit_code == 0, out.output
    payload = json.loads(out.output)
    assert payload["ok"] and payload["data"]["connector"] == "clinicaltrials"
    assert payload["data"]["meta"]["citations"]
    txt = runner.invoke(app, ["connectors", "clinicaltrials", "search", "asthma", "-n", "1"])
    assert txt.exit_code == 0 and "NCT" in txt.output and "citations:" in txt.output


def test_cli_fetch_and_exit_codes(cli_net: Net) -> None:
    from pharmaskills.cli import app

    ok = runner.invoke(app, ["connectors", "clinicaltrials", "fetch", "NCT00000620", "--json"])
    assert ok.exit_code == 0
    bad_id = runner.invoke(app, ["connectors", "clinicaltrials", "fetch", "oops", "--json"])
    assert bad_id.exit_code == 2 and json.loads(bad_id.output)["exit_code"] == 2
    bad_param = runner.invoke(
        app, ["connectors", "clinicaltrials", "search", "x", "--param", "novalue"]
    )
    assert bad_param.exit_code == 2 and "key=value" in bad_param.output
    fetched = runner.invoke(app, ["connectors", "pubmed", "fetch", "999", "--json"])
    assert fetched.exit_code == 0


def test_cli_not_found_is_validation(cli_net: Net, monkeypatch: pytest.MonkeyPatch) -> None:
    from pharmaskills.cli import app

    monkeypatch.setattr(
        ClinicalTrialsConnector,
        "fetch",
        lambda self, identifier, **p: (_ for _ in ()).throw(ConnectorNotFound("not found: x")),
    )
    res = runner.invoke(app, ["connectors", "clinicaltrials", "fetch", "NCT00000620"])
    assert res.exit_code == 2 and "not found" in res.output


def test_cli_network_unavailable_exit_1(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from pharmaskills.cli import app

    def router(r: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("down", request=r)

    http = HttpClient(
        settings_for(tmp_path), transport=httpx.MockTransport(router), sleep=lambda s: None
    )
    monkeypatch.setattr(
        cli_connectors, "get_connector", lambda name, settings=None: get_connector(name, None, http)
    )
    res = runner.invoke(app, ["connectors", "pubmed", "search", "aspirin", "--json"])
    assert res.exit_code == 1
    payload = json.loads(res.output)
    assert payload["ok"] is False and payload["summary"].startswith("network unavailable:")


def test_cli_cdisc_library_not_configured(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    from pharmaskills.cli import app

    monkeypatch.delenv("CDISC_LIBRARY_API_KEY", raising=False)
    monkeypatch.setenv("PHARMASKILLS_CACHE_DIR", str(tmp_path))
    res = runner.invoke(app, ["connectors", "cdisc-library", "search", "AE", "--json"])
    assert res.exit_code == 1
    assert "not configured" in json.loads(res.output)["summary"]


def test_cli_list_and_build_query() -> None:
    from pharmaskills.cli import app

    res = runner.invoke(app, ["connectors", "list", "--json"])
    assert res.exit_code == 0
    names = [c["name"] for c in json.loads(res.output)["data"]["connectors"]]
    assert "pubmed" in names and "cdisc_library" in names
    q = runner.invoke(
        app,
        [
            "connectors",
            "pubmed",
            "build-query",
            "-t",
            "aspirin",
            "-m",
            "Stroke",
            "--date-range",
            "2019:2023",
            "--json",
        ],
    )
    assert q.exit_code == 0
    query = json.loads(q.output)["data"]["query"]
    assert "aspirin[Title/Abstract]" in query and '"Stroke"[MeSH Terms]' in query
    assert runner.invoke(app, ["connectors", "pubmed", "build-query"]).exit_code == 2
    assert runner.invoke(app, ["connectors", "list"]).exit_code == 0
    for args in (["connectors", "--help"], ["connectors", "pubmed", "search", "--help"]):
        assert runner.invoke(app, args).exit_code == 0


def test_cli_summary_helpers() -> None:
    res = ConnectorResult(
        data={"name": "x", "count": 3, "rows": [{"id": "1", "title": "t"}]},
        source_url="https://s",
        meta={"citations": ["A"], "faers_statement": "unverified"},
    )
    text = cli_connectors.summarise("c", "search", res)
    assert "1  t" in text and "citations: A" in text and "note: unverified" in text
    scalar = cli_connectors.summarise(
        "c", "fetch", ConnectorResult(data={"a": "b"}, source_url="u")
    )
    assert "a: b" in scalar


def test_normalise_study_exposes_site_count_countries_and_eligibility() -> None:
    from pharmaskills.connectors.clinicaltrials import normalise_study

    raw = {
        "protocolSection": {
            "identificationModule": {"nctId": "NCT00000001"},
            "contactsLocationsModule": {
                "locations": [{"country": "Germany"}, {"country": "France"}, {"country": "Germany"}]
            },
            "eligibilityModule": {"eligibilityCriteria": "Inclusion: adults"},
        }
    }
    s = normalise_study(raw)
    assert s["site_count"] == 3 and s["countries"] == ["France", "Germany"]
    assert s["eligibility"].startswith("Inclusion")
    empty = normalise_study({"protocolSection": {"identificationModule": {"nctId": "NCT00000002"}}})
    assert empty["site_count"] is None and empty["countries"] == []
