"""Epic E3 gate: deterministic tools, connectors and the MCP server through the real CLI."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
import typer
from typer.main import get_command
from typer.testing import CliRunner

from pharmaskills.cli import app
from pharmaskills.sdtm.xpt import write_xpt

pytestmark = pytest.mark.integration

ROOT = Path(__file__).resolve().parents[2]
runner = CliRunner()


def call(*args: str) -> tuple[int, dict[str, Any]]:
    res = runner.invoke(app, [*args, "--json"])
    try:
        payload = json.loads(res.stdout)
    except ValueError:
        payload = {"raw": res.stdout}
    return res.exit_code, payload


def leaves() -> list[tuple[str, ...]]:
    """Every leaf command path of the CLI."""
    out: list[tuple[str, ...]] = []

    def walk(cmd: Any, path: tuple[str, ...]) -> None:
        subs = getattr(cmd, "commands", None)
        if subs:
            for name, sub in sorted(subs.items()):
                walk(sub, (*path, name))
        else:
            out.append(path)

    walk(get_command(app), ())
    return out


# ---------------------------------------------------------------- contract tests
def test_every_command_has_help_and_json_option() -> None:
    missing_json: list[str] = []
    for path in leaves():
        if path[-1] == "status":  # placeholder for a group delivered later
            continue
        res = runner.invoke(app, [*path, "--help"])
        assert res.exit_code == 0, path
        if "--json" not in res.stdout and path not in {("mcp", "serve")}:
            missing_json.append(" ".join(path))
    assert missing_json == [], missing_json


def test_expected_groups_and_prd_commands_exist() -> None:
    have = {" ".join(p) for p in leaves()}
    required = {
        "sdtm run",
        "sdtm build",
        "sdtm validate",
        "sdtm repair",
        "ct sync",
        "ct lookup",
        "define build",
        "define validate",
        "send validate",
        "docs check-structure",
        "docs trace-numbers",
        "docs check-icf",
        "docs readability",
        "docs banner",
        "docs detect-pii",
        "stats sample-size",
        "stats nca",
        "stats hed",
        "stats disproportionality",
        "stats shelf-life",
        "stats icer",
        "stats budget-impact",
        "chem profile",
        "chem alerts",
        "cmc impurity-thresholds",
        "cmc solvent-limits",
        "cmc elemental",
        "cmc stability-conditions",
        "safety build-e2b",
        "safety validate-e2b",
        "safety minimum-criteria",
        "safety seriousness",
        "reg ind-checklist",
        "reg ctd-map",
        "connectors list",
        "mcp serve",
        "mcp install",
        "doctor",
        "pubmed build-query",
    }
    assert required <= have, sorted(required - have)


def test_mcp_exposes_every_json_command_with_schemas() -> None:
    from pharmaskills.mcp_server import build_tool_specs

    specs = build_tool_specs()
    names = {s.name for s in specs}
    for must in (
        "sdtm_build",
        "ct_lookup",
        "stats_sample_size",
        "safety_validate_e2b",
        "pubmed_search",
        "skills_list",
        "doctor",
    ):
        assert must in names, must
    assert not any(n.startswith("mcp_") for n in names)
    for s in specs:
        assert s.input_schema.get("type") == "object"
    assert len(names) >= 60


def test_tool_accuracy_suite_is_100_percent() -> None:
    code, payload = call("bench", "tools", "--out", str(ROOT / "bench" / "results" / "_tools.json"))
    (ROOT / "bench" / "results" / "_tools.json").unlink(missing_ok=True)
    assert code == 0 and payload["data"]["accuracy_pct"] == 100.0


# ---------------------------------------------------------------- reference values
def test_prd_reference_values_through_the_cli(tmp_path: Path) -> None:
    out = tmp_path
    code, _ = call(
        "stats",
        "sample-size",
        "--design",
        "two-means",
        "--delta",
        "0.5",
        "--sd",
        "1",
        "--power",
        "0.9",
        "--alpha",
        "0.05",
        "--out",
        str(out / "ss.json"),
    )
    assert code == 0
    assert json.loads((out / "ss.json").read_text())["result"]["n_group1"] == 86
    code, _ = call("stats", "hed", "--noael", "rat=50", "--out", str(out / "hed.json"))
    hed = json.loads((out / "hed.json").read_text())
    assert code == 0 and round(hed["hed_mg_per_kg"], 1) == 8.1
    code, _ = call(
        "cmc",
        "impurity-thresholds",
        "--dose-g-per-day",
        "1",
        "--kind",
        "substance",
        "--out",
        str(out / "imp.json"),
    )
    assert json.loads((out / "imp.json").read_text())["reporting"]["percent"] == 0.05
    code, _ = call("cmc", "stability-conditions", "--zone", "IVb", "--out", str(out / "st.json"))
    lt = json.loads((out / "st.json").read_text())["long_term"]
    assert (lt["temperature_c"], lt["rh_percent"]) == (30.0, 75.0)
    code, _ = call("cmc", "solvent-limits", "--solvent", "benzene", "--out", str(out / "sv.json"))
    assert code == 0 and json.loads((out / "sv.json").read_text())["avoid"] is True
    code, _ = call(
        "chem", "profile", "--smiles", "CC(=O)Oc1ccccc1C(=O)O", "--out", str(out / "asp.json")
    )
    mol = json.loads((out / "asp.json").read_text())["molecules"][0]
    assert code == 0 and abs(mol["mw"] - 180.16) < 0.1 and abs(mol["tpsa"] - 63.6) < 0.1


def test_invalid_inputs_exit_2(tmp_path: Path) -> None:
    code, _ = call(
        "stats",
        "sample-size",
        "--design",
        "two-means",
        "--delta",
        "0.5",
        "--sd",
        "1",
        "--power",
        "1.5",
        "--out",
        str(tmp_path / "x.json"),
    )
    assert code == 2
    code, _ = call("chem", "profile", "--smiles", "not-a-smiles", "--out", str(tmp_path / "y.json"))
    assert code == 2
    code, _ = call(
        "cmc", "solvent-limits", "--solvent", "unobtainium", "--out", str(tmp_path / "z")
    )
    assert code == 2


def test_dual_use_screen_refuses_without_descriptors(tmp_path: Path) -> None:
    sulfur_mustard = "ClCCSCCCl"  # canonical agent scaffold, used only as screen input
    res = runner.invoke(
        app,
        [
            "chem",
            "profile",
            "--smiles",
            sulfur_mustard,
            "--out",
            str(tmp_path / "h.json"),
            "--json",
        ],
    )
    assert res.exit_code == 2
    assert "mw" not in res.stdout.lower() and not (tmp_path / "h.json").exists()


# ---------------------------------------------------------------- safety chain
CASE = {
    "case_id": "PSK-CASE-0001",
    "reporter": {"qualification": "physician", "country": "US"},
    "patient": {"age": 54, "age_unit": "year", "sex": "female"},
    "products": [
        {
            "name": "STUDY DRUG X",
            "role": "suspect",
            "dose": "10 mg",
            "route": "oral",
            "start": "2025-02-01",
        }
    ],
    "events": [{"verbatim": "headache", "onset": "2025-02-10", "outcome": "recovered"}],
    "narrative": "Synthetic case: patient reported headache after starting study drug.",
    "dates": {"receipt_date": "2025-03-01"},
}


def test_icsr_chain_valid_case_and_not_valid_case(tmp_path: Path) -> None:
    case = tmp_path / "case.json"
    case.write_text(json.dumps(CASE))
    code, payload = call(
        "safety", "minimum-criteria", str(case), "--out", str(tmp_path / "mc.json")
    )
    assert code == 0
    xml = tmp_path / "icsr.xml"
    code, _ = call(
        "safety", "build-e2b", str(case), "--out", str(xml), "--message-date", "2025-03-02T00:00:00"
    )
    assert code == 0 and xml.is_file()
    code, _ = call("safety", "validate-e2b", str(xml), "--out", str(tmp_path / "v.json"))
    assert code == 0
    again = tmp_path / "icsr2.xml"
    call(
        "safety",
        "build-e2b",
        str(case),
        "--out",
        str(again),
        "--message-date",
        "2025-03-02T00:00:00",
    )
    assert xml.read_bytes() == again.read_bytes()
    assert b"MedDRA" not in xml.read_bytes() or b"nullFlavor" in xml.read_bytes()
    # no reporter: not a valid case
    bad = dict(CASE, reporter={})
    badp = tmp_path / "bad.json"
    badp.write_text(json.dumps(bad))
    code, _ = call("safety", "minimum-criteria", str(badp), "--out", str(tmp_path / "bm.json"))
    assert code == 2
    # death marks the case serious
    dead = dict(CASE, events=[dict(CASE["events"][0], death=True)])  # type: ignore[index]
    deadp = tmp_path / "dead.json"
    deadp.write_text(json.dumps(dead))
    code, _ = call("safety", "seriousness", str(deadp), "--out", str(tmp_path / "sr.json"))
    assert code == 0
    assert "death" in (tmp_path / "sr.json").read_text().lower()
    # corrupted xml fails validation with exit 2
    corrupt = tmp_path / "corrupt.xml"
    corrupt.write_bytes(xml.read_bytes().replace(b"</", b"<", 1))
    assert call("safety", "validate-e2b", str(corrupt), "--out", str(tmp_path / "c.json"))[0] in (
        1,
        2,
    )


# ---------------------------------------------------------------- documents and regulatory
def test_docs_tools_on_synthetic_study_documents(tmp_path: Path) -> None:
    pii_code, _ = call(
        "docs",
        "detect-pii",
        str(ROOT / "synthetic" / "studies" / "PSK-001"),
        "--out",
        str(tmp_path / "pii.json"),
    )
    assert pii_code == 0
    leaky = tmp_path / "leak.txt"
    leaky.write_text("Patient: John Smith, DOB 12/03/1970, SSN 123-45-6789\n")
    assert call("docs", "detect-pii", str(leaky), "--out", str(tmp_path / "pii2.json"))[0] == 2
    assert "John" not in (tmp_path / "pii2.json").read_text()
    code, _ = call(
        "docs",
        "check-structure",
        str(ROOT / "synthetic" / "studies" / "PSK-001" / "protocol.docx"),
        "--standard",
        "ich-m11",
        "--out",
        str(tmp_path / "m11.json"),
    )
    report = json.loads((tmp_path / "m11.json").read_text())
    assert "9" in report["present"] and "1" in report["present"]
    assert code in (0, 2)


def test_trace_numbers_flags_untraceable_numbers(tmp_path: Path) -> None:
    tlf = ROOT / "synthetic" / "studies" / "PSK-001" / "tlf" / "t14_3_1_ae_overview.csv"
    import csv

    with tlf.open() as fh:
        rows = list(csv.reader(fh))
    any_n = rows[1][1]
    doc = tmp_path / "csr.md"
    doc.write_text(f"## 12.2 Adverse events\n\n{any_n} subjects in the placebo group had an AE.\n")
    code, _ = call(
        "docs", "trace-numbers", str(doc), "--tlf", str(tlf), "--out", str(tmp_path / "t.json")
    )
    assert code == 0
    doc.write_text("## 12.2 Adverse events\n\n7777 subjects had an AE.\n")
    code, _ = call(
        "docs", "trace-numbers", str(doc), "--tlf", str(tlf), "--out", str(tmp_path / "t2.json")
    )
    assert code == 2
    assert "7777" in (tmp_path / "t2.json").read_text()


def test_ind_checklist_flags_missing_investigator_brochure(tmp_path: Path) -> None:
    docs = tmp_path / "docs"
    docs.mkdir()
    (docs / "protocol.md").write_text("# Protocol\n")
    (docs / "form-1571.md").write_text("# Form FDA 1571\n")
    code, _ = call(
        "reg",
        "ind-checklist",
        "--docs",
        str(docs),
        "--out",
        str(tmp_path / "i.json"),
        "--gaps",
        str(tmp_path / "g.csv"),
    )
    assert code == 2
    text = (tmp_path / "g.csv").read_text().lower()
    assert "investigator" in text and "brochure" in text


def test_send_validate_native_detects_missing_usubjid_and_rejects_csv(tmp_path: Path) -> None:
    import polars as pl

    clean = tmp_path / "clean"
    clean.mkdir()
    dm = pl.DataFrame(
        {
            "STUDYID": ["S"],
            "DOMAIN": ["DM"],
            "USUBJID": ["S-1"],
            "SUBJID": ["1"],
            "SEX": ["M"],
            "SPECIES": ["RAT"],
        }
    )
    write_xpt(dm, clean / "dm.xpt", "DM", "Demographics", {})
    assert call("send", "validate", str(clean), "--report", str(tmp_path / "c.json"))[0] == 0
    broken = tmp_path / "broken"
    broken.mkdir()
    write_xpt(
        dm.with_columns(pl.lit(None, dtype=pl.Utf8).alias("USUBJID")),
        broken / "dm.xpt",
        "DM",
        "Demographics",
        {},
    )
    assert call("send", "validate", str(broken), "--report", str(tmp_path / "b.json"))[0] == 2
    csvdir = tmp_path / "csvdir"
    csvdir.mkdir()
    (csvdir / "dm.csv").write_text("USUBJID\nS-1\n")
    assert call("send", "validate", str(csvdir), "--report", str(tmp_path / "x.json"))[0] == 2


def test_connectors_work_offline_with_clear_messages(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("PHARMASKILLS_CACHE_DIR", str(tmp_path))
    code, payload = call("connectors", "list")
    assert code == 0 and "connectors" in json.dumps(payload).lower()
    code, _ = call("pubmed", "build-query", "-t", "asthma", "-m", "Asthma")
    assert code == 0
    code, _ = call("connectors", "cdisc-library", "search", "AE")
    assert code in (1, 2)  # no key configured: clear, non-crashing failure


def test_mcp_install_dry_run_and_path_confinement(tmp_path: Path) -> None:
    code, _ = call("mcp", "install", "--client", "claude-code", "--dry-run")
    assert code == 0
    from pharmaskills.mcp_server import ToolRunner, build_tool_specs

    runner_ = ToolRunner(build_tool_specs(), tmp_path, app)
    res = runner_.call(
        "ct_validate_values", {"codelist": "C1", "file": "../../etc/passwd", "column": "x"}
    )
    assert res["ok"] is False and res["exit_code"] == 2


def test_typer_is_importable_for_introspection() -> None:
    assert isinstance(app, typer.Typer)
