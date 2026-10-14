"""Epic E2 gate: the SDTM flagship on PSK-001 and PSK-002 (PRD s11.9)."""

from __future__ import annotations

import json
import shutil
import time
from pathlib import Path

import pytest
from typer.testing import CliRunner

from pharmaskills.cli import app
from pharmaskills.config import load_settings
from pharmaskills.ct import parse_package
from pharmaskills.sdtm import review as review_mod
from pharmaskills.sdtm.benchmark import benchmark_study, equivalent, spec_accuracy
from pharmaskills.sdtm.models import FakeModelClient
from pharmaskills.sdtm.propose import skeleton_spec
from pharmaskills.sdtm.run import run_study
from pharmaskills.sdtm.spec import dump_spec, load_spec
from pharmaskills.sdtm.validate import load_xpt_datasets
from pharmaskills.util.hashing import sha256_tree

pytestmark = pytest.mark.integration

ROOT = Path(__file__).resolve().parents[2]
STUDIES = ROOT / "synthetic" / "studies"
CT_FILE = ROOT / "tests" / "fixtures" / "ct" / "sdtm_terminology_subset.txt"
CT = parse_package(CT_FILE, "fixture")
runner = CliRunner()


@pytest.fixture
def work(tmp_path: Path) -> Path:
    def make(name: str) -> Path:
        dst = tmp_path / name
        shutil.copytree(STUDIES / name, dst)
        return dst

    return make  # type: ignore[return-value]


@pytest.mark.parametrize("name", ["PSK-001", "PSK-002"])
def test_gold_spec_run_is_clean_complete_and_fast(name: str, work) -> None:  # type: ignore[no-untyped-def]
    root = work(name)
    t0 = time.time()
    s = run_study(root, load_settings(env={}), CT, root / "gold" / "spec.yaml", max_iter=0)
    assert time.time() - t0 < 120
    assert s.ok, s.to_dict()
    assert s.build_errors == 0 and s.validation_errors == 0
    assert set(s.datasets) == {"AE", "CM", "DM", "EX", "LB", "SUPPAE", "SUPPDM", "TS", "VS"}
    out = root / "out"
    for expected in (
        "define/define.xml",
        "define/define.html",
        "csdrg.md",
        "csdrg.docx",
        "traceability.csv",
        "validation_report.json",
        "run_manifest.json",
        "review_queue.xlsx",
        "sdtm/xpt/dm.xpt",
        "sdtm/json/dm.json",
    ):
        assert (out / expected).is_file(), expected
    manifest = json.loads((out / "run_manifest.json").read_text())
    assert all(c["passed"] for c in manifest["verification"])
    assert manifest["versions"]["validation_engine"].startswith("pharmaskills-native")
    assert any(
        i["path"].endswith("ae.csv") or i["path"].endswith("adverse_events.csv")
        for i in manifest["inputs"]
    )
    # honesty: the report must say it is not CORE
    report = json.loads((out / "validation_report.json").read_text())
    assert report["engine"] == "pharmaskills-native"
    assert any("not by CDISC CORE" in n for n in report["notes"])
    text = (out / "csdrg.md").read_text()
    assert "DRAFT - generated with" in text and "Provenance" in text


@pytest.mark.parametrize("name", ["PSK-001", "PSK-002"])
def test_acceptance_metrics_against_gold(name: str) -> None:
    res = benchmark_study(STUDIES / name, load_settings(env={}), CT)
    assert res.errors == 0
    assert res.record_match >= 0.98 and res.spec_accuracy >= 0.95
    assert res.rebuild_identical


def test_rebuild_is_byte_identical(work) -> None:  # type: ignore[no-untyped-def]
    root = work("PSK-001")
    settings = load_settings(env={})
    run_study(root, settings, CT, root / "gold" / "spec.yaml", max_iter=0)
    first = sha256_tree(root / "out" / "sdtm")
    shutil.rmtree(root / "out")
    run_study(root, settings, CT, root / "gold" / "spec.yaml", max_iter=0)
    assert sha256_tree(root / "out" / "sdtm") == first


def test_every_sdtm_record_traces_to_a_raw_row(work) -> None:  # type: ignore[no-untyped-def]
    import polars as pl

    root = work("PSK-001")
    s = run_study(root, load_settings(env={}), CT, root / "gold" / "spec.yaml", max_iter=0)
    trace = pl.read_csv(root / "out" / "traceability.csv")
    ds = load_xpt_datasets(root / "out" / "sdtm" / "xpt")
    assert trace.filter(pl.col("raw_file").is_null()).height == 0
    for name in ("AE", "CM", "DM", "EX", "LB", "VS", "TS"):
        assert trace.filter(pl.col("domain") == name).height == ds[name].df.height, name
    assert s.ok


def test_model_path_from_raw_data_without_a_spec(work) -> None:  # type: ignore[no-untyped-def]
    """PSK-002 is the hold-out study: propose from raw data with a recorded model answer."""
    root = work("PSK-002")
    gold_text = dump_spec(load_spec(root / "gold" / "spec.yaml"))
    client = FakeModelClient([f"```yaml\n{gold_text}\n```"])
    shutil.rmtree(root / "gold")
    s = run_study(root, load_settings(env={}), CT, None, client, auto_approve_above=0.8, max_iter=0)
    assert s.ok, s.to_dict()
    assert (root / "spec.yaml").is_file() and (root / "out" / "profile.json").is_file()
    assert s.unapproved == 0 and len(client.calls) == 1


def test_skeleton_alone_is_measurably_below_the_model_target(work) -> None:  # type: ignore[no-untyped-def]
    """Honest baseline: the deterministic skeleton is a starting point, not the 95 percent bar."""
    root = work("PSK-001")
    from pharmaskills.sdtm.pipeline import load_study_folder

    f = load_study_folder(root)
    skel, _ = skeleton_spec(f.study, f.raw, CT)
    matched, total, _per = spec_accuracy(load_spec(root / "gold" / "spec.yaml"), skel)
    assert 0.15 < matched / total < 0.95
    # equivalence is strict about the operation and parameters
    gold = load_spec(root / "gold" / "spec.yaml")
    sev = gold.domains["AE"].variables["AESEV"]
    other = sev.model_copy(update={"values": {"Mild": "SEVERE"}})
    assert equivalent(sev, sev, "ae", "ae") and not equivalent(sev, other, "ae", "ae")


def test_review_gate_queue_and_auto_approve(work) -> None:  # type: ignore[no-untyped-def]
    root = work("PSK-001")
    spec = load_spec(root / "gold" / "spec.yaml")
    low = spec.model_copy(deep=True)
    low.domains["AE"].variables["AESEV"].confidence = 0.4
    low.domains["AE"].variables["AESEV"].status = "proposed"
    queue = review_mod.build_review_queue(low, 0.8)
    assert any(r.variable == "AESEV" and "0.40" in r.reason for r in queue)
    approved = review_mod.auto_approve(low, 0.8)
    assert approved.domains["AE"].variables["AESEV"].status == "proposed"
    assert approved.domains["AE"].variables["AETERM"].status in ("approved", "auto_approved")
    assert any(v == "AESEV" for _, v, _ in review_mod.unapproved_rows(approved))


def test_cli_workflow_init_profile_propose_review_run(work) -> None:  # type: ignore[no-untyped-def]
    root = work("PSK-001")
    ct = ["--ct-file", str(CT_FILE)]
    s = str(root)
    shutil.rmtree(root / "gold")
    (root / "study.yaml").unlink()
    init = runner.invoke(
        app, ["sdtm", "init", s, "--protocol", str(root / "protocol.docx"), "--json"]
    )
    assert init.exit_code == 0 and (root / "study.yaml").is_file()
    prof = runner.invoke(app, ["sdtm", "profile", s, "--json"])
    assert prof.exit_code == 0 and "ae" in json.loads(prof.stdout)["data"]["files"]
    prop = runner.invoke(app, ["sdtm", "propose", s, "--no-model", *ct, "--json"])
    payload = json.loads(prop.stdout)
    assert (root / "spec.yaml").is_file() and "skeleton" in " ".join(payload["data"]["notes"])
    # the skeleton is incomplete by design: validation reports exactly what is missing
    vs = runner.invoke(app, ["sdtm", "validate-spec", s, *ct, "--json"])
    assert vs.exit_code in (0, 2)
    explain = runner.invoke(app, ["sdtm", "explain", "AE.AESEV", "--json"])
    assert explain.exit_code == 0 and json.loads(explain.stdout)["data"]["codelist"] == "C66769"
    assert runner.invoke(app, ["sdtm", "explain", "AE.NOPE"]).exit_code == 2


def test_cli_build_validate_document_with_gold_spec(work) -> None:  # type: ignore[no-untyped-def]
    root = work("PSK-002")
    s, spec = str(root), str(root / "gold" / "spec.yaml")
    ct = ["--ct-file", str(CT_FILE)]
    b = runner.invoke(app, ["sdtm", "build", s, "--spec", spec, *ct, "--json"])
    assert b.exit_code == 0, b.stdout
    v = runner.invoke(app, ["sdtm", "validate", s, *ct, "--json"])
    assert v.exit_code == 0 and json.loads(v.stdout)["data"]["engine"] == "pharmaskills-native"
    core = runner.invoke(app, ["sdtm", "validate", s, "--engine", "core", *ct])
    assert core.exit_code == 1 and "PHARMASKILLS_CORE_PATH" in core.stdout
    d = runner.invoke(app, ["sdtm", "document", s, "--spec", spec, *ct, "--json"])
    assert d.exit_code == 0 and (root / "out" / "define" / "define.xml").is_file()
    rv = runner.invoke(app, ["sdtm", "review", s, "--spec", spec, "--auto-approve-above", "0.8"])
    assert rv.exit_code == 0 and (root / "out" / "review_queue.xlsx").is_file()
    bad = runner.invoke(app, ["sdtm", "run", str(root / "nope"), *ct])
    assert bad.exit_code == 1
    nosyn = runner.invoke(app, ["sdtm", "validate", str(root / "empty"), *ct])
    assert nosyn.exit_code == 1


def test_cli_repair_and_run_report_exit_codes(work) -> None:  # type: ignore[no-untyped-def]
    root = work("PSK-001")
    spec = load_spec(root / "gold" / "spec.yaml")
    spec.domains["AE"].variables["AESEV"].values = {"Mild": "MILD", "Severe": "SEVERE"}
    broken = root / "broken_spec.yaml"
    broken.write_text(dump_spec(spec))
    ct = ["--ct-file", str(CT_FILE)]
    res = runner.invoke(
        app, ["sdtm", "repair", str(root), "--spec", str(broken), "--no-model", *ct, "--json"]
    )
    data = json.loads(res.stdout)["data"]
    assert res.exit_code == 0, res.stdout
    assert data["repair"]["converged"] is True
    assert data["repair"]["iterations"][0]["changes"][0]["variable"] == "AESEV"


def test_benchmark_cli(tmp_path: Path) -> None:
    out = tmp_path / "bench.json"
    res = runner.invoke(
        app, ["bench", "sdtm", "PSK-001", "--ct-file", str(CT_FILE), "--out", str(out), "--json"]
    )
    assert res.exit_code == 0, res.stdout
    study = json.loads(out.read_text())["studies"][0]
    assert study["errors"] == 0 and study["rebuild_identical"] and study["record_match"] == 1.0
