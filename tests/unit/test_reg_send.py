"""E3: IND checklist, CTD mapping and SEND validation."""

from __future__ import annotations

import csv
import json
import stat
import sys
from pathlib import Path

import polars as pl
import pytest
from docx import Document
from typer.testing import CliRunner

from pharmaskills.cli_reg import app as reg_app
from pharmaskills.cli_send import app as send_app
from pharmaskills.config import Settings
from pharmaskills.reg import ctd, ind
from pharmaskills.sdtm.xpt import write_xpt
from pharmaskills.send import validate as sv
from pharmaskills.standards import load_standard

runner = CliRunner()


# ------------------------------------------------------------------ IND
def _docs(tmp_path: Path, names: list[str]) -> Path:
    d = tmp_path / "docs"
    d.mkdir()
    for n in names:
        (d / n).write_text("placeholder\n")
    return d


FULL = [
    "form_fda_1571_cover_sheet.txt",
    "table_of_contents.txt",
    "introductory_statement_general_investigational_plan.txt",
    "investigators_brochure_v1.txt",
    "protocol_PSK-900.txt",
    "cmc_drug_substance_drug_product.txt",
    "pharmacology_toxicology_summary.txt",
    "previous_human_experience.txt",
    "additional_information.txt",
    "relevant_information.txt",
]


def test_ind_all_present(tmp_path: Path) -> None:
    cl = ind.build_checklist(ind.collect_documents(_docs(tmp_path, FULL)), {})
    assert cl["gaps"] == [] and not cl["investigators_brochure_missing"]
    assert len(cl["items"]) == 10
    assert all(i["ectd_placement"] for i in cl["items"])
    assert "Verify" in cl["ectd_caveat"]
    assert not cl["non_us"]


def test_ind_missing_ib_flagged_and_gap_csv(tmp_path: Path) -> None:
    names = [n for n in FULL if "brochure" not in n]
    cl = ind.build_checklist(ind.collect_documents(_docs(tmp_path, names)), {})
    assert cl["investigators_brochure_missing"]
    gap = cl["gaps"][0]
    assert gap["id"] == "investigators_brochure" and gap["severity"] == "critical"
    rows = list(csv.DictReader(ind.gaps_csv(cl).splitlines()))
    assert rows[0]["id"] == "investigators_brochure" and rows[0]["ectd_placement"]


def test_ind_heading_evidence_and_forms_and_non_us(tmp_path: Path) -> None:
    d = tmp_path / "d"
    d.mkdir()
    doc = Document()
    doc.add_heading("Investigator's Brochure", level=1)
    doc.save(str(d / "reference_doc.docx"))
    (d / "notes.md").write_text("# Table of contents\n")
    facts = {
        "program": "eu",
        "regions": ["eu", "us"],
        "form_1571": {"sponsor_name": "Synthetic Pharma", "phase": "1"},
        "form_1572": {"irb": "IRB 1"},
        "ectd_toc_generated": True,
    }
    cl = ind.build_checklist(ind.collect_documents(d), facts)
    byid = {i["id"]: i for i in cl["items"]}
    assert byid["investigators_brochure"]["status"] == "present"
    assert byid["investigators_brochure"]["evidence"][0]["via"].startswith("heading")
    assert byid["table_of_contents"]["status"] == "present"
    f1571 = {f["field"]: f["provided"] for f in cl["forms"]["form_fda_1571"]}
    assert f1571["sponsor_name"] and not f1571["signature"]
    assert {f["field"]: f["provided"] for f in cl["forms"]["form_fda_1572"]}["irb"]
    assert cl["non_us"] and "536/2014" in cl["non_us_note"]


def test_load_facts_variants(tmp_path: Path) -> None:
    assert ind.load_facts(None) == {}
    empty = tmp_path / "e.yaml"
    empty.write_text("")
    assert ind.load_facts(empty) == {}
    lst = tmp_path / "l.yaml"
    lst.write_text("- a\n")
    with pytest.raises(ValueError):
        ind.load_facts(lst)


def test_cli_ind_checklist(tmp_path: Path) -> None:
    docs = _docs(tmp_path, [n for n in FULL if "brochure" not in n])
    out = tmp_path / "out" / "ind.json"
    res = runner.invoke(reg_app, ["ind-checklist", "--docs", str(docs), "--out", str(out)])
    assert res.exit_code == 2
    assert "CRITICAL: investigator's brochure" in res.output
    data = json.loads(out.read_text())
    assert Path(data["gaps_csv"]).is_file()
    facts = tmp_path / "f.yaml"
    facts.write_text("program: eu\n")
    full = tmp_path / "full"
    full.mkdir()
    for n in FULL:
        (full / n).write_text("x")
    res = runner.invoke(
        reg_app,
        ["ind-checklist", "--docs", str(full), "--facts", str(facts), "--out", str(out), "--json"],
    )
    assert res.exit_code == 0
    assert json.loads(res.output)["data"]["non_us"] is True
    res = runner.invoke(reg_app, ["ind-checklist", "--docs", str(tmp_path / "none")])
    assert res.exit_code == 1
    bad = tmp_path / "bad.yaml"
    bad.write_text("a: [unclosed\n")
    res = runner.invoke(reg_app, ["ind-checklist", "--docs", str(docs), "--facts", str(bad)])
    assert res.exit_code == 1
    scalar = tmp_path / "s.yaml"
    scalar.write_text("- x\n")
    res = runner.invoke(reg_app, ["ind-checklist", "--docs", str(docs), "--facts", str(scalar)])
    assert res.exit_code == 1


# ------------------------------------------------------------------ CTD
def test_ctd_table_ids_exist_in_m4_or_have_parent() -> None:
    std = load_standard("ich-m4")
    ids = set(std.by_id())
    seen: set[str] = set()
    for c in ctd.CONTENT_TYPES:
        assert c.key not in seen
        seen.add(c.key)
        if c.section not in ids:
            assert c.title, f"{c.key} needs a title when {c.section} is not in ich-m4.yaml"
            parts = c.section.split(".")
            assert any(".".join(parts[:i]) in ids for i in range(1, len(parts))), c.key


def test_ctd_resolve_and_describe() -> None:
    assert ctd.resolve("CSR")[0].section == "5.3.5"
    assert ctd.resolve("Quality overall summary")[0].section == "2.3"
    d = ctd.describe(ctd.resolve("nonclinical overview")[0])
    assert d["module"] == "Module 2" and d["section"] == "2.4" and d["in_ich_m4_standard"]
    stability = ctd.resolve("stability data")
    assert {s.section for s in stability} == {"3.2.S.7", "3.2.P.8"}
    assert ctd.resolve("") == [] and ctd.resolve("zzzz") == []
    deep = ctd.describe(ctd.resolve("genotoxicity")[0])
    assert deep["section"] == "4.2.3.3" and not deep["in_ich_m4_standard"]
    assert deep["section_title"] == "Genotoxicity"
    assert any(r["section"] == "2.6.6" for r in ctd.list_content_types())


def test_cli_ctd_map(tmp_path: Path) -> None:
    res = runner.invoke(reg_app, ["ctd-map", "--content-type", "csr"])
    assert res.exit_code == 0 and "5.3.5" in res.output and "Module 1" in res.output
    out = tmp_path / "c.json"
    res = runner.invoke(
        reg_app, ["ctd-map", "--content-type", "stability data", "--json", "--out", str(out)]
    )
    assert res.exit_code == 0 and len(json.loads(res.output)["data"]["matches"]) == 2
    assert out.is_file()
    res = runner.invoke(reg_app, ["ctd-map", "--list", "--out", str(out)])
    assert res.exit_code == 0 and "2.7.3" in res.output
    assert runner.invoke(reg_app, ["ctd-map", "--content-type", "zzz"]).exit_code == 2
    assert runner.invoke(reg_app, ["ctd-map"]).exit_code == 1


# ------------------------------------------------------------------ SEND
def _write(folder: Path, name: str, df: pl.DataFrame, labels: dict[str, str] | None = None) -> None:
    write_xpt(df, folder / f"{name.lower()}.xpt", name, f"{name} data", labels or {})


def make_send(folder: Path) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    subj = ["PSK-S-001", "PSK-S-002"]
    _write(
        folder,
        "DM",
        pl.DataFrame(
            {
                "STUDYID": ["PSKS"] * 2,
                "DOMAIN": ["DM"] * 2,
                "USUBJID": subj,
                "SUBJID": ["001", "002"],
                "SEX": ["M", "F"],
            }
        ),
    )
    _write(
        folder,
        "BW",
        pl.DataFrame(
            {
                "STUDYID": ["PSKS"] * 4,
                "DOMAIN": ["BW"] * 4,
                "USUBJID": [subj[0], subj[0], subj[1], subj[1]],
                "BWSEQ": [1, 2, 1, 2],
                "BWTESTCD": ["BW"] * 4,
                "BWSTRESU": ["g"] * 4,
            }
        ),
    )
    _write(
        folder,
        "EX",
        pl.DataFrame(
            {
                "STUDYID": ["PSKS"] * 2,
                "DOMAIN": ["EX"] * 2,
                "USUBJID": subj,
                "EXSEQ": [1, 1],
                "EXROUTE": ["ORAL"] * 2,
            }
        ),
    )
    _write(
        folder,
        "TS",
        pl.DataFrame(
            {
                "STUDYID": ["PSKS"] * 2,
                "DOMAIN": ["TS"] * 2,
                "TSSEQ": [1, 2],
                "TSPARMCD": ["SPECIES", "STSTDTC"],
            }
        ),
    )
    return folder


def rules(report: object) -> set[str]:
    return {i.rule for i in report.issues}  # type: ignore[attr-defined]


def test_clean_send_set_passes_with_core_honesty_note(tmp_path: Path) -> None:
    rep = sv.validate_send_dir(make_send(tmp_path / "s"), Settings())
    assert rep.passed, rep.issues
    assert rep.engine == sv.ENGINE
    assert any("did NOT run" in n for n in rep.notes)


def test_missing_usubjid_detected(tmp_path: Path) -> None:
    folder = make_send(tmp_path / "s")
    _write(
        folder,
        "LB",
        pl.DataFrame(
            {
                "STUDYID": ["PSKS"] * 2,
                "DOMAIN": ["LB"] * 2,
                "USUBJID": ["PSK-S-001", None],
                "LBSEQ": [1, 1],
            }
        ),
    )
    rep = sv.validate_send_dir(folder, Settings())
    assert not rep.passed
    issue = next(i for i in rep.issues if i.rule == "SEND-0005")
    assert issue.domain == "LB" and issue.variable == "USUBJID" and issue.count == 1


def test_usubjid_column_absent_domain_wrong_dup_seq_sex(tmp_path: Path) -> None:
    folder = tmp_path / "s"
    folder.mkdir()
    _write(
        folder,
        "BW",
        pl.DataFrame(
            {
                "STUDYID": ["PSKS", "PSKS"],
                "DOMAIN": ["XX", "BW"],
                "BWSEQ": [1, 1],
                "BWSTRESU": ["lb", "g"],
            }
        ),
    )
    _write(
        folder,
        "DM",
        pl.DataFrame(
            {
                "STUDYID": ["PSKS"],
                "DOMAIN": ["DM"],
                "USUBJID": ["A"],
                "SUBJID": ["1"],
                "SEX": ["X"],
            }
        ),
    )
    _write(
        folder,
        "MI",
        pl.DataFrame(
            {
                "STUDYID": ["PSKS"] * 2,
                "DOMAIN": ["MI"] * 2,
                "USUBJID": ["A", "A"],
                "MISEQ": [1, 1],
            }
        ),
    )
    rep = sv.validate_send_dir(folder, Settings())
    assert {"SEND-0003", "SEND-0004", "SEND-0006", "SEND-0007", "SEND-0008"} <= rules(rep)
    missing = {(i.domain, i.variable) for i in rep.issues if i.rule == "SEND-0004"}
    assert ("BW", "USUBJID") in missing
    dup = [i for i in rep.issues if i.rule == "SEND-0006"]
    assert {i.domain for i in dup} == {"MI"} or "MI" in {i.domain for i in dup}


def test_name_and_label_limits(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    folder = make_send(tmp_path / "s")
    assert sv.validate_send_dir(folder, Settings()).passed
    # write_xpt itself truncates labels, so inject over-long labels at the reader boundary
    monkeypatch.setattr(sv, "_labels", lambda _p: {"STUDYID": "L" * 41})
    rep = sv.validate_send_dir(folder, Settings())
    assert "SEND-0010" in rules(rep) and not rep.passed
    monkeypatch.undo()
    bad = pl.DataFrame(
        {
            "STUDYID": ["P"],
            "DOMAIN": ["DM"],
            "USUBJID": ["A"],
            "SUBJID": ["1"],
            "SEX": ["M"],
            "TOOLONGNAME": ["x"],
        }
    )
    acc: dict[tuple[str, str, str, str], object] = {}
    sv._check_dataset(acc, "DM", bad, folder / "dm.xpt")  # type: ignore[arg-type]
    assert any(k[0] == "SEND-0009" for k in acc)


def test_csv_rejected_with_clear_message(tmp_path: Path) -> None:
    folder = tmp_path / "s"
    folder.mkdir()
    (folder / "dm.csv").write_text("STUDYID,USUBJID\nA,1\n")
    rep = sv.validate_send_dir(folder, Settings())
    assert not rep.passed
    issue = rep.issues[0]
    assert issue.rule == "SEND-0001" and "XPT v5" in issue.message and "dm.csv" in issue.message
    assert any("rejected" in n for n in rep.notes)
    res = runner.invoke(send_app, ["validate", str(folder), "--report", str(tmp_path / "r.json")])
    assert res.exit_code == 2 and "XPT v5" in res.output
    assert not json.loads((tmp_path / "r.json").read_text())["passed"]


def test_empty_folder_and_bad_xpt_and_missing_dir(tmp_path: Path) -> None:
    empty = tmp_path / "e"
    empty.mkdir()
    assert rules(sv.validate_send_dir(empty, Settings())) == {"SEND-0002"}
    folder = tmp_path / "b"
    folder.mkdir()
    (folder / "dm.xpt").write_bytes(b"not an xpt file")
    assert "SEND-0011" in rules(sv.validate_send_dir(folder, Settings()))
    with pytest.raises(FileNotFoundError):
        sv.validate_send_dir(tmp_path / "nope", Settings())
    res = runner.invoke(send_app, ["validate", str(tmp_path / "nope")])
    assert res.exit_code == 1


@pytest.mark.skipif(sys.platform == "win32", reason="fake executable is a POSIX shell script")
def test_core_used_when_configured(tmp_path: Path) -> None:
    folder = make_send(tmp_path / "s")
    exe = tmp_path / "fake_core.sh"
    exe.write_text(
        "#!/bin/sh\n"
        'while [ $# -gt 0 ]; do case "$1" in -o) out="$2";; -s) std="$2";; -v) ver="$2";; esac; '
        "shift; done\n"
        'echo "$std $ver" > "$out.args"\n'
        'echo \'{"Conformance_Details": {"CORE_Engine_Version": "9.9", "Standard": "SENDIG"}, '
        '"Issue_Summary": [], "Rules_Report": []}\' > "$out.json"\n'
    )
    exe.chmod(exe.stat().st_mode | stat.S_IEXEC)
    settings = Settings.model_validate({"core": {"executable": str(exe)}})
    rep = sv.validate_send_dir(folder, settings)
    assert rep.engine == "cdisc-core" and rep.engine_version == "9.9"
    assert any("sendig 3-1" in n for n in rep.notes)


@pytest.mark.skipif(sys.platform == "win32", reason="fake executable is a POSIX shell script")
def test_core_failure_falls_back_with_note(tmp_path: Path) -> None:
    folder = make_send(tmp_path / "s")
    exe = tmp_path / "bad_core.sh"
    exe.write_text("#!/bin/sh\nexit 3\n")
    exe.chmod(exe.stat().st_mode | stat.S_IEXEC)
    settings = Settings.model_validate({"core": {"executable": str(exe)}})
    rep = sv.validate_send_dir(folder, settings)
    assert rep.engine == sv.ENGINE
    assert any("CORE did not run" in n for n in rep.notes)


def test_cli_send_validate_ok(tmp_path: Path) -> None:
    folder = make_send(tmp_path / "s")
    rpt = tmp_path / "rep.json"
    res = runner.invoke(send_app, ["validate", str(folder), "--report", str(rpt), "--json"])
    assert res.exit_code == 0, res.output
    assert json.loads(res.output)["data"]["passed"] is True
    assert rpt.is_file()
