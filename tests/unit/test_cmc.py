"""E3 CMC: ICH Q3A/Q3B thresholds, Q3C solvents, Q3D elements, Q1A stability."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from pharmaskills.cli import app
from pharmaskills.cmc.elemental import ELEMENTS, ElementalError, elemental_limits
from pharmaskills.cmc.solvents import SolventError, known_solvents, solvent_limit
from pharmaskills.cmc.stability import StabilityError, stability_conditions
from pharmaskills.cmc.thresholds import ThresholdError, impurity_thresholds

runner = CliRunner()


# ---- Q3A(R2) Attachment 1 (drug substance) ----
@pytest.mark.parametrize(
    ("dose", "rep", "ident_pct", "ident_tdi", "qual_pct", "qual_tdi"),
    [
        (0.5, 0.05, 0.10, 1000.0, 0.15, 1000.0),
        (1.0, 0.05, 0.10, 1000.0, 0.15, 1000.0),
        (2.0, 0.05, 0.10, 1000.0, 0.15, 1000.0),  # boundary: <= 2 g/day band
        (2.5, 0.03, 0.05, None, 0.05, None),  # > 2 g/day
    ],
)
def test_q3a_bands(
    dose: float, rep: float, ident_pct: float, ident_tdi: float | None, qual_pct: float,
    qual_tdi: float | None,
) -> None:  # fmt: skip
    r = impurity_thresholds(dose, "substance")
    assert r.reporting.percent == rep
    assert r.identification.percent == ident_pct
    assert r.identification.tdi_ug == ident_tdi
    assert r.qualification.percent == qual_pct
    assert r.qualification.tdi_ug == qual_tdi


def test_q3a_tdi_lower_wins_for_high_dose() -> None:
    # 1.5 g/day: 0.10 % = 1.5 mg > 1.0 mg TDI, so TDI applies = 0.0667 %
    r = impurity_thresholds(1.5, "substance")
    assert r.identification.applies == "tdi"
    assert r.identification.effective_percent == pytest.approx(1.0 / 1500 * 100)
    assert r.identification.effective_tdi_ug == 1000.0
    # 0.5 g/day: 0.10 % = 0.5 mg < 1.0 mg, so percentage applies
    r2 = impurity_thresholds(0.5, "substance")
    assert r2.identification.applies == "percent"
    assert r2.identification.effective_tdi_ug == pytest.approx(500.0)
    assert r2.reporting.applies == "percent_only"


# ---- Q3B(R2) Attachments 1 and 2 (drug product) ----
@pytest.mark.parametrize(
    ("dose_mg", "ident_pct", "ident_tdi", "qual_pct", "qual_tdi"),
    [
        (0.5, 1.0, 5.0, 1.0, 50.0),
        (1.0, 0.5, 20.0, 1.0, 50.0),  # 1 mg belongs to the 1-10 mg band
        (9.9, 0.5, 20.0, 1.0, 50.0),
        (10.0, 0.5, 20.0, 0.5, 200.0),  # 10 mg: ident 1-10 mg band, qual 10-100 mg band
        (10.1, 0.2, 2000.0, 0.5, 200.0),
        (100.0, 0.2, 2000.0, 0.5, 200.0),
        (100.1, 0.2, 2000.0, 0.2, 3000.0),
        (2000.0, 0.2, 2000.0, 0.2, 3000.0),
        (2001.0, 0.10, None, 0.15, None),
    ],
)
def test_q3b_bands(
    dose_mg: float, ident_pct: float, ident_tdi: float | None, qual_pct: float,
    qual_tdi: float | None,
) -> None:  # fmt: skip
    r = impurity_thresholds(dose_mg / 1000.0, "product")
    assert r.identification.percent == ident_pct
    assert r.identification.tdi_ug == ident_tdi
    assert r.qualification.percent == qual_pct
    assert r.qualification.tdi_ug == qual_tdi


def test_q3b_reporting_split_at_1g() -> None:
    assert impurity_thresholds(1.0, "product").reporting.percent == 0.1
    assert impurity_thresholds(1.01, "product").reporting.percent == 0.05


def test_q3b_effective_threshold_choice() -> None:
    # 5 mg/day: 0.5 % = 25 ug > 20 ug TDI, so TDI applies (0.4 %)
    r = impurity_thresholds(0.005, "product")
    assert r.identification.applies == "tdi"
    assert r.identification.effective_percent == pytest.approx(0.4)
    # 50 mg/day qualification: 0.5 % = 250 ug > 200 ug, TDI applies (0.4 %)
    r2 = impurity_thresholds(0.05, "product")
    assert r2.qualification.applies == "tdi"
    assert r2.qualification.effective_percent == pytest.approx(0.4)


@pytest.mark.parametrize("dose", [0.0, -1.0, float("nan")])
def test_threshold_invalid_dose(dose: float) -> None:
    with pytest.raises(ThresholdError):
        impurity_thresholds(dose, "substance")


def test_threshold_invalid_kind() -> None:
    with pytest.raises(ThresholdError):
        impurity_thresholds(1.0, "excipient")


def test_threshold_to_dict() -> None:
    d = impurity_thresholds(1.0, "substance").to_dict()
    assert d["kind"] == "substance"
    assert d["reporting"]["percent"] == 0.05  # type: ignore[index]


# ---- Q3C(R8) ----
@pytest.mark.parametrize(
    ("name", "ppm"),
    [
        ("benzene", 2),
        ("carbon tetrachloride", 4),
        ("1,2-dichloroethane", 5),
        ("1,1-dichloroethene", 8),
        ("1,1,1-trichloroethane", 1500),
    ],
)
def test_class1(name: str, ppm: float) -> None:
    r = solvent_limit(name)
    assert r.solvent_class == 1
    assert r.avoid is True
    assert r.option1_ppm == ppm
    assert r.pde_mg_per_day is None


@pytest.mark.parametrize(
    ("name", "pde", "ppm"),
    [
        ("acetonitrile", 4.1, 410),
        ("dichloromethane", 6.0, 600),
        ("methanol", 30.0, 3000),
        ("toluene", 8.9, 890),
        ("hexane", 2.9, 290),
        ("tetrahydrofuran", 7.2, 720),
        ("chloroform", 0.6, 60),
        ("n,n-dimethylformamide", 8.8, 880),
        ("pyridine", 2.0, 200),
    ],
)
def test_class2(name: str, pde: float, ppm: float) -> None:
    r = solvent_limit(name)
    assert r.solvent_class == 2
    assert r.pde_mg_per_day == pde
    assert r.option1_ppm == pytest.approx(ppm)
    assert r.avoid is False


@pytest.mark.parametrize("name", ["ethanol", "acetone", "ethyl acetate", "2-propanol", "heptane"])
def test_class3(name: str) -> None:
    r = solvent_limit(name)
    assert r.solvent_class == 3
    assert r.pde_mg_per_day == 50.0
    assert r.option1_ppm == 5000.0


def test_class3_individual_pde() -> None:
    r = solvent_limit("cyclopentyl methyl ether")
    assert r.solvent_class == 3
    assert r.option1_ppm == pytest.approx(1500.0)


def test_option2_and_aliases() -> None:
    r = solvent_limit("  DCM ", 2.0)
    assert r.name == "dichloromethane"
    assert r.option2_ppm == pytest.approx(3000.0)  # 6.0 mg * 1000 / 2 g
    assert solvent_limit("DMSO").name == "dimethyl sulfoxide"
    assert solvent_limit("Isopropanol").solvent_class == 3
    assert solvent_limit("benzene", 1.0).option2_ppm is None


def test_solvent_errors() -> None:
    with pytest.raises(SolventError):
        solvent_limit("unobtainium")
    with pytest.raises(SolventError):
        solvent_limit("   ")
    with pytest.raises(SolventError):
        solvent_limit("toluene", 0.0)
    ks = known_solvents()
    assert len(ks[1]) == 5 and "toluene" in ks[2] and "ethanol" in ks[3]


# ---- Q3D(R2) ----
def test_elements_count_and_classes() -> None:
    assert len(ELEMENTS) == 24
    classes = [v[1] for v in ELEMENTS.values()]
    assert (classes.count("1"), classes.count("2A"), classes.count("2B"), classes.count("3")) == (
        4, 3, 10, 7,
    )  # fmt: skip


@pytest.mark.parametrize(
    ("sym", "oral", "parenteral", "inhal"),
    [
        ("Pb", 5, 5, 5),
        ("Cd", 5, 2, 3),
        ("As", 15, 15, 2),
        ("Hg", 30, 3, 1),
        ("Pd", 100, 10, 1),
        ("Ni", 200, 20, 6),
        ("Cr", 11000, 1100, 3),
    ],
)
def test_pde_by_route(sym: str, oral: float, parenteral: float, inhal: float) -> None:
    for route, expected in (("oral", oral), ("parenteral", parenteral), ("inhalation", inhal)):
        (row,) = elemental_limits(route, 1.0, [sym])
        assert row.pde_ug_per_day == expected
        assert row.concentration_ug_per_g == pytest.approx(expected)


def test_concentration_scales_with_dose() -> None:
    (row,) = elemental_limits("oral", 2.5, ["pb"])  # case-insensitive
    assert row.concentration_ug_per_g == pytest.approx(2.0)  # 5 ug / 2.5 g
    assert "all routes" in row.risk_assessment


def test_class3_notes_by_route() -> None:
    (o,) = elemental_limits("oral", 1.0, ["Cu"])
    (p,) = elemental_limits("parenteral", 1.0, ["Cu"])
    assert "intentionally added" in o.risk_assessment
    assert "include in the risk assessment" in p.risk_assessment
    (b,) = elemental_limits("oral", 1.0, ["Pd"])
    assert "intentionally added" in b.risk_assessment


def test_all_elements_sorted_and_dedup() -> None:
    rows = elemental_limits("oral", 1.0)
    assert len(rows) == 24
    assert rows[0].cls == "1"
    assert len(elemental_limits("oral", 1.0, ["Pb", "pb"])) == 1


def test_elemental_errors() -> None:
    with pytest.raises(ElementalError):
        elemental_limits("dermal", 1.0)
    with pytest.raises(ElementalError):
        elemental_limits("oral", 0.0)
    with pytest.raises(ElementalError):
        elemental_limits("oral", 1.0, ["Xx"])


# ---- Q1A(R2) ----
@pytest.mark.parametrize(
    ("zone", "temp", "rh"),
    [("I", 25, 60), ("II", 25, 60), ("III", 30, 65), ("IVa", 30, 65), ("IVb", 30, 75)],
)
def test_long_term_by_zone(zone: str, temp: float, rh: float) -> None:
    p = stability_conditions(zone, "impermeable", "general")
    assert (p.long_term.temperature_c, p.long_term.rh_percent) == (temp, rh)
    assert p.long_term.time_points_months == (0, 3, 6, 9, 12, 18, 24)
    assert p.accelerated is not None
    assert (p.accelerated.temperature_c, p.accelerated.rh_percent) == (40, 75)
    assert p.accelerated.time_points_months == (0, 3, 6)


def test_intermediate_only_for_25c() -> None:
    p = stability_conditions("II")
    assert p.intermediate is not None
    assert (p.intermediate.temperature_c, p.intermediate.rh_percent) == (30, 65)
    assert p.intermediate.time_points_months == (0, 6, 9, 12)
    assert stability_conditions("IVb").intermediate is None


def test_semi_permeable_low_humidity() -> None:
    p = stability_conditions("I", "permeable")
    assert (p.long_term.temperature_c, p.long_term.rh_percent) == (25, 40)
    assert p.accelerated is not None and p.accelerated.rh_text == "not more than 25 % RH"
    assert p.intermediate is not None and p.intermediate.rh_percent == 35
    hot = stability_conditions("IVb", "permeable")
    assert (hot.long_term.temperature_c, hot.long_term.rh_percent) == (30, 35)
    assert hot.intermediate is None


def test_refrigerator_and_freezer() -> None:
    r = stability_conditions("II", "refrigerated")
    assert r.storage == "refrigerator"
    assert (r.long_term.temperature_c, r.long_term.tolerance_c) == (5, 3)
    assert r.accelerated is not None
    assert (r.accelerated.temperature_c, r.accelerated.rh_percent) == (25, 60)
    r2 = stability_conditions("II", "permeable", "refrigerator")
    assert r2.accelerated is not None and r2.accelerated.rh_percent == 40
    f = stability_conditions("I", "frozen")
    assert f.long_term.temperature_c == -20 and f.accelerated is None
    assert f.storage == "freezer"
    assert "Q1B" in f.photostability


def test_stability_errors() -> None:
    for args in (
        ("V",),
        ("I", "bottle"),
        ("I", "impermeable", "cold"),
        ("I", "frozen", "refrigerator"),
    ):
        with pytest.raises(StabilityError):
            stability_conditions(*args)


def test_condition_text() -> None:
    assert stability_conditions("IVb").long_term.text() == "30 C +/- 2 C / 75 % RH +/- 5 % RH"


# ---- CLI ----
def _run(args: list[str], tmp_path: Path) -> tuple[int, str, Path]:
    out = tmp_path / "r.json"
    res = runner.invoke(app, ["cmc", *args, "--out", str(out)])
    return res.exit_code, res.output, out


def test_cli_thresholds(tmp_path: Path) -> None:
    code, text, out = _run(["impurity-thresholds", "--dose-g-per-day", "1", "--kind", "substance"],
                           tmp_path)  # fmt: skip
    assert code == 0 and "0.05" in text
    assert json.loads(out.read_text())["reporting"]["percent"] == 0.05
    code, _, _ = _run(
        ["impurity-thresholds", "--dose-g-per-day", "3", "--kind", "substance"], tmp_path
    )
    assert json.loads(out.read_text())["reporting"]["percent"] == 0.03
    code, text, _ = _run(["impurity-thresholds", "--dose-g-per-day", "-1"], tmp_path)
    assert code == 2


def test_cli_thresholds_json(tmp_path: Path) -> None:
    res = runner.invoke(app, ["cmc", "impurity-thresholds", "--dose-g-per-day", "0.01",
                              "--kind", "product", "--json",
                              "--out", str(tmp_path / "a.json")])  # fmt: skip
    assert res.exit_code == 0
    assert json.loads(res.output)["data"]["kind"] == "product"


def test_cli_solvent(tmp_path: Path) -> None:
    code, text, _ = _run(["solvent-limits", "--solvent", "benzene"], tmp_path)
    assert code == 0 and "AVOID" in text
    code, text, _ = _run(
        ["solvent-limits", "--solvent", "toluene", "--dose-g-per-day", "2"], tmp_path
    )
    assert code == 0 and "option 2" in text and "4450" in text
    code, text, _ = _run(["solvent-limits", "--solvent", "nope"], tmp_path)
    assert code == 2 and "not found" in text


def test_cli_elemental(tmp_path: Path) -> None:
    code, text, out = _run(["elemental", "--route", "oral", "--dose-g-per-day", "2",
                            "--elements", "Pb", "--elements", "Pd"], tmp_path)  # fmt: skip
    assert code == 0 and "Pb" in text
    assert len(json.loads(out.read_text())["elements"]) == 2
    code, _, _ = _run(["elemental", "--route", "dermal", "--dose-g-per-day", "1"], tmp_path)
    assert code == 2


def test_cli_stability(tmp_path: Path) -> None:
    code, text, _ = _run(["stability-conditions", "--zone", "IVb", "--pack", "impermeable",
                          "--storage", "general"], tmp_path)  # fmt: skip
    assert code == 0 and "75 % RH" in text
    code, _, _ = _run(["stability-conditions", "--zone", "VI"], tmp_path)
    assert code == 2


def test_cli_report_unwritable(tmp_path: Path) -> None:
    blocker = tmp_path / "file"
    blocker.write_text("x")
    res = runner.invoke(app, ["cmc", "stability-conditions", "--zone", "I", "--out",
                              str(blocker / "sub" / "r.json")])  # fmt: skip
    assert res.exit_code == 1
