"""E5 stats calculators: every calculator is checked against an independent reference."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from scipy.stats import nct, norm, t
from typer.testing import CliRunner

from pharmaskills import stats
from pharmaskills.cli_stats import app
from pharmaskills.stats import accuracy, disproportionality, hed, heor, nca, samplesize, shelflife
from pharmaskills.stats.samplesize import StatsInputError

runner = CliRunner()

# Theoph subject 1 (R datasets::Theoph): dose 4.02 mg/kg x 79.6 kg = 320 mg oral theophylline.
THEO_T = [0.0, 0.25, 0.57, 1.12, 2.02, 3.82, 5.10, 7.03, 9.05, 12.12, 24.37]
THEO_C = [0.74, 2.84, 6.57, 10.50, 9.66, 8.58, 8.36, 7.47, 6.89, 5.94, 3.28]
THEO_DOSE = 4.02 * 79.6


def _theoph_profile() -> nca.SubjectProfile:
    obs = [nca.Observation(a, b) for a, b in zip(THEO_T, THEO_C, strict=True)]
    return nca.SubjectProfile("1", THEO_DOSE, "oral", obs)


def _write_csv(path: Path, header: str, rows: list[str]) -> Path:
    path.write_text(header + "\n" + "\n".join(rows) + "\n")
    return path


# ---------------------------------------------------------------- sample size


def test_two_means_reference_86_per_arm() -> None:
    res = samplesize.two_means(delta=0.5, sd=1.0, power=0.9, alpha=0.05)
    assert res.n1 == 86 and res.n2 == 86 and res.n_total == 172

    # independent check with scipy: power(85) < 0.9 <= power(86), noncentral t
    def pw(n: int) -> float:
        df = 2 * n - 2
        ncp = 0.5 / math.sqrt(2.0 / n)
        tc = t.ppf(0.975, df)
        return float(1 - nct.cdf(tc, df, ncp) + nct.cdf(-tc, df, ncp))

    assert pw(85) < 0.9 <= pw(86)
    assert res.achieved_power is not None and res.achieved_power >= 0.9
    # hand normal approximation: 2 * (1.959964 + 1.281552)^2 / 0.25 = 84.06 per arm, t adds ~2
    n_norm = 2 * (norm.ppf(0.975) + norm.ppf(0.9)) ** 2 / 0.25
    assert abs(n_norm - 84.06) < 0.01 and res.n1 > n_norm


def test_two_means_one_sided_allocation_and_dropout() -> None:
    one = samplesize.two_means(0.5, 1.0, 0.9, 0.05, sides=1)
    # R power.t.test(delta=.5, sd=1, power=.9, sig.level=.05, alternative="one.sided") n = 69.2
    assert one.n1 == 70
    two = samplesize.two_means(0.5, 1.0, 0.9, 0.05, sides=2)
    assert one.n1 < two.n1
    k2 = samplesize.two_means(0.5, 1.0, 0.9, 0.05, ratio=2.0)
    assert k2.n2 == 2 * k2.n1 and k2.n_total > two.n_total
    dr = samplesize.two_means(0.5, 1.0, 0.9, 0.05, dropout=0.15)
    assert dr.n1_enrolled == math.ceil(86 / 0.85) == 102
    assert dr.n_total_enrolled == 204 and any("Dropout" in a for a in dr.assumptions)
    assert samplesize.inflate_for_dropout(100, 0.2) == 125


def test_two_proportions_hand_calculation() -> None:
    res = samplesize.two_proportions(0.5, 0.3, power=0.8, alpha=0.05)
    za, zb = 1.959964, 0.841621
    pbar = 0.4
    num = (za * math.sqrt(2 * pbar * (1 - pbar)) + zb * math.sqrt(0.25 + 0.21)) ** 2
    assert res.n1 == math.ceil(num / 0.04)
    assert 92 < num / 0.04 < 94
    unequal = samplesize.two_proportions(0.5, 0.3, 0.8, 0.05, ratio=2.0)
    assert unequal.n2 == 2 * unequal.n1


def test_logrank_schoenfeld_events_and_total() -> None:
    res = samplesize.logrank(0.7, power=0.8, alpha=0.05)
    d = 4 * (1.959964 + 0.841621) ** 2 / math.log(0.7) ** 2
    assert res.events == math.ceil(d) == 247
    tot = samplesize.logrank(0.7, 0.8, 0.05, event_prob=0.6)
    assert tot.n_total == 412 and tot.n1 == 206
    uneven = samplesize.logrank(0.7, 0.8, 0.05, ratio=2.0)
    assert uneven.events == math.ceil((1.959964 + 0.841621) ** 2 * 9 / (2 * math.log(0.7) ** 2))


def test_noninferiority_and_equivalence_formulas() -> None:
    ni = samplesize.noninf_means(margin=0.5, sd=1.0, delta=0.0, power=0.8, alpha=0.025)
    assert ni.n1 == math.ceil((1.959964 + 0.841621) ** 2 * 2 / 0.25) == 63
    eq = samplesize.equiv_means(margin=0.5, sd=1.0, delta=0.0, power=0.8, alpha=0.05)
    assert eq.n1 == math.ceil((1.644854 + 1.281552) ** 2 * 2 / 0.25) == 69
    nip = samplesize.noninf_proportions(0.8, 0.8, margin=0.1, power=0.8, alpha=0.025)
    assert nip.n1 == math.ceil(7.84896 * 0.32 / 0.01) == 252
    eqp = samplesize.equiv_proportions(0.8, 0.8, margin=0.1, power=0.8, alpha=0.05)
    assert eqp.n1 == math.ceil((1.644854 + 1.281552) ** 2 * 0.32 / 0.01)


@pytest.mark.parametrize(
    "call",
    [
        lambda: samplesize.two_means(0.5, 1.0, power=1.0),
        lambda: samplesize.two_means(0.5, 1.0, power=0.0),
        lambda: samplesize.two_means(0.5, 1.0, alpha=1.5),
        lambda: samplesize.two_means(0.0, 1.0),
        lambda: samplesize.two_means(0.5, -1.0),
        lambda: samplesize.two_means(0.5, 1.0, dropout=1.0),
        lambda: samplesize.two_means(0.5, 1.0, sides=3),
        lambda: samplesize.two_means(0.5, 1.0, ratio=0.0),
        lambda: samplesize.two_proportions(0.4, 0.4),
        lambda: samplesize.two_proportions(1.2, 0.4),
        lambda: samplesize.logrank(1.0),
        lambda: samplesize.logrank(-0.5),
        lambda: samplesize.logrank(0.7, event_prob=1.5),
        lambda: samplesize.noninf_means(0.5, 1.0, delta=-0.6),
        lambda: samplesize.equiv_means(0.5, 1.0, delta=0.5),
        lambda: samplesize.noninf_proportions(0.5, 0.8, 0.1),
        lambda: samplesize.equiv_proportions(0.5, 0.8, 0.1),
        lambda: samplesize.compute("nope"),
        lambda: samplesize.compute("two-means", delta=0.5),
    ],
)
def test_sample_size_invalid_inputs(call: Any) -> None:
    with pytest.raises(StatsInputError):
        call()


def test_sensitivity_table_shape_and_monotonic() -> None:
    params = {"delta": 0.5, "sd": 1.0, "alpha": 0.05, "sides": 2, "ratio": 1.0, "dropout": 0.0}
    rows = samplesize.sensitivity_table("two-means", params)
    assert len(rows) == 20
    base = next(r for r in rows if r["effect_scale"] == 1.0 and r["power"] == 0.9)
    assert base["n_group1"] == 86
    big = next(r for r in rows if r["effect_scale"] == 1.2 and r["power"] == 0.9)
    assert big["n_group1"] < 86
    for design, p in {
        "two-proportions": {"p1": 0.5, "p2": 0.3},
        "logrank": {"hazard_ratio": 0.7},
        "noninf-means": {"margin": 0.5, "sd": 1.0},
        "equiv-means": {"margin": 0.5, "sd": 1.0},
    }.items():
        assert samplesize.sensitivity_table(design, p, (1.0,), (0.8,))[0]["n_total"] >= 0


def test_sensitivity_records_infeasible_cells() -> None:
    p = {"p1": 0.5, "p2": 0.3}
    rows = samplesize.sensitivity_table("two-proportions", p, (0.0,), (0.8,))
    assert "error" in rows[0]


# ----------------------------------------------------------------------- NCA


def test_theoph_subject1_against_independent_reference() -> None:
    res = nca.nca_subject(_theoph_profile())
    # independent trapezoid, written out: linear up, log down
    auc = 0.0
    for i in range(1, len(THEO_T)):
        dt = THEO_T[i] - THEO_T[i - 1]
        c1, c2 = THEO_C[i - 1], THEO_C[i]
        if c2 < c1:
            auc += (c1 - c2) * dt / (math.log(c1) - math.log(c2))
        else:
            auc += 0.5 * (c1 + c2) * dt
    assert res["auclast"] == pytest.approx(auc, rel=1e-6)
    # independent regression on the last three points (adj R2 ~ 1 for this profile)
    slope = np.polyfit(THEO_T[-3:], np.log(THEO_C[-3:]), 1)[0]
    lam = -float(slope)
    assert res["lambda_z"] == pytest.approx(lam, rel=1e-6)
    assert res["lambda_z_times"] == THEO_T[-3:]
    assert res["lambda_z_r2_adj"] > 0.999
    aucinf = auc + 3.28 / lam
    assert res["aucinf"] == pytest.approx(aucinf, rel=1e-6)
    assert res["cmax"] == 10.5 and res["tmax"] == 1.12 and res["tlast"] == 24.37
    assert res["t_half"] == pytest.approx(math.log(2) / lam, rel=1e-6)
    # published-style values for Theoph subject 1: AUC0-24 ~ 147.2, t1/2 ~ 14.3 h (within 1%)
    assert res["auclast"] == pytest.approx(147.2, rel=0.01)
    assert res["t_half"] == pytest.approx(14.3, rel=0.01)
    assert res["cl"] == pytest.approx(THEO_DOSE / aucinf, rel=1e-6)
    assert res["vz"] == pytest.approx(THEO_DOSE / (lam * aucinf), rel=1e-6)
    assert res["cl_label"] == "CL/F" and res["vz_label"] == "Vz/F"
    # AUC extrapolated = (aucinf - auclast) / aucinf is about 31 percent: must be flagged
    assert res["auc_extrap_pct"] == pytest.approx(100 * 3.28 / lam / aucinf, rel=1e-6)
    assert any("20 percent" in f for f in res["flags"])


def test_monoexponential_iv_is_exact() -> None:
    times = [0.0, 1.0, 2.0, 4.0, 8.0, 12.0, 24.0]
    obs = [nca.Observation(x, 100.0 * math.exp(-0.1 * x)) for x in times]
    res = nca.nca_subject(nca.SubjectProfile("A", 100.0, "IV".lower(), obs))
    assert res["aucinf"] == pytest.approx(1000.0, rel=1e-9)
    assert res["lambda_z"] == pytest.approx(0.1, rel=1e-9)
    assert res["cl"] == pytest.approx(0.1, rel=1e-9) and res["vz"] == pytest.approx(1.0)
    assert res["cl_label"] == "CL" and res["vz_label"] == "Vz"
    assert res["t_half"] == pytest.approx(math.log(2) / 0.1)


def test_auc_log_down_vs_linear_formula() -> None:
    assert nca.auc_linear_up_log_down([0, 1], [10, 5]) == pytest.approx(5 / math.log(2))
    assert nca.auc_linear_up_log_down([0, 1], [5, 10]) == pytest.approx(7.5)
    assert nca.auc_linear_up_log_down([0, 2], [4, 0]) == pytest.approx(4.0)
    with pytest.raises(StatsInputError):
        nca.auc_linear_up_log_down([0, 1], [1.0])


def test_lambda_z_not_estimable_with_too_few_points() -> None:
    obs = [nca.Observation(x, c) for x, c in [(0, 0), (1, 10), (2, 6), (4, 3)]]
    res = nca.nca_subject(nca.SubjectProfile("S", 10.0, "iv", obs))
    assert res["lambda_z"] is None and res["aucinf"] is None and res["cl"] is None
    assert any("not estimable" in f for f in res["flags"])
    assert res["auclast"] is not None
    assert nca.estimate_lambda_z([0.0, 1.0], [5.0, 3.0]) is None
    assert nca.estimate_lambda_z([], []) is None
    # rising terminal concentrations give no negative slope
    assert nca.estimate_lambda_z([0, 1, 2, 3, 4], [1, 5, 2, 3, 4]) is None


def test_lambda_z_prefers_best_adjusted_r2() -> None:
    # early points curved; last four log-linear, and the 3-point tail ties within 1e-4 so the
    # larger set is preferred
    ts = [0.0, 1.0, 2.0, 3.0, 4.0, 5.0, 6.0]
    cs = [0.0, 50.0, 20.0, 16.0, 8.0, 4.0, 2.0]
    lz = nca.estimate_lambda_z(ts, cs)
    assert lz is not None
    assert lz["n_points"] == 4 and lz["times"] == [3.0, 4.0, 5.0, 6.0]
    assert lz["lambda_z"] == pytest.approx(math.log(2))
    assert lz["r2_adj"] == pytest.approx(1.0)


def test_blq_rules() -> None:
    obs = [
        nca.Observation(0.0, None, True),
        nca.Observation(1.0, 5.0),
        nca.Observation(2.0, 10.0),
        nca.Observation(4.0, 6.0),
        nca.Observation(8.0, 3.0),
        nca.Observation(12.0, None, True),
    ]
    t_d, c_d, notes = nca.apply_blq_rule(obs, "default", None)
    assert t_d == [0.0, 1.0, 2.0, 4.0, 8.0] and c_d[0] == 0.0
    assert any("dropped" in n for n in notes) and any("zero" in n for n in notes)
    t_z, c_z, _ = nca.apply_blq_rule(obs, "zero", None)
    assert t_z[-1] == 12.0 and c_z[-1] == 0.0
    t_x, _, _ = nca.apply_blq_rule(obs, "drop", None)
    assert t_x == [1.0, 2.0, 4.0, 8.0]
    _, c_h, _ = nca.apply_blq_rule(obs, "half-lloq", 0.2)
    assert c_h[0] == 0.1 and c_h[-1] == 0.1
    with pytest.raises(StatsInputError):
        nca.apply_blq_rule(obs, "half-lloq", None)
    with pytest.raises(StatsInputError):
        nca.apply_blq_rule(obs, "bogus", None)
    # all BLQ: parameters not estimable, no invented values
    allq = [nca.Observation(0.0, None, True), nca.Observation(1.0, None, True)]
    res = nca.nca_subject(nca.SubjectProfile("Q", 1.0, "iv", allq))
    assert res["cmax"] is None and res["auclast"] is None
    assert any("no quantifiable" in f for f in res["flags"])


def test_oral_without_time_zero_assumes_zero_and_flags() -> None:
    obs = [nca.Observation(x, c) for x, c in [(1, 10), (2, 8), (4, 4), (8, 1)]]
    res = nca.nca_subject(nca.SubjectProfile("Z", 100.0, "oral", obs))
    assert any("time 0" in f for f in res["flags"])
    assert res["auclast"] == pytest.approx(
        5.0 + (10 - 8) / math.log(10 / 8) + (8 - 4) * 2 / math.log(2) + (4 - 1) * 4 / math.log(4)
    )


def test_summary_statistics_hand_computed() -> None:
    def prof(name: str, c0: float) -> nca.SubjectProfile:
        ts = [0.0, 1.0, 2.0, 4.0, 8.0]
        return nca.SubjectProfile(
            name, 100.0, "iv", [nca.Observation(x, c0 * math.exp(-0.1 * x)) for x in ts]
        )

    rep = nca.run_nca([prof("a", 10.0), prof("b", 40.0)])
    cm = rep["summary"]["cmax"]
    assert cm["n"] == 2 and cm["mean"] == 25.0 and cm["median"] == 25.0
    assert cm["sd"] == pytest.approx(math.sqrt(450.0))  # sample SD of (10, 40)
    assert cm["geo_mean"] == pytest.approx(20.0)
    var_ln = (math.log(40.0) - math.log(10.0)) ** 2 / 2.0
    assert cm["geo_cv_pct"] == pytest.approx(100 * math.sqrt(math.exp(var_ln) - 1))
    rows = nca.results_rows(rep)
    assert len(rows) == 2 and rows[0]["subject"] == "a"
    one = nca.summarize([nca.nca_subject(prof("c", 5.0))])
    assert one["cmax"]["sd"] is None and one["cmax"]["geo_cv_pct"] is None


def test_nca_validation_errors(tmp_path: Path) -> None:
    obs = [nca.Observation(0.0, 1.0), nca.Observation(1.0, 0.5)]
    with pytest.raises(StatsInputError):
        nca.nca_subject(nca.SubjectProfile("x", 1.0, "inhaled", obs))
    with pytest.raises(StatsInputError):
        nca.nca_subject(nca.SubjectProfile("x", 0.0, "iv", obs))
    with pytest.raises(StatsInputError):
        nca.run_nca([], min_points=2)
    with pytest.raises(StatsInputError):
        nca.run_nca([], lloq=-1.0)
    bad = _write_csv(tmp_path / "b.csv", "subject,time,conc", ["1,0,1"])
    with pytest.raises(StatsInputError, match="missing required"):
        nca.read_profiles(bad)
    nonnum = _write_csv(tmp_path / "n.csv", "subject,time,conc,dose,route", ["1,x,1,10,iv"])
    with pytest.raises(StatsInputError):
        nca.read_profiles(nonnum)
    junk = _write_csv(tmp_path / "j.csv", "subject,time,conc,dose,route", ["1,0,abc,10,iv"])
    with pytest.raises(StatsInputError):
        nca.read_profiles(junk)
    dose = _write_csv(
        tmp_path / "d.csv", "subject,time,conc,dose,route", ["1,0,1,10,iv", "1,1,1,20,iv"]
    )
    with pytest.raises(StatsInputError, match="dose differs"):
        nca.read_profiles(dose)
    empty = _write_csv(tmp_path / "e.csv", "subject,time,conc,dose,route", [])
    with pytest.raises(StatsInputError):
        nca.read_profiles(empty)
    nosub = _write_csv(tmp_path / "s.csv", "subject,time,conc,dose,route", [",0,1,10,iv"])
    with pytest.raises(StatsInputError):
        nca.read_profiles(nosub)


def test_read_profiles_blq_text_and_lloq(tmp_path: Path) -> None:
    p = _write_csv(
        tmp_path / "p.csv",
        "subject,time,conc,dose,route",
        ["1,0,BLQ,10,iv", "1,1,5,10,iv", "1,2,<0.5,10,iv", "1,4,0.3,10,iv", "1,6,,10,iv"],
    )
    prof = nca.read_profiles(p, lloq=0.5)[0]
    assert [o.blq for o in prof.obs] == [True, False, True, True]  # blank dropped as missing


# ----------------------------------------------------------------------- HED


def test_hed_reference_rat_50() -> None:
    assert hed.hed_from_noael("rat", 50.0).hed_mg_per_kg == pytest.approx(50 * 6 / 37)
    assert round(50 * 6 / 37, 1) == 8.1
    for sp, km in [
        ("mouse", 3),
        ("dog", 20),
        ("monkey", 12),
        ("rabbit", 12),
        ("minipig", 27),
        ("guinea pig", 8),
        ("hamster", 5),
    ]:
        assert hed.hed_from_noael(sp, 10.0).hed_mg_per_kg == pytest.approx(10 * km / 37)
    assert hed.normalize_species("Cynomolgus") == "monkey"
    assert hed.normalize_species("guinea_pig") == "guinea pig"


def test_mrsd_picks_most_sensitive_and_applies_factor() -> None:
    res = hed.mrsd({"rat": 50.0, "dog": 10.0})
    assert res["most_sensitive_species"] == "dog"
    assert res["hed_mg_per_kg"] == pytest.approx(10 * 20 / 37)
    assert res["mrsd_mg_per_kg"] == pytest.approx(10 * 20 / 37 / 10)
    assert res["mrsd_mg"] == pytest.approx(10 * 20 / 37 / 10 * 60)
    assert res["recommendation"]["approach"] == "NOAEL"
    rel = hed.mrsd({"rat": 50.0, "dog": 10.0}, relevant_species=["rat"], safety_factor=5)
    assert rel["most_sensitive_species"] == "rat"
    assert rel["mrsd_mg_per_kg"] == pytest.approx(50 * 6 / 37 / 5)
    hw = hed.mrsd({"rat": 50.0}, human_weight_kg=70)
    assert hw["mrsd_mg"] == pytest.approx(50 * 6 / 37 / 10 * 70)


def test_hed_supplied_weight_uses_exponent_method() -> None:
    row = hed.hed_from_noael("rat", 50.0, animal_weight_kg=0.25)
    assert row.method == "weight^0.33"
    assert row.hed_mg_per_kg == pytest.approx(50 * (0.25 / 60.0) ** 0.33)
    res = hed.mrsd({"rat": 50.0, "dog": 10.0}, animal_weights={"Rat": 0.25})
    sources = {r["species"]: r["weight_source"] for r in res["species"]}
    assert sources == {"rat": "supplied", "dog": "standard table"}


def test_mabel_recommendation_for_high_risk() -> None:
    res = hed.mrsd({"rat": 50.0}, mechanism="immune-activating", mabel_dose_mg=0.05)
    assert res["recommendation"]["approach"] == "MABEL"
    assert "EMA" in res["recommendation"]["reason"]
    assert res["recommended_starting_dose_mg"] == 0.05
    assert "MABEL" in res["recommended_basis"]
    higher = hed.mrsd({"rat": 50.0}, mechanism="agonist", mabel_dose_mg=1e6)
    assert higher["recommended_starting_dose_mg"] == pytest.approx(higher["mrsd_mg"])
    none = hed.mrsd({"rat": 50.0}, mechanism="novel")
    assert "not supplied" in none["recommended_basis"]


@pytest.mark.parametrize(
    "call",
    [
        lambda: hed.mrsd({}),
        lambda: hed.hed_from_noael("unicorn", 5.0),
        lambda: hed.hed_from_noael("human", 5.0),
        lambda: hed.hed_from_noael("rat", -1.0),
        lambda: hed.hed_from_noael("rat", 5.0, animal_weight_kg=0.0),
        lambda: hed.mrsd({"rat": 5.0}, safety_factor=0),
        lambda: hed.mrsd({"rat": 5.0}, mechanism="weird"),
        lambda: hed.mrsd({"rat": 5.0}, relevant_species=["dog"]),
        lambda: hed.mrsd({"rat": 5.0}, mabel_dose_mg=-1.0),
    ],
)
def test_hed_invalid(call: Any) -> None:
    with pytest.raises(StatsInputError):
        call()


# ---------------------------------------------------- disproportionality


def test_disproportionality_hand_computed_example() -> None:
    r = disproportionality.disproportionality(10, 90, 20, 880)
    # PRR = (10/100) / (20/900) = 4.5
    assert r["prr"] == pytest.approx(4.5, abs=1e-3)
    # chi2 = 1000 (10*880 - 90*20)^2 / (100 * 900 * 30 * 970) = 49e9 / 2.619e9
    assert r["chi2"] == pytest.approx(18.709, abs=1e-3)
    # Yates: 1000 (7000 - 500)^2 / 2.619e9 = 42.25e9 / 2.619e9
    assert r["chi2_yates"] == pytest.approx(16.132, abs=1e-3)
    # ROR = 8800 / 1800
    assert r["ror"] == pytest.approx(4.889, abs=1e-3)
    se = math.sqrt(1 / 10 + 1 / 90 + 1 / 20 + 1 / 880)
    assert r["ror_ci95"][0] == pytest.approx(math.exp(math.log(8800 / 1800) - 1.96 * se), abs=2e-3)
    assert r["ror_ci95"][1] == pytest.approx(math.exp(math.log(8800 / 1800) + 1.96 * se), abs=2e-3)
    # IC: E = 100*30/1000 = 3, IC = log2(10.5 / 3.5) = log2(3)
    assert r["ic"] == pytest.approx(1.585, abs=1e-3)
    assert r["ic025"] == pytest.approx(0.508, abs=1e-3)
    assert r["ic975"] == pytest.approx(2.311, abs=1e-3)
    assert r["flags"]["evans_criteria_met"] is True and r["flags"]["ic025_gt_0"] is True
    assert r["continuity_correction_applied"] is False
    assert any("incidence" in s for s in r["limitations"])
    assert "causality" in r["interpretation"]


def test_zero_cell_continuity_correction() -> None:
    r = disproportionality.disproportionality(0, 10, 5, 100)
    assert r["continuity_correction_applied"] is True
    assert r["table"]["a"] == 0.5 and r["table"]["d"] == 100.5
    assert r["prr"] == pytest.approx((0.5 / 11.0) / (5.5 / 106.0), abs=1e-3)
    assert r["prr"] == pytest.approx(0.876, abs=1e-3)
    assert r["flags"]["evans_criteria_met"] is False


def test_evans_requires_all_three_criteria() -> None:
    r = disproportionality.disproportionality(2, 8, 20, 970)  # PRR high but a < 3
    assert r["prr"] > 2 and r["flags"]["evans_criteria_met"] is False


@pytest.mark.parametrize(
    "cells", [(-1, 1, 1, 1), (1.5, 1, 1, 1), (0, 0, 0, 0), (float("nan"), 1, 1, 1)]
)
def test_disproportionality_invalid(cells: tuple[float, ...]) -> None:
    with pytest.raises(StatsInputError):
        disproportionality.disproportionality(*cells)


# ---------------------------------------------------------------- shelf life


def _closed_form_crossing(ts: list[float], ys: list[float], crit: float, conf: float) -> float:
    """Independent single-line derivation: solve (a + b t - C)^2 = (q s)^2 (1/n + (t-m)^2/Sxx)."""
    n = len(ts)
    m = sum(ts) / n
    ybar = sum(ys) / n
    sxx = sum((x - m) ** 2 for x in ts)
    b = sum((x - m) * (y - ybar) for x, y in zip(ts, ys, strict=True)) / sxx
    a = ybar - b * m
    sse = sum((y - a - b * x) ** 2 for x, y in zip(ts, ys, strict=True))
    s2 = sse / (n - 2)
    k2 = (t.ppf(conf, n - 2)) ** 2 * s2
    # f(t) = (a - C + b t)^2 - k2 (1/n + (t - m)^2 / sxx) = 0
    u = a - crit
    qa = b * b - k2 / sxx
    qb = 2 * u * b + 2 * k2 * m / sxx
    qc = u * u - k2 * (1 / n + m * m / sxx)
    disc = math.sqrt(qb * qb - 4 * qa * qc)
    roots = sorted([(-qb - disc) / (2 * qa), (-qb + disc) / (2 * qa)])
    return float(next(r for r in roots if r > 0 and a + b * r < crit + 1e-9 * 0 + 1e9))


def test_shelf_life_single_batch_matches_closed_form() -> None:
    ts = [0.0, 3.0, 6.0, 9.0, 12.0, 18.0, 24.0]
    ys = [100.1, 99.2, 98.7, 97.5, 96.9, 95.2, 93.0]
    res = shelflife.evaluate({"A": (ts, ys)}, criterion=90.0, direction="decreasing")
    ref = _closed_form_crossing(ts, ys, 90.0, 0.95)
    assert res["recommended"]["crossing_months"] == pytest.approx(ref, rel=1e-4)
    assert res["recommended"]["scenario"] == "pooled"
    assert res["poolability"]["note"].startswith("single batch")
    assert res["data_period_months"] == 24.0
    # ref is ~ 37 months: beyond data but inside min(2*24, 24+12) = 36 -> check flagged limit
    limit = res["recommended"]["extrapolation_limit_months"]
    assert limit == 36.0
    assert res["recommended"]["beyond_extrapolation_limit"] is (ref > 36.0)
    if ref > 36.0:
        assert "beyond the ICH Q1E extrapolation limit" in res["recommended"]["flag"]
        assert res["recommended"]["proposed_shelf_life_months"] == 36.0


def test_shelf_life_within_data_no_flag_and_increasing_direction() -> None:
    ts = [0.0, 3.0, 6.0, 9.0, 12.0, 18.0]
    ys = [1.0, 1.4, 1.9, 2.2, 2.8, 4.1]  # impurity grows
    res = shelflife.evaluate({"A": (ts, ys)}, criterion=3.0, direction="increasing")
    assert res["bound_used"] == "upper"
    rec = res["recommended"]
    assert 0 < rec["crossing_months"] < 18.0 and rec["status"] == "within_data"
    assert "flag" not in rec
    # upper bound reaches 3.0 earlier than the mean line does (mean line crosses ~ 13.7)
    slope = np.polyfit(ts, ys, 1)
    mean_cross = (3.0 - slope[1]) / slope[0]
    assert rec["crossing_months"] < mean_cross


def test_shelf_life_pooled_batches_closed_form() -> None:
    rng = np.random.default_rng(7)  # fixed-seed test data only, library code is deterministic
    ts = [0.0, 3.0, 6.0, 9.0, 12.0, 18.0]
    data = {}
    for k in ("B1", "B2", "B3"):
        data[k] = (ts, [float(100.0 - 0.4 * x + rng.normal(0, 0.15)) for x in ts])
    res = shelflife.evaluate(data, criterion=90.0)
    assert res["poolability"]["slopes"]["poolable"] is True
    assert res["poolability"]["intercepts"]["poolable"] is True
    assert res["recommended"]["scenario"] == "pooled"
    all_t = [x for k in data for x in data[k][0]]
    all_y = [y for k in data for y in data[k][1]]
    ref = _closed_form_crossing(all_t, all_y, 90.0, 0.95)
    assert res["recommended"]["crossing_months"] == pytest.approx(ref, rel=1e-4)
    assert res["pooled_fit"]["slope_per_month"] == pytest.approx(-0.4, abs=0.03)


def test_shelf_life_unpoolable_slopes_worst_batch_governs() -> None:
    ts = [0.0, 3.0, 6.0, 9.0, 12.0]
    data = {
        "B1": (ts, [100.0, 99.5, 99.1, 98.4, 98.0]),
        "B2": (ts, [100.0, 98.0, 96.1, 93.9, 92.0]),
        "B3": (ts, [100.1, 99.4, 98.9, 98.6, 98.0]),
    }
    res = shelflife.evaluate(data, criterion=90.0)
    assert res["poolability"]["slopes"]["poolable"] is False
    assert res["poolability"]["slopes"]["p"] < 0.25
    rec = res["recommended"]
    assert rec["scenario"] == "separate_batches"
    per = rec["crossing_by_line_months"]
    assert rec["crossing_months"] == min(v for v in per.values() if v is not None)
    assert per["B2"] is not None and per["B2"] < 15.0
    # B2 governs: independent per-batch fit gives crossing close to (but below) mean-line time
    b, a = np.polyfit(ts, data["B2"][1], 1)
    assert per["B2"] < (90.0 - a) / b


def test_shelf_life_common_slope_when_only_intercepts_differ() -> None:
    ts = [0.0, 3.0, 6.0, 9.0, 12.0]
    data = {
        "B1": (ts, [100.0 - 0.5 * x + (0.02 if i % 2 else -0.02) for i, x in enumerate(ts)]),
        "B2": (ts, [96.0 - 0.5 * x + (0.02 if i % 2 else -0.02) for i, x in enumerate(ts)]),
        "B3": (ts, [98.0 - 0.5 * x + (0.03 if i % 2 else -0.03) for i, x in enumerate(ts)]),
    }
    res = shelflife.evaluate(data, criterion=90.0)
    assert res["poolability"]["slopes"]["poolable"] is True
    assert res["poolability"]["intercepts"]["poolable"] is False
    assert res["recommended"]["scenario"] == "common_slope"
    # B2 (intercept 96) governs: 96 - 0.5 t = 90 -> t = 12 months minus the bound margin
    assert 10.0 < res["recommended"]["crossing_months"] < 12.0


def test_shelf_life_no_crossing_and_immediate_failure() -> None:
    ts = [0.0, 3.0, 6.0, 9.0, 12.0]
    flat = shelflife.evaluate({"A": (ts, [100.0, 100.1, 99.9, 100.0, 100.05])}, 90.0)
    assert flat["recommended"]["crossing_months"] is None
    assert flat["recommended"]["proposed_shelf_life_months"] == 24.0
    assert "horizon" in flat["recommended"]["flag"]
    fail = shelflife.evaluate({"A": (ts, [80.0, 79.5, 79.0, 78.0, 77.9])}, 90.0)
    assert fail["recommended"]["crossing_months"] == 0.0


def test_shelf_life_extrapolation_flag_text() -> None:
    ts = [0.0, 3.0, 6.0, 9.0, 12.0]
    ys = [100.0 - 0.5 * x + (0.1 if i % 2 else -0.1) for i, x in enumerate(ts)]
    res = shelflife.evaluate({"A": (ts, ys)}, criterion=80.0)
    rec = res["recommended"]
    assert rec["extrapolation_limit_months"] == 24.0
    assert rec["beyond_extrapolation_limit"] is True
    assert rec["proposed_shelf_life_months"] == 24.0
    mid = shelflife.evaluate({"A": (ts, ys)}, criterion=88.0)["recommended"]
    assert mid["status"] == "extrapolated" and "extrapolates beyond" in mid["flag"]


@pytest.mark.parametrize(
    "kwargs",
    [
        {"direction": "sideways"},
        {"confidence": 1.0},
        {"pool_alpha": 0.0},
    ],
)
def test_shelf_life_invalid_options(kwargs: dict[str, Any]) -> None:
    data = {"A": ([0.0, 3.0, 6.0, 9.0], [100.0, 99.0, 98.1, 96.9])}
    with pytest.raises(StatsInputError):
        shelflife.evaluate(data, 90.0, **kwargs)


def test_shelf_life_invalid_data(tmp_path: Path) -> None:
    with pytest.raises(StatsInputError):
        shelflife.evaluate({"A": ([0.0, 3.0], [100.0, 99.0])}, 90.0)
    with pytest.raises(StatsInputError):
        shelflife.evaluate({"A": ([0.0, 0.0, 0.0], [100.0, 99.0, 98.0])}, 90.0)
    miss = _write_csv(tmp_path / "m.csv", "batch,time", ["A,0"])
    with pytest.raises(StatsInputError, match="missing required"):
        shelflife.read_stability_csv(miss)
    bad = _write_csv(tmp_path / "b.csv", "batch,time,value", ["A,0,x"])
    with pytest.raises(StatsInputError):
        shelflife.read_stability_csv(bad)
    empty = _write_csv(tmp_path / "e.csv", "batch,time,value", [])
    with pytest.raises(StatsInputError):
        shelflife.read_stability_csv(empty)


# ---------------------------------------------------------------------- HEOR


def test_icer_reference_and_quadrants() -> None:
    r = heor.pairwise_icer(10000, 4.0, 30000, 5.0, wtp=25000)
    assert r["icer"] == pytest.approx(20000.0)  # (30000 - 10000) / (5 - 4)
    assert r["classification"] == "northeast" and r["cost_effective_at_wtp"] is True
    assert r["net_monetary_benefit"] == pytest.approx(25000 * 1.0 - 20000)
    assert heor.pairwise_icer(10000, 4.0, 30000, 5.0, wtp=15000)["cost_effective_at_wtp"] is False
    dom = heor.pairwise_icer(10000, 4.0, 9000, 5.0, wtp=1)
    assert dom["classification"] == "dominant" and dom["icer"] is None
    assert dom["cost_effective_at_wtp"] is True
    dd = heor.pairwise_icer(10000, 5.0, 12000, 4.0, wtp=1e9)
    assert dd["classification"] == "dominated" and dd["cost_effective_at_wtp"] is False
    sw = heor.pairwise_icer(10000, 5.0, 4000, 4.0, wtp=5000)
    assert sw["classification"] == "southwest" and sw["icer"] == pytest.approx(6000.0)
    assert sw["cost_effective_at_wtp"] is True  # saving 6000 per unit lost exceeds 5000
    eq = heor.pairwise_icer(100, 1.0, 100, 1.0)
    assert eq["classification"] == "equivalent" and eq["icer"] is None
    with pytest.raises(StatsInputError):
        heor.pairwise_icer(1, 1, 2, 2, wtp=-5)


def test_icer_multi_strategy_dominance() -> None:
    res = heor.icer_analysis(
        [
            ("E", 4000.0, 1.2),
            ("A", 0.0, 0.0),
            ("C", 3000.0, 1.5),
            ("D", 1500.0, 1.1),
            ("B", 1000.0, 1.0),
        ],
        wtp=4500.0,
    )
    by = {r["strategy"]: r for r in res["table"]}
    assert [r["strategy"] for r in res["table"]] == ["A", "B", "D", "C", "E"]
    assert by["E"]["status"] == "dominated"
    # D lies above the B-C line: cost on the line at effect 1.1 = 1000 + 4000 * 0.1 = 1400 < 1500
    assert by["D"]["status"] == "extendedly dominated"
    assert by["B"]["icer_vs_previous"] == pytest.approx(1000.0)
    assert by["C"]["icer_vs_previous"] == pytest.approx(2000.0 / 0.5)
    assert by["C"]["compared_with"] == "B"
    assert res["preferred_at_wtp"] == "C"
    assert (
        heor.icer_analysis([("A", 0, 0), ("B", 1, 1), ("C", 5, 2)], wtp=0.5)["preferred_at_wtp"]
        == "A"
    )


def test_icer_two_strategies_and_errors() -> None:
    res = heor.icer_analysis([("old", 10000, 4.0), ("new", 30000, 5.0)])
    assert res["icer"] == pytest.approx(20000.0) and res["intervention"] == "new"
    with pytest.raises(StatsInputError):
        heor.icer_analysis([("a", 1, 1)])
    with pytest.raises(StatsInputError):
        heor.icer_analysis([("a", 1, 1), ("a", 2, 2)])


def test_icer_sensitivity_tornado() -> None:
    rows = heor.icer_sensitivity(10000, 4.0, 30000, 5.0, vary_pct=10)
    by = {r["parameter"]: r for r in rows}
    # effect_intervention 4.5 -> 20000 / 0.5 = 40000; 5.5 -> 20000 / 1.5 = 13333.33
    assert by["effect_intervention"]["icer_at_low"] == pytest.approx(40000.0)
    assert by["effect_intervention"]["icer_at_high"] == pytest.approx(20000 / 1.5)
    # cost_intervention 27000 -> 17000; 33000 -> 23000
    assert by["cost_intervention"]["icer_at_low"] == pytest.approx(17000.0)
    assert by["cost_intervention"]["icer_at_high"] == pytest.approx(23000.0)
    assert by["cost_intervention"]["swing"] == pytest.approx(6000.0)
    assert rows[0]["swing"] >= rows[-1]["swing"]
    undefined = heor.icer_sensitivity(10000, 4.0, 30000, 5.0, vary_pct=20)
    assert any(r["swing"] == math.inf for r in undefined)
    with pytest.raises(StatsInputError):
        heor.icer_sensitivity(1, 1, 2, 2, vary_pct=0)


def test_budget_impact_by_year_and_cumulative() -> None:
    res = heor.budget_impact([1000, 1000], [0.2, 0.5], 5000.0, 3000.0, vary_pct=10)
    y1, y2 = res["years"]
    assert y1["net_budget_impact"] == pytest.approx(1000 * 0.2 * 2000)  # 400,000
    assert y2["net_budget_impact"] == pytest.approx(1000 * 0.5 * 2000)  # 1,000,000
    assert y2["cumulative_net_budget_impact"] == pytest.approx(1_400_000)
    assert y1["cost_without_intervention"] == 3_000_000
    assert y1["cost_with_intervention"] == pytest.approx(1000 * (0.2 * 5000 + 0.8 * 3000))
    assert res["total_net_budget_impact"] == pytest.approx(1_400_000)
    by = {r["parameter"]: r for r in res["sensitivity"]}
    assert by["population"]["cumulative_at_high"] == pytest.approx(1_400_000 * 1.1)
    # intervention cost 4500: net = 1000 * (0.2 + 0.5) * (4500 - 3000)
    assert by["cost_intervention"]["cumulative_at_low"] == pytest.approx(1000 * 0.7 * 1500)
    assert res["sensitivity"][0]["swing"] >= res["sensitivity"][-1]["swing"]
    capped = heor.budget_impact([100], [0.95], 10.0, 5.0, 20.0)
    up = next(r for r in capped["sensitivity"] if r["parameter"] == "uptake")
    assert up["cumulative_at_high"] == pytest.approx(100 * 1.0 * 5)  # uptake capped at 1


@pytest.mark.parametrize(
    "args",
    [
        ([], [], 1.0, 1.0),
        ([100.0], [0.1, 0.2], 1.0, 1.0),
        ([-1.0], [0.1], 1.0, 1.0),
        ([100.0], [1.5], 1.0, 1.0),
        ([100.0], [0.5], -1.0, 1.0),
    ],
)
def test_budget_impact_invalid(args: tuple[Any, ...]) -> None:
    with pytest.raises(StatsInputError):
        heor.budget_impact(*args)
    with pytest.raises(StatsInputError):
        heor.budget_impact([100.0], [0.5], 1.0, 1.0, vary_pct=150)


# ------------------------------------------------------------------ accuracy


def test_reference_suite_all_matched() -> None:
    cases = accuracy.reference_suite()
    assert len(cases) >= 6
    assert all({"name", "expected", "got", "matched"} <= set(c) for c in cases)
    assert all(c["matched"] for c in cases), [c for c in cases if not c["matched"]]
    assert accuracy.accuracy_pct(cases) == 100.0
    assert accuracy.accuracy_pct([{"matched": True}, {"matched": False}]) == 50.0


def test_package_exports() -> None:
    for name in stats.__all__:
        assert hasattr(stats, name)
    assert stats.two_means(0.5, 1.0, 0.9).n1 == 86


# ----------------------------------------------------------------------- CLI


def _json(res: Any) -> dict[str, Any]:
    return json.loads(res.stdout)  # type: ignore[no-any-return]


def test_cli_sample_size_reference_and_report(tmp_path: Path) -> None:
    out = tmp_path / "ss.json"
    res = runner.invoke(
        app,
        [
            "sample-size",
            "--design",
            "two-means",
            "--delta",
            "0.5",
            "--sd",
            "1",
            "--power",
            "0.9",
            "--out",
            str(out),
            "--json",
        ],
    )
    assert res.exit_code == 0, res.stdout
    data = _json(res)["data"]
    assert data["result"]["n_group1"] == 86 and len(data["sensitivity"]) == 20
    saved = json.loads(out.read_text())
    assert saved["result"]["formula"] and saved["result"]["assumptions"]
    assert "DRAFT" in saved["banner"]
    text = runner.invoke(
        app,
        [
            "sample-size",
            "--design",
            "logrank",
            "--hr",
            "0.7",
            "--event-prob",
            "0.6",
            "--out",
            str(out),
            "--no-sensitivity",
        ],
    )
    assert text.exit_code == 0 and "events 247" in text.stdout and len(text.stdout) < 6000


@pytest.mark.parametrize(
    "extra",
    [
        ["--power", "1.5"],
        ["--power", "0"],
        ["--alpha", "-0.1"],
        ["--dropout", "1"],
    ],
)
def test_cli_sample_size_invalid_exit_2(tmp_path: Path, extra: list[str]) -> None:
    res = runner.invoke(
        app,
        [
            "sample-size",
            "--design",
            "two-means",
            "--delta",
            "0.5",
            "--sd",
            "1",
            *extra,
            "--out",
            str(tmp_path / "o.json"),
        ],
    )
    assert res.exit_code == 2


def test_cli_sample_size_unknown_design_and_missing_param(tmp_path: Path) -> None:
    o = str(tmp_path / "o.json")
    assert runner.invoke(app, ["sample-size", "--design", "x", "--out", o]).exit_code == 2
    assert runner.invoke(app, ["sample-size", "--design", "two-means", "--out", o]).exit_code == 2


def test_cli_nca_writes_csv_and_json(tmp_path: Path) -> None:
    rows = [f"1,{a},{b},{THEO_DOSE:g},oral" for a, b in zip(THEO_T, THEO_C, strict=True)]
    src = _write_csv(tmp_path / "theoph.csv", "subject,time,conc,dose,route", rows)
    out = tmp_path / "rep" / "nca.json"
    res = runner.invoke(app, ["nca", str(src), "--out", str(out), "--json"])
    assert res.exit_code == 0, res.stdout
    assert (tmp_path / "rep" / "nca_results.csv").exists()
    rep = json.loads(out.read_text())
    assert rep["subjects"][0]["t_half"] == pytest.approx(14.3, rel=0.01)
    assert rep["method"]["blq_rule"] == "default"
    plain = runner.invoke(app, ["nca", str(src), "--out", str(out), "--blq-rule", "zero"])
    assert plain.exit_code == 0 and "geo-mean" in plain.stdout


def test_cli_nca_errors(tmp_path: Path) -> None:
    assert runner.invoke(app, ["nca", str(tmp_path / "nope.csv")]).exit_code == 1
    bad = _write_csv(tmp_path / "b.csv", "subject,time", ["1,0"])
    assert runner.invoke(app, ["nca", str(bad), "--out", str(tmp_path / "o.json")]).exit_code == 2
    ok = _write_csv(tmp_path / "ok.csv", "subject,time,conc,dose,route", ["1,0,5,10,iv"])
    res = runner.invoke(
        app, ["nca", str(ok), "--blq-rule", "nope", "--out", str(tmp_path / "o.json")]
    )
    assert res.exit_code == 2


def test_cli_hed(tmp_path: Path) -> None:
    out = tmp_path / "hed.json"
    res = runner.invoke(
        app, ["hed", "--noael", "rat=50", "--noael", "dog=10", "--out", str(out), "--json"]
    )
    assert res.exit_code == 0
    d = _json(res)["data"]
    assert d["most_sensitive_species"] == "dog"
    res2 = runner.invoke(
        app,
        [
            "hed",
            "--noael",
            "rat=50",
            "--mechanism",
            "agonist",
            "--mabel-dose",
            "0.1",
            "--out",
            str(out),
        ],
    )
    assert res2.exit_code == 0 and "MABEL" in res2.stdout
    assert runner.invoke(app, ["hed", "--noael", "rat", "--out", str(out)]).exit_code == 2
    assert runner.invoke(app, ["hed", "--noael", "rat=x", "--out", str(out)]).exit_code == 2
    assert runner.invoke(app, ["hed", "--noael", "cat=5", "--out", str(out)]).exit_code == 2


def test_cli_disproportionality(tmp_path: Path) -> None:
    out = tmp_path / "d.json"
    res = runner.invoke(
        app,
        [
            "disproportionality",
            "--a",
            "10",
            "--b",
            "90",
            "--c",
            "20",
            "--d",
            "880",
            "--out",
            str(out),
            "--json",
        ],
    )
    assert res.exit_code == 0
    assert _json(res)["data"]["prr"] == pytest.approx(4.5)
    bad = runner.invoke(
        app,
        ["disproportionality", "--a", "0", "--b", "0", "--c", "0", "--d", "0", "--out", str(out)],
    )
    assert bad.exit_code == 2
    text = runner.invoke(
        app,
        [
            "disproportionality",
            "--a",
            "10",
            "--b",
            "90",
            "--c",
            "20",
            "--d",
            "880",
            "--out",
            str(out),
        ],
    )
    assert "Limitations" in text.stdout and "PRR 4.500" in text.stdout


def test_cli_shelf_life(tmp_path: Path) -> None:
    ts = [0, 3, 6, 9, 12, 18]
    rows = []
    for batch, off in (("B1", 0.0), ("B2", 0.05), ("B3", -0.05)):
        for i, x in enumerate(ts):
            noise = [0.3, -0.2, 0.1, -0.3, 0.2, -0.1][(i + len(rows) // 6 * 2) % 6]
            rows.append(f"{batch},{x},{100 + off - 0.5 * x + noise:.3f}")
    src = _write_csv(tmp_path / "s.csv", "batch,time,value", rows)
    out = tmp_path / "sl.json"
    res = runner.invoke(
        app, ["shelf-life", str(src), "--criterion", "90", "--out", str(out), "--json"]
    )
    assert res.exit_code == 0, res.stdout
    rep = json.loads(out.read_text())
    assert rep["recommended"]["scenario"] == "pooled" and rep["data_period_months"] == 18.0
    txt = runner.invoke(
        app,
        [
            "shelf-life",
            str(src),
            "--criterion",
            "90",
            "--out",
            str(out),
            "--direction",
            "decreasing",
        ],
    )
    assert txt.exit_code == 0 and "recommended scenario" in txt.stdout
    bad = runner.invoke(
        app, ["shelf-life", str(src), "--criterion", "90", "--direction", "up", "--out", str(out)]
    )
    assert bad.exit_code == 2
    assert (
        runner.invoke(app, ["shelf-life", str(tmp_path / "no.csv"), "--criterion", "9"]).exit_code
        == 1
    )


def test_cli_icer_and_budget(tmp_path: Path) -> None:
    out = tmp_path / "i.json"
    res = runner.invoke(
        app,
        [
            "icer",
            "--strategy",
            "old:10000:4",
            "--strategy",
            "new:30000:5",
            "--wtp",
            "25000",
            "--out",
            str(out),
            "--json",
        ],
    )
    assert res.exit_code == 0
    d = _json(res)["data"]
    assert d["icer"] == pytest.approx(20000.0) and d["cost_effective_at_wtp"] is True
    assert d["sensitivity"][0]["parameter"]
    multi = runner.invoke(
        app,
        [
            "icer",
            "--strategy",
            "A:0:0",
            "--strategy",
            "B:1000:1",
            "--strategy",
            "C:3000:1.5",
            "--out",
            str(out),
        ],
    )
    assert multi.exit_code == 0 and "frontier" in multi.stdout
    assert runner.invoke(app, ["icer", "--strategy", "A:0", "--out", str(out)]).exit_code == 2
    assert (
        runner.invoke(
            app, ["icer", "--strategy", "A:0:x", "--strategy", "B:1:1", "--out", str(out)]
        ).exit_code
        == 2
    )
    one = runner.invoke(app, ["icer", "--strategy", "A:0:0", "--out", str(out)])
    assert one.exit_code == 2
    bud = runner.invoke(
        app,
        [
            "budget-impact",
            "--population",
            "1000,1000",
            "--uptake",
            "0.2,0.5",
            "--cost-intervention",
            "5000",
            "--cost-comparator",
            "3000",
            "--out",
            str(out),
            "--json",
        ],
    )
    assert bud.exit_code == 0
    assert _json(bud)["data"]["total_net_budget_impact"] == pytest.approx(1_400_000)
    single = runner.invoke(
        app,
        [
            "budget-impact",
            "--population",
            "1000",
            "--uptake",
            "0.2,0.5",
            "--cost-intervention",
            "5000",
            "--cost-comparator",
            "3000",
            "--out",
            str(out),
        ],
    )
    assert single.exit_code == 0 and "year 2" in single.stdout
    badb = runner.invoke(
        app,
        [
            "budget-impact",
            "--population",
            "a",
            "--uptake",
            "0.2",
            "--cost-intervention",
            "1",
            "--cost-comparator",
            "1",
            "--out",
            str(out),
        ],
    )
    assert badb.exit_code == 2


def test_cli_accuracy_and_help(tmp_path: Path) -> None:
    res = runner.invoke(app, ["accuracy", "--out", str(tmp_path / "a.json"), "--json"])
    assert res.exit_code == 0 and _json(res)["data"]["accuracy_pct"] == 100.0
    plain = runner.invoke(app, ["accuracy", "--out", str(tmp_path / "a.json")])
    assert "100.0%" in plain.stdout
    for cmd in (
        "sample-size",
        "nca",
        "hed",
        "disproportionality",
        "shelf-life",
        "icer",
        "budget-impact",
    ):
        h = runner.invoke(app, [cmd, "--help"])
        assert h.exit_code == 0 and "--json" in h.stdout
