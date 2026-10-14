"""Generate the synthetic SEND fixtures (clean, missing_usubjid, csv_input). Run from repo root.

All content is invented: study PSK-SEND-001, 4 rats, no real data.
"""

from __future__ import annotations

from pathlib import Path

import polars as pl

from pharmaskills.sdtm.xpt import write_xpt

OUT = Path("skills/send-checker/evals/fixtures")
STUDY = "PSK-SEND-001"
SUBJECTS = [f"{STUDY}-{i:03d}" for i in (1, 2, 3, 4)]


def frames(break_usubjid: bool) -> dict[str, tuple[pl.DataFrame, str, dict[str, str]]]:
    dm = pl.DataFrame(
        {
            "STUDYID": [STUDY] * 4,
            "DOMAIN": ["DM"] * 4,
            "USUBJID": SUBJECTS,
            "SUBJID": ["001", "002", "003", "004"],
            "SPECIES": ["RAT"] * 4,
            "SEX": ["M", "M", "F", "F"],
            "ARMCD": ["CTRL", "HIGH", "CTRL", "HIGH"],
        }
    )
    ex = pl.DataFrame(
        {
            "STUDYID": [STUDY] * 4,
            "DOMAIN": ["EX"] * 4,
            "USUBJID": SUBJECTS,
            "EXSEQ": [1.0, 1.0, 1.0, 1.0],
            "EXTRT": ["VEHICLE", "TEST ARTICLE", "VEHICLE", "TEST ARTICLE"],
            "EXDOSE": [0.0, 50.0, 0.0, 50.0],
            "EXDOSU": ["mg/kg"] * 4,
            "EXROUTE": ["ORAL GAVAGE"] * 4,
        }
    )
    usub = ["", SUBJECTS[0], "", SUBJECTS[1]] if break_usubjid else SUBJECTS[:4]
    bw = pl.DataFrame(
        {
            "STUDYID": [STUDY] * 4,
            "DOMAIN": ["BW"] * 4,
            "USUBJID": usub,
            "BWSEQ": [1.0, 1.0, 2.0, 2.0] if not break_usubjid else [1.0, 1.0, 2.0, 2.0],
            "BWTESTCD": ["BW"] * 4,
            "BWORRES": ["250.1", "248.7", "251.3", "249.9"],
            "BWSTRESU": ["g"] * 4,
        }
    )
    if not break_usubjid:
        bw = bw.with_columns(pl.Series("BWSEQ", [1.0, 1.0, 1.0, 1.0]))
    ts = pl.DataFrame(
        {
            "STUDYID": [STUDY] * 2,
            "DOMAIN": ["TS"] * 2,
            "TSSEQ": [1.0, 2.0],
            "TSPARMCD": ["SPECIES", "ROUTE"],
            "TSVAL": ["RAT", "ORAL GAVAGE"],
        }
    )
    lab = {c: c for c in ("STUDYID", "DOMAIN", "USUBJID")}
    return {
        "dm": (dm, "Demographics", lab),
        "ex": (ex, "Exposure", lab),
        "bw": (bw, "Body Weight", lab),
        "ts": (ts, "Trial Summary", {"STUDYID": "Study Identifier"}),
    }


def build(folder: Path, break_usubjid: bool) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    for name, (df, label, labels) in frames(break_usubjid).items():
        cols = {c: labels.get(c, c) for c in df.columns}
        write_xpt(df, folder / f"{name}.xpt", name.upper(), label, cols)


if __name__ == "__main__":
    build(OUT / "clean", False)
    build(OUT / "missing_usubjid", True)
    csv_dir = OUT / "csv_input"
    csv_dir.mkdir(parents=True, exist_ok=True)
    frames(False)["dm"][0].write_csv(csv_dir / "dm.csv")
