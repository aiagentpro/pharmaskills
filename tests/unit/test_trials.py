"""Tests for trials landscape and feasibility tools."""

from __future__ import annotations

import csv
import json
from datetime import date
from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner

from pharmaskills.cli_trials import app
from pharmaskills.trials.feasibility import (
    build_feasibility,
    exclusion_lines,
    load_themes,
    study_rate,
)
from pharmaskills.trials.landscape import UNASSIGNED, assign_mechanism, build_landscape
from pharmaskills.trials.studies import (
    PHASE_NOT_STATED,
    Study,
    StudyInputError,
    load_mechanism_map,
    load_studies,
    normalise_phase,
    parse_date,
)

runner = CliRunner()

ELIG = """Inclusion Criteria:
- Age 18 or older
Exclusion Criteria:
- History of pancreatitis
- Pregnant or breast-feeding women
* Known hypersensitivity to the study drug
"""


def raw(
    nct: str,
    status: str = "COMPLETED",
    phases: list[str] | None = None,
    start: str | None = "2020-01-01",
    end: str | None = "2021-01-01",
    n: int | None = 120,
    sites: list[str] | None = None,
    sponsor: str = "Acme",
    elig: str = ELIG,
    iv: str = "drugx",
) -> dict[str, Any]:
    status_mod: dict[str, Any] = {"overallStatus": status}
    if start:
        status_mod["startDateStruct"] = {"date": start}
    if end:
        status_mod["completionDateStruct"] = {"date": end}
    design: dict[str, Any] = {"phases": phases or ["PHASE3"]}
    if n is not None:
        design["enrollmentInfo"] = {"count": n}
    section: dict[str, Any] = {
        "identificationModule": {"nctId": nct, "briefTitle": f"Trial {nct}"},
        "statusModule": status_mod,
        "sponsorCollaboratorsModule": {"leadSponsor": {"name": sponsor}},
        "conditionsModule": {"conditions": ["obesity"]},
        "designModule": design,
        "armsInterventionsModule": {"interventions": [{"name": iv, "type": "DRUG"}]},
        "eligibilityModule": {"eligibilityCriteria": elig},
    }
    if sites is not None:
        section["contactsLocationsModule"] = {"locations": [{"country": c} for c in sites]}
    return {"protocolSection": section, "hasResults": False}


def write(tmp_path: Path, studies: list[dict[str, Any]], wrap: str = "studies") -> Path:
    p = tmp_path / "studies.json"
    payload: Any = {"studies": studies}
    if wrap == "list":
        payload = studies
    elif wrap == "connector":
        payload = {"data": {"studies": studies}}
    elif wrap == "cli":
        payload = {"data": {"connector": "clinicaltrials", "data": {"studies": studies}}}
    p.write_text(json.dumps(payload))
    return p


def test_normalise_phase_variants() -> None:
    assert normalise_phase(["PHASE1", "PHASE2"]) == "Phase 1/2"
    assert normalise_phase("Phase 2") == "Phase 2"
    assert normalise_phase("II/III") == "Phase 2/3"
    assert normalise_phase(["EARLY_PHASE1"]) == "Early Phase 1"
    assert normalise_phase(["NA"]) == PHASE_NOT_STATED
    assert normalise_phase(None) == PHASE_NOT_STATED
    assert normalise_phase("") == PHASE_NOT_STATED


def test_parse_date_partial_month() -> None:
    assert parse_date("2024-02") == date(2024, 2, 1)
    assert parse_date("2024-02", end=True) == date(2024, 2, 29)
    assert parse_date("2024-12", end=True) == date(2024, 12, 31)
    assert parse_date("2024-02-10") == date(2024, 2, 10)
    assert parse_date("garbage") is None
    assert parse_date(None) is None
    assert parse_date("2024-13") is None


def test_load_raw_connector_and_list_layouts(tmp_path: Path) -> None:
    rec = raw("NCT00000001", sites=["US", "DE"])
    for wrap in ("studies", "list", "connector", "cli"):
        studies = load_studies(write(tmp_path, [rec, rec], wrap))
        assert len(studies) == 1  # duplicate dropped
        assert studies[0].site_count == 2
        assert studies[0].link.endswith("/NCT00000001")


def test_load_connector_normalised_record(tmp_path: Path) -> None:
    rec = {
        "nct_id": "nct00000002",
        "title": "T",
        "status_code": "COMPLETED",
        "phases": ["PHASE2"],
        "sponsor": "S",
        "enrollment": "50",
        "start_date": "2020-01",
        "completion_date": "2021-01",
        "interventions": [{"name": "drugx"}, "placebo"],
        "locations": [{"country": "US"}],
        "mechanism": "mech",
    }
    s = load_studies(write(tmp_path, [rec], "connector"))[0]
    assert (s.nct_id, s.phase, s.enrollment, s.site_count) == ("NCT00000002", "Phase 2", 50, 1)
    assert s.interventions == ["drugx", "placebo"]
    assert s.countries == ["US"]
    assert s.mechanism == "mech"


def test_load_errors(tmp_path: Path) -> None:
    with pytest.raises(StudyInputError):
        load_studies(tmp_path / "missing.json")
    bad = tmp_path / "bad.json"
    bad.write_text("{not json")
    with pytest.raises(StudyInputError):
        load_studies(bad)
    bad.write_text('{"other": 1}')
    with pytest.raises(StudyInputError):
        load_studies(bad)
    bad.write_text("[1, 2]")
    with pytest.raises(StudyInputError):
        load_studies(bad)
    single = tmp_path / "single.json"
    single.write_text(json.dumps(raw("NCT00000003")))
    assert len(load_studies(single)) == 1


def test_mechanism_map(tmp_path: Path) -> None:
    p = tmp_path / "m.yaml"
    p.write_text("DrugX: Mech X\n")
    mapping = load_mechanism_map(p)
    assert mapping == {"drugx": "Mech X"}
    s = Study(nct_id="NCT00000004", interventions=["DrugX 1 mg"])
    assert assign_mechanism(s, mapping) == "Mech X"
    assert assign_mechanism(Study(nct_id="NCT00000005"), mapping) == UNASSIGNED
    p.write_text("- a\n")
    with pytest.raises(StudyInputError):
        load_mechanism_map(p)
    with pytest.raises(StudyInputError):
        load_mechanism_map(tmp_path / "nope.yaml")


def test_landscape_separates_withdrawn_and_flags_minimum(tmp_path: Path) -> None:
    recs = [
        raw("NCT00000010", sponsor="A", end="2030-01-01", status="RECRUITING"),
        raw("NCT00000011", sponsor="A", phases=["PHASE1", "PHASE2"]),
        raw("NCT00000012", sponsor="B", status="WITHDRAWN", n=0),
        raw("NCT00000013", sponsor="B", phases=["NA"], end=None),
    ]
    studies = load_studies(write(tmp_path, recs))
    rep = build_landscape(studies, {"drugx": "Mech"}, date(2026, 1, 1), min_trials=10)
    assert rep["total_studies"] == 4
    assert rep["withdrawn_studies"] == 1
    assert rep["active_studies"] == 3
    assert rep["meets_minimum"] is False
    assert any("only 4 trials" in w for w in rep["warnings"])
    assert rep["withdrawn"][0]["nct_id"] == "NCT00000012"
    assert [d["name"] for d in rep["by_phase"]][0] == "Phase 1/2"
    assert rep["upcoming_readouts"][0]["nct_id"] == "NCT00000010"
    readouts = {r["nct_id"]: r["readout"] for r in rep["programs"]}
    assert readouts["NCT00000011"] == "past"
    assert readouts["NCT00000013"] == "no completion date"
    assert readouts["NCT00000012"] == "withdrawn"
    assert rep["by_mechanism"][0] == {"name": "Mech", "trials": 3}


def test_landscape_invalid_nct_excluded() -> None:
    rep = build_landscape([Study(nct_id="NCT123"), Study(nct_id="NCT00000020")], min_trials=1)
    assert rep["invalid_nct_ids"] == ["NCT123"]
    assert rep["total_studies"] == 1


def test_study_rate_requires_all_inputs() -> None:
    base = Study(
        nct_id="NCT00000030",
        status_code="COMPLETED",
        enrollment=300,
        site_count=10,
        start_date=date(2020, 1, 1),
        completion_date=date(2021, 1, 1),
    )
    months, rate, reason = study_rate(base)
    assert reason == ""
    assert months == pytest.approx(366 / 30.4375)
    assert rate == pytest.approx(300 / 10 / (366 / 30.4375))
    cases = {
        "site count missing": {"site_count": None},
        "enrolment count missing": {"enrollment": 0},
        "start date missing": {"start_date": None},
        "completion date missing": {"completion_date": None},
        "not COMPLETED": {"status_code": "RECRUITING"},
        "not after start": {"completion_date": date(2019, 1, 1)},
    }
    for needle, change in cases.items():
        s = Study(**{**base.__dict__, **change})
        _, r, why = study_rate(s)
        assert r is None
        assert needle in why
    _, r, _ = study_rate(Study(**{**base.__dict__, "status_code": "RECRUITING"}), False)
    assert r is not None


def test_feasibility_excludes_without_sites_and_summarises(tmp_path: Path) -> None:
    recs = [
        raw("NCT00000040", sites=["US", "US", "DE"], n=60),
        raw("NCT00000041", sites=["US"], n=30),
        raw("NCT00000042", sites=None),
        raw("NCT00000043", sites=["FR"], status="TERMINATED"),
    ]
    rep = build_feasibility(load_studies(write(tmp_path, recs)))
    assert rep["total_studies"] == 4
    assert rep["evaluable_studies"] == 2
    reasons = {e["nct_id"]: e["reason"] for e in rep["excluded_studies"]}
    assert "site count missing" in reasons["NCT00000042"]
    assert "TERMINATED" in reasons["NCT00000043"]
    rs = rep["rate_summary"]
    assert rs["minimum"] <= rs["median"] <= rs["maximum"]
    assert rep["countries"][0] == {"country": "US", "trials": 2, "sites": 3}
    assert rep["trials_with_exclusion_text"] == 4
    themes = {t["theme"]: t["trials"] for t in rep["exclusion_themes"]}
    assert themes["Pancreatitis"] == 4
    assert any(p["phrase"] == "history of pancreatitis" for p in rep["exclusion_phrases"])
    assert any("lower bound" in n for n in rep["notes"])


def test_feasibility_no_evaluable_has_empty_summary() -> None:
    rep = build_feasibility([Study(nct_id="NCT00000050", status_code="COMPLETED")])
    assert rep["evaluable_studies"] == 0
    assert rep["rate_summary"] == {"n": 0}


def test_exclusion_lines_and_themes(tmp_path: Path) -> None:
    assert exclusion_lines(ELIG)[0] == "History of pancreatitis"
    assert exclusion_lines("no sections here") == []
    t = tmp_path / "t.yaml"
    t.write_text("Panc: [pancreatitis]\n")
    assert load_themes(t) == {"Panc": ["pancreatitis"]}
    assert load_themes(None)
    t.write_text("- x\n")
    with pytest.raises(ValueError):
        load_themes(t)


def test_cli_landscape_and_feasibility(tmp_path: Path) -> None:
    recs = [raw(f"NCT0000{i:04d}", sites=["US"], sponsor=f"S{i % 3}") for i in range(12)]
    src = write(tmp_path, recs)
    out = tmp_path / "o" / "landscape.json"
    res = runner.invoke(
        app, ["landscape", "--input", str(src), "--out", str(out), "--as-of", "2026-01-01"]
    )
    assert res.exit_code == 0, res.output
    rows = list(csv.DictReader((tmp_path / "o" / "programs.csv").open()))
    assert len(rows) == 12
    assert rows[0]["nct_link"].startswith("https://clinicaltrials.gov/study/NCT")
    assert json.loads(out.read_text())["meets_minimum"] is True

    fe = tmp_path / "f" / "feasibility.json"
    res = runner.invoke(app, ["feasibility", "--input", str(src), "--out", str(fe), "--json"])
    assert res.exit_code == 0, res.output
    assert json.loads(res.output)["data"]["evaluable_studies"] == 12
    assert (tmp_path / "f" / "comparators.csv").is_file()


def test_cli_exit_codes(tmp_path: Path) -> None:
    src = write(tmp_path, [raw("NCT00000060", sites=None)])
    res = runner.invoke(app, ["landscape", "--input", str(src), "--out", str(tmp_path / "l.json")])
    assert res.exit_code == 2  # fewer than 10 trials
    res = runner.invoke(
        app, ["feasibility", "--input", str(src), "--out", str(tmp_path / "f.json")]
    )
    assert res.exit_code == 2  # nothing evaluable
    res = runner.invoke(app, ["landscape", "--input", str(tmp_path / "none.json")])
    assert res.exit_code == 1
    res = runner.invoke(app, ["landscape", "--input", str(src), "--as-of", "yesterday"])
    assert res.exit_code == 1
    res = runner.invoke(app, ["feasibility", "--input", str(src), "--themes", str(tmp_path / "x")])
    assert res.exit_code == 1
    mm = tmp_path / "mm.yaml"
    mm.write_text("drugx: M\n")
    res = runner.invoke(
        app,
        [
            "landscape",
            "--input",
            str(src),
            "--mechanism-map",
            str(mm),
            "--out",
            str(tmp_path / "l2.json"),
            "--csv",
            str(tmp_path / "c.csv"),
            "--min-trials",
            "1",
        ],
    )
    assert res.exit_code == 0


def test_load_many_merges_and_dedupes(tmp_path: Path) -> None:
    from pharmaskills.trials.studies import load_many

    a = tmp_path / "a.json"
    b = tmp_path / "b.json"
    a.write_text(json.dumps({"studies": [raw("NCT00000070"), raw("NCT00000071")]}))
    b.write_text(json.dumps({"studies": [raw("NCT00000071"), raw("NCT00000072")]}))
    assert [s.nct_id for s in load_many([a, b])] == ["NCT00000070", "NCT00000071", "NCT00000072"]
    res = runner.invoke(
        app,
        [
            "landscape",
            "--input",
            str(a),
            "--input",
            str(b),
            "--min-trials",
            "3",
            "--out",
            str(tmp_path / "l.json"),
        ],
    )
    assert res.exit_code == 0, res.output
