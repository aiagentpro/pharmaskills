"""Write a complete synthetic study folder: raw, dictionaries, protocol, SAP, TLFs, gold, spec."""

from __future__ import annotations

import csv
import shutil
from datetime import date, datetime
from pathlib import Path
from typing import Any

import polars as pl
import yaml
from docx import Document

from pharmaskills.banners import banner_text
from pharmaskills.sdtm.datasetjson import dataset_json, write_dataset_json
from pharmaskills.sdtm.metadata import load_metadata
from pharmaskills.sdtm.spec import save_spec
from pharmaskills.sdtm.xpt import write_xpt
from psk_generator import specs
from psk_generator.core import (
    EPOCHS,
    VISITS,
    Params,
    Study,
    generate_study,
    gold_sdtm,
    render_raw,
)

GOLD_BANNER_DATE = date(2025, 10, 1)
FIXED_TIME = datetime(2025, 10, 1, 0, 0, 0)


def _fix_props(doc: Any) -> None:
    """Fixed document properties so regenerated DOCX files are byte-identical."""
    cp = doc.core_properties
    cp.created = cp.modified = cp.last_printed = FIXED_TIME
    cp.author = cp.last_modified_by = "PharmaSkills synthetic generator"
    cp.revision = 1


def _frame(rows: list[dict[str, Any]], domain: str) -> pl.DataFrame:
    md = load_metadata()
    meta = md.domain("SUPPQUAL" if domain.startswith("SUPP") else domain)
    assert meta is not None
    order = [v for v in meta.names() if any(v in r for r in rows)] if rows else meta.names()
    schema: dict[str, Any] = {}
    for v in order:
        vm = meta.var(v)
        assert vm is not None
        if vm.is_num:
            schema[v] = pl.Int64 if v.endswith(("SEQ", "DY")) or v == "AGE" else pl.Float64
        else:
            schema[v] = pl.Utf8
    data = {v: [r.get(v) for r in rows] for v in order}
    df = pl.DataFrame(data, schema=schema, strict=False)
    sort = [c for c in ("USUBJID", f"{domain}SEQ", "IDVARVAL") if c in df.columns]
    if domain.startswith("SUPP"):
        return df
    return df.sort(sort, nulls_last=True, maintain_order=True) if sort else df


def _write_gold(study: Study, out: Path, gold: dict[str, list[dict[str, Any]]]) -> None:
    md = load_metadata()
    p = study.params
    stamp = "2025-10-01T00:00:00"
    # TS from the same trial summary the study.yaml carries
    ts_rows = []
    for i, t in enumerate(specs.trial_summary(p), start=1):
        ts_rows.append(
            {
                "STUDYID": p.studyid,
                "DOMAIN": "TS",
                "TSSEQ": i,
                "TSPARMCD": t["tsparmcd"],
                "TSPARM": t["tsparm"],
                "TSVAL": t["tsval"],
            }
        )
    gold["TS"] = ts_rows
    folder = out / "gold" / "sdtm"
    folder.mkdir(parents=True, exist_ok=True)
    for name, rows in gold.items():
        df = _frame(rows, name)
        domain = "SUPPQUAL" if name.startswith("SUPP") else name
        meta = md.domain(domain)
        assert meta is not None
        labels = {c: (meta.var(c).label if meta.var(c) else c)[:40] for c in df.columns}  # type: ignore[union-attr]
        label = meta.label if domain == name else f"Supplemental Qualifiers for {name[4:]}"
        write_xpt(df, folder / f"{name.lower()}.xpt", name, label, labels, stamp)
        payload = dataset_json(df, name, label, p.studyid, labels, meta.keys, stamp)
        write_dataset_json(folder / f"{name.lower()}.json", payload)


def _protocol(study: Study, out: Path) -> None:
    p = study.params
    doc = Document()
    doc.add_heading(f"Protocol {p.studyid}: {p.title}", level=0)
    doc.add_paragraph(banner_text("synthetic", GOLD_BANNER_DATE, "PharmaSkills synthetic data"))
    doc.add_heading("1 Protocol summary", level=1)
    doc.add_paragraph(
        "This is a synthetic protocol used only to test PharmaSkills. It describes an invented "
        "double-blind, placebo-controlled trial of Study Drug X. No real patients are involved."
    )
    doc.add_heading("1.1 Protocol synopsis", level=2)
    doc.add_paragraph("Primary objective: assess the effect of Study Drug X 10 mg versus placebo.")
    doc.add_heading("1.2 Trial schema", level=2)
    doc.add_paragraph("Screening, 12 weeks of treatment, visits at weeks 2, 4, 8 and 12.")
    doc.add_heading("1.3 Schedule of activities", level=2)
    sched = doc.add_table(rows=1, cols=4)
    for i, h in enumerate(["Visit", "Visit number", "Day", "Window"]):
        sched.rows[0].cells[i].text = h
    for name, num, day, _a, _b in VISITS:
        r = sched.add_row().cells
        r[0].text, r[1].text, r[2].text, r[3].text = name, str(num), str(day), "+/- 3 days"
    for sec, title in [
        ("2", "Introduction"),
        ("3", "Trial objectives, endpoints and estimands"),
        ("4", "Trial design"),
        ("5", "Trial population"),
        ("6", "Trial intervention and concomitant therapy"),
        ("7", "Participant discontinuation of trial intervention and withdrawal from the trial"),
        ("8", "Trial assessments and procedures"),
        ("9", "Statistical considerations"),
        ("10", "Trial oversight and other general considerations"),
    ]:
        doc.add_heading(f"{sec} {title}", level=1)
        doc.add_paragraph("Synthetic placeholder content for testing.")
    doc.add_heading("Arms", level=1)
    arms = doc.add_table(rows=1, cols=2)
    arms.rows[0].cells[0].text, arms.rows[0].cells[1].text = "Arm code", "Arm name"
    for code, name in (("PBO", "Placebo"), ("ACT", "Active 10 mg")):
        r = arms.add_row().cells
        r[0].text, r[1].text = code, name
    doc.add_heading("Epochs", level=1)
    ep = doc.add_table(rows=1, cols=3)
    for i, h in enumerate(["Epoch", "Start day", "End day"]):
        ep.rows[0].cells[i].text = h
    for name, lo, hi in EPOCHS:
        r = ep.add_row().cells
        r[0].text, r[1].text, r[2].text = (
            name,
            "" if lo is None else str(lo),
            "" if hi is None else str(hi),
        )
    doc.add_heading("Trial summary parameters", level=1)
    ts = doc.add_table(rows=1, cols=3)
    for i, h in enumerate(["Parameter code", "Parameter", "Value"]):
        ts.rows[0].cells[i].text = h
    for t in specs.trial_summary(p):
        r = ts.add_row().cells
        r[0].text, r[1].text, r[2].text = t["tsparmcd"], t["tsparm"], t["tsval"]
    _fix_props(doc)
    doc.save(str(out / "protocol.docx"))


def _sap(study: Study, out: Path) -> None:
    p = study.params
    doc = Document()
    doc.add_heading(f"Statistical Analysis Plan {p.studyid} (synthetic)", level=0)
    doc.add_paragraph(banner_text("synthetic", GOLD_BANNER_DATE, "PharmaSkills synthetic data"))
    for h, body in [
        (
            "1 Study objectives",
            "Compare Study Drug X 10 mg with placebo on safety and tolerability.",
        ),
        ("2 Analysis sets", "Safety set: all randomised subjects who received at least one dose."),
        ("3 Estimands", "Treatment policy estimand for the primary safety summary."),
        (
            "4 Planned tables",
            "Table 14.1.1 Demographics; Table 14.1.2 Disposition; "
            "Table 14.3.1 Adverse event overview; Table 14.3.2 Adverse events by SOC and PT.",
        ),
        ("5 Missing data", "No imputation is performed for adverse event summaries."),
    ]:
        doc.add_heading(h, level=1)
        doc.add_paragraph(body)
    _fix_props(doc)
    doc.save(str(out / "sap.docx"))


def _tlfs(study: Study, gold: dict[str, list[dict[str, Any]]], out: Path) -> None:
    folder = out / "tlf"
    folder.mkdir(parents=True, exist_ok=True)
    arm_of = {r["USUBJID"]: r["ARMCD"] for r in gold["DM"]}
    treated = {u for u, a in arm_of.items() if a in ("PBO", "ACT")}
    n = {a: sum(1 for u in treated if arm_of[u] == a) for a in ("PBO", "ACT")}

    def write(name: str, header: list[str], rows: list[list[Any]]) -> None:
        with (folder / name).open("w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh, lineterminator="\n")
            w.writerow(header)
            w.writerows(rows)

    dm = {r["USUBJID"]: r for r in gold["DM"]}
    rows: list[list[Any]] = [["Subjects (N)", n["PBO"], n["ACT"]]]
    for arm_label, key in (("Mean age (years)", "mean"),):
        vals = {a: [dm[u]["AGE"] for u in treated if arm_of[u] == a] for a in ("PBO", "ACT")}
        rows.append(
            [
                arm_label,
                f"{sum(vals['PBO']) / len(vals['PBO']):.1f}",
                f"{sum(vals['ACT']) / len(vals['ACT']):.1f}",
            ]
        )
    for sx in ("M", "F"):
        rows.append(
            [f"Sex {sx} (n)"]
            + [
                sum(1 for u in treated if arm_of[u] == a and dm[u]["SEX"] == sx)
                for a in ("PBO", "ACT")
            ]
        )
    write("t14_1_1_demographics.csv", ["Characteristic", "Placebo", "Active 10 mg"], rows)

    total = len(gold["DM"])
    completed = {r["USUBJID"] for r in gold["VS"] if r["VISITNUM"] == 6.0}
    rows = [
        ["Screened", total, ""],
        ["Screen failures", total - len(treated), ""],
        ["Randomised and treated", len(treated), ""],
        [
            "Completed week 12",
            sum(1 for u in treated if arm_of[u] == "PBO" and u in completed),
            sum(1 for u in treated if arm_of[u] == "ACT" and u in completed),
        ],
    ]
    write("t14_1_2_disposition.csv", ["Category", "Placebo", "Active 10 mg"], rows)

    aes = gold["AE"]

    def subj(pred: Any, arm: str) -> int:
        return len({r["USUBJID"] for r in aes if pred(r) and arm_of[r["USUBJID"]] == arm})

    overview = [
        ("Any adverse event", lambda r: True),
        ("Any serious adverse event", lambda r: r["AESER"] == "Y"),
        ("Any severe adverse event", lambda r: r["AESEV"] == "SEVERE"),
        ("Any related adverse event", lambda r: r["AEREL"] != "NOT RELATED"),
    ]
    write(
        "t14_3_1_ae_overview.csv",
        ["Category", "Placebo n", "Active 10 mg n"],
        [[label, subj(f, "PBO"), subj(f, "ACT")] for label, f in overview],
    )
    pairs = sorted({(r["AEBODSYS"] or "UNCODED", r["AEDECOD"] or "UNCODED") for r in aes})
    rows = []
    for soc, pt in pairs:
        pred = lambda r, s=soc, t=pt: (
            (r["AEBODSYS"] or "UNCODED") == s and (r["AEDECOD"] or "UNCODED") == t
        )  # noqa: E731
        rows.append([soc, pt, subj(pred, "PBO"), subj(pred, "ACT")])
    write("t14_3_2_ae_by_soc_pt.csv", ["SOC", "PT", "Placebo n", "Active 10 mg n"], rows)
    write(
        "tlf_index.csv",
        ["table_id", "title", "file", "population"],
        [
            ["14.1.1", "Demographic characteristics", "t14_1_1_demographics.csv", "Safety"],
            ["14.1.2", "Subject disposition", "t14_1_2_disposition.csv", "All screened"],
            ["14.3.1", "Overview of adverse events", "t14_3_1_ae_overview.csv", "Safety"],
            ["14.3.2", "Adverse events by SOC and PT", "t14_3_2_ae_by_soc_pt.csv", "Safety"],
        ],
    )


def build_study_folder(params: Params, out: Path) -> Study:
    """Generate everything for one study into ``out`` (replacing it)."""
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    study = generate_study(params)
    render_raw(study, out)
    gold = gold_sdtm(study, out)
    _write_gold(study, out, gold)
    (out / "study.yaml").write_text(
        yaml.safe_dump(specs.study_yaml(params), sort_keys=False, width=100)
    )
    (out / "gold").mkdir(exist_ok=True)
    save_spec(specs.gold_spec(params), out / "gold" / "spec.yaml")
    _protocol(study, out)
    _sap(study, out)
    _tlfs(study, gold, out)
    return study


def default_params(name: str) -> Params:
    if name == "PSK-001":
        return Params(studyid="PSK-001", seed=20261014, layout="A")
    if name == "PSK-002":
        return Params(
            studyid="PSK-002",
            seed=20270101,
            layout="B",
            n_randomised=96,
            n_screen_fail=12,
            title="A second synthetic placebo-controlled study with different form layouts",
            start=date(2025, 3, 3),
        )
    raise ValueError(f"unknown study {name}")


def main(argv: list[str] | None = None) -> None:
    import argparse

    ap = argparse.ArgumentParser(description="Generate synthetic PharmaSkills studies")
    ap.add_argument("--out", default="synthetic/studies")
    ap.add_argument("studies", nargs="*", default=["PSK-001", "PSK-002"])
    ns = ap.parse_args(argv)
    for name in ns.studies:
        build_study_folder(default_params(name), Path(ns.out) / name)
        print(f"generated {name} in {Path(ns.out) / name}")


if __name__ == "__main__":
    main()
