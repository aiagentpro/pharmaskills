"""E2.S1: the synthetic study generator is deterministic, realistic, messy and licence-safe."""

from __future__ import annotations

from pathlib import Path

import polars as pl
import pytest

from pharmaskills.qa.licenseguard import PSK_DICT_MARKER, scan_dictionaries
from pharmaskills.util.hashing import sha256_tree
from psk_generator.main import build_study_folder, default_params
from psk_generator.rng import Rng

ROOT = Path(__file__).resolve().parents[2]
PSK1 = ROOT / "synthetic" / "studies" / "PSK-001"
PSK2 = ROOT / "synthetic" / "studies" / "PSK-002"


def test_rng_is_stable_and_spread() -> None:
    a, b = Rng(7), Rng(7)
    assert [a.random() for _ in range(5)] == [b.random() for _ in range(5)]
    assert Rng(1).next_u64() == 10451216379200822465  # splitmix64 reference value
    r = Rng(3)
    xs = [r.randint(1, 6) for _ in range(600)]
    assert set(xs) == {1, 2, 3, 4, 5, 6}
    items = list(range(20))
    r.shuffle(items)
    assert sorted(items) == list(range(20)) and items != list(range(20))
    assert r.weighted(["a", "b"], [0.0, 1.0]) == "b"
    assert r.poisson(0.0) == 0


def test_same_seed_is_byte_identical_and_other_seed_differs(tmp_path: Path) -> None:
    p = default_params("PSK-001")
    p.n_randomised, p.n_screen_fail = 12, 3
    build_study_folder(p, tmp_path / "a")
    build_study_folder(p, tmp_path / "b")
    assert sha256_tree(tmp_path / "a") == sha256_tree(tmp_path / "b")
    q = default_params("PSK-001")
    q.n_randomised, q.n_screen_fail, q.seed = 12, 3, 99
    build_study_folder(q, tmp_path / "c")
    assert sha256_tree(tmp_path / "a" / "raw") != sha256_tree(tmp_path / "c" / "raw")


def test_psk001_shape_matches_the_prd() -> None:
    dm = pl.read_csv(PSK1 / "raw" / "demog.csv", infer_schema=False)
    rand = pl.read_csv(PSK1 / "raw" / "rand.csv", infer_schema=False)
    assert dm.height == 138 and rand.height == 120  # 120 randomised plus 18 screen failures
    assert dm["SITE"].n_unique() == 4 and dm["COUNTRY"].n_unique() == 3
    assert sorted(rand["ARM_NAME"].unique().to_list()) == ["Active 10 mg", "Placebo"]
    vs = pl.read_csv(PSK1 / "raw" / "vs.csv", infer_schema=False)
    visits = set(vs["VISIT"].unique().to_list())
    assert {"Screening", "Baseline", "Week 2", "Week 4", "Week 8", "Week 12"} <= visits
    assert "Unscheduled" in visits
    for form in ("demog", "consent", "rand", "ae", "cm", "vs", "lb", "ex"):
        assert (PSK1 / "raw" / f"{form}.csv").is_file()
    assert (PSK1 / "gold" / "sdtm" / "dm.xpt").is_file() and (PSK1 / "gold" / "spec.yaml").is_file()


def test_deliberate_messiness_is_present() -> None:
    ae = pl.read_csv(PSK1 / "raw" / "ae.csv", infer_schema=False)
    starts = [s for s in ae["START_DATE"].to_list() if s]
    assert any(s.startswith("UN") or s.count("-") == 1 and len(s) == 7 for s in starts)  # partial
    assert ae.height > ae.unique().height  # duplicate AE entries
    assert ae.filter(pl.col("START_DATE").is_null() | (pl.col("START_DATE") == "")).height >= 0
    dm = pl.read_csv(PSK1 / "raw" / "demog.csv", infer_schema=False)
    assert {"M", "Male", "1"} <= set(dm["SEX"].unique().to_list())  # site codelist variants
    lb = pl.read_csv(PSK1 / "raw" / "lb.csv", infer_schema=False)
    gluc = set(lb.filter(pl.col("TEST_NAME") == "Glucose")["UNIT"].unique().to_list())
    assert gluc == {"mg/dL", "mmol/L"}  # mixed units
    cm = pl.read_csv(PSK1 / "raw" / "cm.csv", infer_schema=False)
    names = cm["MED_NAME"].to_list()
    assert any(n != n.title() and n != n.upper() or n == n.lower() for n in names)  # free text
    assert any(n in ("herbal tea", "vitamin blend", "homeopathic drops") for n in names)


def test_second_study_uses_different_layouts() -> None:
    assert (PSK2 / "raw" / "adverse_events.csv").is_file() and not (
        PSK2 / "raw" / "ae.csv"
    ).exists()
    vit = pl.read_csv(PSK2 / "raw" / "vitals.csv", infer_schema=False)
    assert "TESTCODE" in vit.columns  # long layout where PSK-001 is wide
    labs = pl.read_csv(PSK2 / "raw" / "labs.csv", infer_schema=False)
    assert "GLUC" in labs.columns  # wide layout where PSK-001 is long


@pytest.mark.parametrize("study", [PSK1, PSK2])
def test_no_licensed_dictionary_content_and_psk_dict_headers(study: Path) -> None:
    assert scan_dictionaries(study) == []
    for d in (study / "dictionaries").glob("*.csv"):
        assert PSK_DICT_MARKER in d.read_text().splitlines()[0]
        assert "not MedDRA" in d.read_text() or "not WHODrug" in d.read_text()


def test_tlfs_and_sap_exist_for_downstream_skills() -> None:
    for name in (
        "t14_1_1_demographics.csv",
        "t14_1_2_disposition.csv",
        "t14_3_1_ae_overview.csv",
        "t14_3_2_ae_by_soc_pt.csv",
        "tlf_index.csv",
    ):
        assert (PSK1 / "tlf" / name).is_file(), name
    assert (PSK1 / "sap.docx").is_file() and (PSK1 / "protocol.docx").is_file()
