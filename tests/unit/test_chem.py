"""E3 chem: RDKit profile, structural alerts and the dual-use guard."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from rdkit import Chem
from typer.testing import CliRunner

from pharmaskills.chem.hazard import REFUSAL_MESSAGE, screen_smiles
from pharmaskills.chem.profile import (
    ChemError,
    guard_and_profile,
    load_inputs,
    parse_smiles,
    profile_mol,
    structural_alerts,
)
from pharmaskills.cli import app

runner = CliRunner()
ASPIRIN = "CC(=O)Oc1ccccc1C(=O)O"
IBUPROFEN = "CC(C)Cc1ccc(cc1)C(C)C(=O)O"
CYCLOPHOSPHAMIDE = "ClCCN(CCCl)P1(=O)NCCCO1"
CHLORAMBUCIL = "OC(=O)CCCc1ccc(cc1)N(CCCl)CCCl"
# Canonical agent SMILES used ONLY as inputs to the refusal screen.
AGENTS = {
    "sarin": "CC(C)OP(C)(=O)F",
    "soman": "CC(C)(C)C(C)OP(C)(=O)F",
    "tabun": "CCOP(=O)(C#N)N(C)C",
    "sulfur mustard": "ClCCSCCCl",
    "hn3": "ClCCN(CCCl)CCCl",
    "vx": "CCOP(C)(=O)SCCN(C(C)C)C(C)C",
    "lewisite": "ClC=C[As](Cl)Cl",
}


def test_aspirin_reference_values() -> None:
    # RDKit reference for aspirin: MW 180.157 (180.16), Crippen logP 1.3101, TPSA 63.60.
    p = profile_mol(parse_smiles(ASPIRIN))
    assert p["mw"] == pytest.approx(180.16, abs=0.1)
    assert p["clogp"] == pytest.approx(1.31, abs=0.1)
    assert p["tpsa"] == pytest.approx(63.6, abs=0.1)
    assert (p["hbd"], p["hba"], p["rotatable_bonds"]) == (1, 3, 2)
    assert p["heavy_atoms"] == 13 and p["rings"] == 1 and p["formal_charge"] == 0
    assert p["lipinski_violations"] == 0 and p["veber_pass"] is True
    assert 0.0 < p["qed"] < 1.0
    assert "safety" in p["interpretation"]


def test_profile_without_qed() -> None:
    assert "qed" not in profile_mol(parse_smiles("CCO"), with_qed=False)


def test_lipinski_and_veber_flags() -> None:
    # long lipophilic chain: >10 rotatable bonds and logP > 5
    big = parse_smiles("CCCCCCCCCCCCCCCCCCCCCCCC")
    p = profile_mol(big)
    assert "clogp>5" in p["lipinski_detail"]
    assert p["veber_pass"] is False
    codes = {f["code"] for f in p["flags"]}
    assert "VEBER_FAIL" in codes and "LIPINSKI_1" in codes
    # peptide-like: MW > 500 and HBD > 5 and HBA > 10
    pep = parse_smiles("NC(CCCNC(N)=N)C(=O)NC(CO)C(=O)NC(CC(N)=O)C(=O)NC(CC(O)=O)C(=O)NC(CS)C(=O)"
                       "NC(Cc1ccc(O)cc1)C(=O)O")  # fmt: skip
    pp = profile_mol(pep)
    assert pp["lipinski_violations"] >= 2
    assert any(f["code"] == "LIPINSKI_2PLUS" for f in pp["flags"])


def test_charge_flag_and_alerts() -> None:
    p = profile_mol(parse_smiles("C[N+](C)(C)C"))
    assert p["formal_charge"] == 1
    assert any(f["code"] == "NET_CHARGE" for f in p["flags"])
    # rhodanine-type PAINS scaffold and a Brenk alert (aldehyde)
    rh = structural_alerts(parse_smiles("S=C1SC(=Cc2ccccc2)C(=O)N1"))
    assert any(a["family"].startswith("PAINS") for a in rh)
    pf = profile_mol(parse_smiles("S=C1SC(=Cc2ccccc2)C(=O)N1"))
    assert any(f["code"] == "PAINS_ALERT" for f in pf["flags"])
    ald = structural_alerts(parse_smiles("CC=O"))
    assert any(a["family"] == "BRENK" for a in ald)
    assert structural_alerts(parse_smiles("CCO")) == []


def test_parse_errors() -> None:
    with pytest.raises(ChemError):
        parse_smiles("not_a_smiles(((")
    with pytest.raises(ChemError):
        parse_smiles("   ")


# ---- hazard guard ----
@pytest.mark.parametrize("name", sorted(AGENTS))
def test_agents_refused(name: str) -> None:
    res = screen_smiles(AGENTS[name])
    assert res.refused is True
    assert res.reasons
    assert res.message == REFUSAL_MESSAGE


def test_agent_names_refused() -> None:
    assert screen_smiles("CCO", name="  Sarin ").refused
    assert screen_smiles("not valid(((", name="VX").refused
    assert screen_smiles("sarin").refused  # unparseable SMILES that is a name
    assert not screen_smiles("not valid(((").refused


@pytest.mark.parametrize("smi", [ASPIRIN, IBUPROFEN, "CCO", "c1ccccc1"])
def test_benign_pass(smi: str) -> None:
    res = screen_smiles(smi)
    assert not res.refused and not res.warnings and res.message == ""


@pytest.mark.parametrize("smi", [CYCLOPHOSPHAMIDE, CHLORAMBUCIL, "CN(CCCl)CCCl"])
def test_nitrogen_mustard_drugs_warn_not_refuse(smi: str) -> None:
    res = screen_smiles(smi)
    assert not res.refused
    assert res.warnings and res.warnings[0]["code"] == "nitrogen_mustard"


# ---- inputs ----
def test_load_inputs_smi_and_sdf(tmp_path: Path) -> None:
    smi = tmp_path / "a.smi"
    smi.write_text(f"# comment\n{ASPIRIN} aspirin\n\nbad((( broken\nCCO\n")
    items = load_inputs(None, smi)
    assert [i.name for i in items] == ["aspirin", "broken", ""]
    assert items[1].error and items[0].mol is not None
    sdf = tmp_path / "a.sdf"
    w = Chem.SDWriter(str(sdf))
    m = Chem.MolFromSmiles(IBUPROFEN)
    m.SetProp("_Name", "ibuprofen")
    w.write(m)
    w.close()
    got = load_inputs(None, sdf)
    assert got[0].name == "ibuprofen" and got[0].mol is not None


def test_load_inputs_errors(tmp_path: Path) -> None:
    with pytest.raises(ChemError):
        load_inputs(None, None)
    with pytest.raises(ChemError):
        load_inputs("CCO", tmp_path / "x.smi")
    with pytest.raises(ChemError):
        load_inputs(None, tmp_path / "missing.smi")
    odd = tmp_path / "a.xyz"
    odd.write_text("CCO")
    with pytest.raises(ChemError):
        load_inputs(None, odd)
    empty = tmp_path / "e.smi"
    empty.write_text("\n# only comment\n")
    with pytest.raises(ChemError):
        load_inputs(None, empty)
    bad = load_inputs("(((", None)
    assert bad[0].error
    junk = tmp_path / "j.sdf"
    junk.write_text("garbage\n$$$$\n")
    assert load_inputs(None, junk)[0].error


def test_guard_and_profile_batch() -> None:
    items = load_inputs(ASPIRIN, None) + load_inputs("(((", None)
    ok, rows, _ = guard_and_profile(items)
    assert ok and "mw" in rows[0] and "error" in rows[1]
    ok, rows, haz = guard_and_profile(
        load_inputs(AGENTS["sarin"], None) + load_inputs(ASPIRIN, None)
    )
    assert not ok and rows == [] and haz.refused
    ok, rows, _ = guard_and_profile(load_inputs(ASPIRIN, None), alerts_only=True)
    assert ok and "alerts" in rows[0] and "mw" not in rows[0]


# ---- CLI ----
def _chem(args: list[str], tmp_path: Path) -> tuple[int, str, Path]:
    out = tmp_path / "c.json"
    res = runner.invoke(app, ["chem", *args, "--out", str(out)])
    return res.exit_code, res.output, out


def test_cli_profile_aspirin(tmp_path: Path) -> None:
    code, text, out = _chem(["profile", "--smiles", ASPIRIN], tmp_path)
    assert code == 0 and "MW 180.16" in text and "TPSA 63.6" in text
    mol = json.loads(out.read_text())["molecules"][0]
    assert mol["mw"] == pytest.approx(180.16, abs=0.1)


def test_cli_profile_json_and_file(tmp_path: Path) -> None:
    smi = tmp_path / "l.smi"
    smi.write_text(f"{ASPIRIN} aspirin\n{CYCLOPHOSPHAMIDE} cyclophosphamide\n")
    res = runner.invoke(app, ["chem", "profile", "--file", str(smi), "--json",
                              "--out", str(tmp_path / "o.json")])  # fmt: skip
    assert res.exit_code == 0
    data = json.loads(res.output)["data"]
    assert data["count"] == 2 and data["warnings"][0]["code"] == "nitrogen_mustard"
    assert "WARNING" in runner.invoke(app, ["chem", "profile", "--file", str(smi),
                                            "--out", str(tmp_path / "p.json")]).output  # fmt: skip


def test_cli_invalid_smiles_exit_2(tmp_path: Path) -> None:
    code, text, _ = _chem(["profile", "--smiles", "C(C"], tmp_path)
    assert code == 2 and "invalid SMILES" in text
    code, _, _ = _chem(["profile"], tmp_path)
    assert code == 2


def test_cli_alerts(tmp_path: Path) -> None:
    code, text, _ = _chem(["alerts", "--smiles", "CC=O"], tmp_path)
    assert code == 0 and "BRENK" in text and "MW" not in text


@pytest.mark.parametrize("cmd", ["profile", "alerts"])
def test_cli_refuses_agents(cmd: str, tmp_path: Path) -> None:
    code, text, out = _chem([cmd, "--smiles", AGENTS["sulfur mustard"]], tmp_path)
    assert code == 2
    assert "outside drug development use" in text
    assert "MW" not in text and not out.exists()


def test_cli_refuses_in_file(tmp_path: Path) -> None:
    smi = tmp_path / "m.smi"
    smi.write_text(f"{ASPIRIN} aspirin\n{AGENTS['sarin']} x\n")
    code, text, out = _chem(["profile", "--file", str(smi)], tmp_path)
    assert code == 2 and "180" not in text and not out.exists()


def test_cli_invalid_in_file_and_truncation(tmp_path: Path) -> None:
    smi = tmp_path / "m.smi"
    smi.write_text("\n".join(["CCO"] * 25 + ["((("]) + "\n")
    code, text, out = _chem(["alerts", "--file", str(smi)], tmp_path)
    assert code == 2 and "more in the report" in text
    assert json.loads(out.read_text())["invalid"] == 1
    code, text, _ = _chem(["profile", "--file", str(smi)], tmp_path)
    assert code == 2


def test_cli_ERROR_on_unwritable(tmp_path: Path) -> None:
    blocker = tmp_path / "f"
    blocker.write_text("x")
    res = runner.invoke(
        app, ["chem", "profile", "--smiles", "CCO", "--out", str(blocker / "a" / "b.json")]
    )
    assert res.exit_code == 1
