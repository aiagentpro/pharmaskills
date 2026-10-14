"""Define-XML 2.1 build, validate and render."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from lxml import etree
from typer.testing import CliRunner

from pharmaskills.cli_define import app
from pharmaskills.ct import CTPackage, parse_package
from pharmaskills.define import build_define, render_html, validate_define
from pharmaskills.define.builder import class_name, op_text, safe_oid
from pharmaskills.sdtm.metadata import load_metadata
from pharmaskills.sdtm.pipeline import StudyFolder, build_datasets, load_study_folder
from pharmaskills.sdtm.spec import VarSpec
from pharmaskills.util.xmlsafe import UnsafeXmlError, parse_xml_bytes

ROOT = Path(__file__).resolve().parents[2]
STUDY = ROOT / "synthetic" / "studies" / "PSK-001"
CT_FILE = ROOT / "tests" / "fixtures" / "ct" / "sdtm_terminology_subset.txt"
ODM = "{http://www.cdisc.org/ns/odm/v1.3}"
DEF = "{http://www.cdisc.org/ns/def/v2.1}"
runner = CliRunner()


@pytest.fixture(scope="module")
def ct() -> CTPackage:
    return parse_package(CT_FILE)


@pytest.fixture(scope="module")
def folder() -> StudyFolder:
    return load_study_folder(STUDY, spec_path=STUDY / "gold" / "spec.yaml")


@pytest.fixture(scope="module")
def built(folder: StudyFolder, ct: CTPackage):  # type: ignore[no-untyped-def]
    return build_datasets(folder, ct)


@pytest.fixture(scope="module")
def xml(built, folder: StudyFolder, ct: CTPackage) -> bytes:  # type: ignore[no-untyped-def]
    assert folder.spec is not None
    return build_define(built.datasets, folder.spec, folder.study, ct, load_metadata(), ct.version)


def _mutate(xml: bytes, fn) -> bytes:  # type: ignore[no-untyped-def]
    root = etree.fromstring(xml)  # noqa: S320 - trusted test data
    fn(root)
    return etree.tostring(root, xml_declaration=True, encoding="UTF-8")


def _rules(report) -> set[str]:  # type: ignore[no-untyped-def]
    return {i.rule for i in report.issues if i.severity == "error"}


def test_structure(xml: bytes, built) -> None:  # type: ignore[no-untyped-def]
    root = parse_xml_bytes(xml)
    assert root.tag == ODM + "ODM"
    assert root.get("ODMVersion") == "1.3.2"
    assert root.get(DEF + "Context") == "Submission"
    mdv = root.find(f"{ODM}Study/{ODM}MetaDataVersion")
    assert mdv is not None
    assert mdv.get(DEF + "DefineVersion") == "2.1.0"
    stds = [s.get("Name") for s in mdv.iter(DEF + "Standard")]
    assert stds == ["SDTMIG", "CDISC/NCI"]
    groups = {g.get("Name"): g for g in mdv.iter(ODM + "ItemGroupDef")}
    assert set(groups) == set(built.datasets)
    assert "SUPPAE" in groups
    ae = groups["AE"]
    assert ae.get("OID") == "IG.AE"
    assert ae.get("Purpose") == "Tabulation"
    assert ae.find(DEF + "Class").get("Name") == "EVENTS"  # type: ignore[union-attr]
    leaf = ae.find(DEF + "leaf")
    assert leaf is not None and leaf.get("{http://www.w3.org/1999/xlink}href") == "ae.xpt"
    refs = ae.findall(ODM + "ItemRef")
    assert [r.get("OrderNumber") for r in refs][:2] == ["1", "2"]
    assert any(r.get("KeySequence") for r in refs)
    assert any(r.get("Mandatory") == "Yes" for r in refs)
    assert any(r.get("MethodOID") for r in refs)
    assert groups["TS"].get("Repeating") == "No"
    assert groups["DM"].get("Repeating") == "No"
    items = {i.get("OID"): i for i in mdv.iter(ODM + "ItemDef")}
    assert "IT.AE.AETERM" in items
    assert items["IT.AE.AETERM"].get("DataType") == "text"
    assert items["IT.AE.AESEQ"].get("DataType") == "integer"
    assert items["IT.DM.RFSTDTC"].get("DataType") in ("date", "datetime", "partialDate", "text")
    origins = {i.find(DEF + "Origin").get("Type") for i in items.values()}  # type: ignore[union-attr]
    assert {"Collected", "Derived", "Assigned"} <= origins
    cls = list(mdv.iter(ODM + "CodeList"))
    assert cls
    sex = next(c for c in cls if c.get("OID") == "CL.C66731")
    aliases = [a.get("Name") for a in sex.findall(ODM + "Alias")]
    assert "C66731" in aliases
    assert mdv.findall(ODM + "MethodDef")


def test_deterministic(built, folder: StudyFolder, ct: CTPackage, xml: bytes) -> None:  # type: ignore[no-untyped-def]
    assert folder.spec is not None
    again = build_define(built.datasets, folder.spec, folder.study, ct, load_metadata(), ct.version)
    assert again == xml


def test_without_ct(built, folder: StudyFolder) -> None:  # type: ignore[no-untyped-def]
    assert folder.spec is not None
    out = build_define(built.datasets, folder.spec, folder.study, None, load_metadata())
    root = parse_xml_bytes(out)
    assert not list(root.iter(ODM + "CodeList"))
    assert not list(root.iter(ODM + "CodeListRef"))
    assert validate_define(out, built.datasets).passed


def test_extended_value(built, folder: StudyFolder, ct: CTPackage) -> None:  # type: ignore[no-untyped-def]
    assert folder.spec is not None
    ds = built.datasets["DM"]
    import polars as pl

    df = ds.df.with_columns(pl.lit("NOT-A-TERM").alias("SEX"))
    from dataclasses import replace

    out = build_define({"DM": replace(ds, df=df)}, folder.spec, folder.study, ct, load_metadata())
    root = parse_xml_bytes(out)
    sex = next(c for c in root.iter(ODM + "CodeList") if c.get("OID") == "CL.C66731")
    assert [i.get(DEF + "ExtendedValue") for i in sex.findall(ODM + "CodeListItem")] == ["Yes"]


def test_validator_passes(xml: bytes, built, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    rep = validate_define(xml, built.datasets)
    assert rep.passed, [i.message for i in rep.issues if i.severity == "error"]
    assert rep.engine == "pharmaskills-define-structural"
    infos = {i.rule for i in rep.issues if i.severity == "info"}
    assert {"DEF-RAN-STRUCT", "DEF-SKIP-XSD"} <= infos
    p = tmp_path / "define.xml"
    p.write_bytes(xml)
    assert validate_define(p).passed


def test_dangling_itemoid(xml: bytes) -> None:
    bad = _mutate(xml, lambda r: next(r.iter(ODM + "ItemRef")).set("ItemOID", "IT.NOPE.NOPE"))
    assert "DEF-ITEMREF" in _rules(validate_define(bad))


def test_duplicate_oid(xml: bytes) -> None:
    def fn(r: etree._Element) -> None:
        items = list(r.iter(ODM + "ItemDef"))
        items[1].set("OID", items[0].get("OID"))  # type: ignore[arg-type]

    assert "DEF-OID-DUP" in _rules(validate_define(_mutate(xml, fn)))


def test_missing_dataset(xml: bytes, built) -> None:  # type: ignore[no-untyped-def]
    def fn(r: etree._Element) -> None:
        g = next(x for x in r.iter(ODM + "ItemGroupDef") if x.get("Name") == "VS")
        g.getparent().remove(g)  # type: ignore[union-attr]

    assert "DEF-DS-MISSING" in _rules(validate_define(_mutate(xml, fn), built.datasets))


def test_missing_variable_and_extra(xml: bytes, built) -> None:  # type: ignore[no-untyped-def]
    def fn(r: etree._Element) -> None:
        g = next(x for x in r.iter(ODM + "ItemGroupDef") if x.get("Name") == "AE")
        g.remove(g.findall(ODM + "ItemRef")[3])

    assert "DEF-VAR-MISSING" in _rules(validate_define(_mutate(xml, fn), built.datasets))
    ds = built.datasets["TS"]
    from dataclasses import replace

    smaller = replace(ds, df=ds.df.drop(ds.df.columns[-1]))
    rep = validate_define(xml, {"TS": smaller})
    assert "DEF-VAR-EXTRA" in _rules(rep)
    assert any(i.rule == "DEF-DS-EXTRA" for i in rep.issues)


def test_wrong_length(xml: bytes, built) -> None:  # type: ignore[no-untyped-def]
    def fn(r: etree._Element) -> None:
        for i in r.iter(ODM + "ItemDef"):
            if i.get("OID") == "IT.AE.AETERM":
                i.set("Length", "1")

    assert "DEF-LENGTH" in _rules(validate_define(_mutate(xml, fn), built.datasets))


def test_bad_codelistref_and_others(xml: bytes) -> None:
    def fn(r: etree._Element) -> None:
        next(r.iter(ODM + "CodeListRef")).set("CodeListOID", "CL.NOPE")
        next(r.iter(ODM + "ItemRef")).set("MethodOID", "MT.NOPE")
        g = next(r.iter(ODM + "ItemGroupDef"))
        g.set(DEF + "ArchiveLocationID", "LF.NOPE")
        g.set(DEF + "CommentOID", "COM.NOPE")
        refs = g.findall(ODM + "ItemRef")
        refs[1].set("OrderNumber", refs[0].get("OrderNumber"))  # type: ignore[arg-type]
        for ref in refs:
            ref.set("KeySequence", "1")
        next(r.iter(ODM + "CodeList")).set(DEF + "StandardOID", "STD.9")
        del next(r.iter(ODM + "ItemDef")).attrib["DataType"]

    rules = _rules(validate_define(_mutate(xml, fn)))
    assert {
        "DEF-CLREF",
        "DEF-METHODREF",
        "DEF-LEAFREF",
        "DEF-COMMENTREF",
        "DEF-ORDER",
        "DEF-KEYSEQ",
        "DEF-STDREF",
        "DEF-ATTR",
    } <= rules


def test_root_problems() -> None:
    bad = b'<ODM xmlns="http://www.cdisc.org/ns/odm/v1.3" ODMVersion="1.2"/>'
    rules = _rules(validate_define(bad))
    assert {"DEF-NS", "DEF-CTX", "DEF-ODMVER", "DEF-MDV"} <= rules
    assert "DEF-ROOT" in _rules(validate_define(b"<foo/>"))
    assert "DEF-PARSE" in _rules(validate_define(b"<a>"))


def test_version_check(xml: bytes) -> None:
    bad = _mutate(
        xml, lambda r: next(r.iter(ODM + "MetaDataVersion")).set(DEF + "DefineVersion", "2.0.0")
    )
    assert "DEF-VER" in _rules(validate_define(bad))


def test_xxe_rejected(tmp_path: Path) -> None:
    evil = (
        b'<?xml version="1.0"?><!DOCTYPE d [<!ENTITY x SYSTEM "file:///etc/passwd">]><ODM>&x;</ODM>'
    )
    assert "DEF-XXE" in _rules(validate_define(evil))
    with pytest.raises(UnsafeXmlError):
        render_html(evil)
    p = tmp_path / "evil.xml"
    p.write_bytes(evil)
    assert "DEF-XXE" in _rules(validate_define(p))


def test_xsd_pass(xml: bytes, tmp_path: Path) -> None:
    xsd = tmp_path / "t.xsd"
    xsd.write_text(
        '<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema">'
        '<xs:element name="Other"/></xs:schema>'
    )
    rep = validate_define(xml, None, xsd)
    assert any(i.rule == "DEF-RAN-XSD" for i in rep.issues)
    assert "DEF-XSD" in _rules(rep)
    missing = validate_define(xml, None, tmp_path / "none.xsd")
    assert "DEF-XSD-LOAD" in _rules(missing)


def test_html_render_and_escape(xml: bytes) -> None:
    html = render_html(xml)
    assert "<table" in html and 'lang="en"' in html and "<script" not in html
    assert "http://" not in html.replace("http://www.w3.org", "")
    assert "IT.AE" not in html or "AE" in html
    nasty = _mutate(
        xml,
        lambda r: next(r.iter(ODM + "StudyName")).__setattr__("text", "<script>alert(1)</script>"),
    )
    out = render_html(nasty)
    assert "<script>alert" not in out
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in out
    with pytest.raises(ValueError):
        render_html(b'<ODM xmlns="http://www.cdisc.org/ns/odm/v1.3"/>')


def test_helpers() -> None:
    assert safe_oid("PSK 001") == "PSK_001"
    assert safe_oid("1x").startswith("_")
    assert class_name("Special-Purpose") == "SPECIAL PURPOSE"
    assert "direct from AGE" in op_text(VarSpec(op="direct", src="AGE"))
    assert "separator" in op_text(VarSpec(op="concat", src=["A", "B"], sep="-"))
    assert "value" in op_text(VarSpec(op="constant", value="X"))
    assert "using" in op_text(VarSpec(op="study_day", dtc="AESTDTC"))
    assert "to unit" in op_text(VarSpec(op="unit_convert", unit="g/L", src="X"))
    assert "by" in op_text(VarSpec(op="seq", by=["USUBJID"]))
    assert "in lb" in op_text(VarSpec(op="lookup", **{"from": "lb"}))
    assert "a + b" in op_text(VarSpec(op="expr", value="a + b"))


def test_cli(tmp_path: Path) -> None:
    out = tmp_path / "o"
    res = runner.invoke(
        app,
        [
            "build",
            str(STUDY),
            "--spec",
            str(STUDY / "gold" / "spec.yaml"),
            "--out",
            str(out),
            "--ct-file",
            str(CT_FILE),
            "--json",
        ],
    )
    assert res.exit_code == 0, res.output
    payload = json.loads(res.output)
    assert payload["ok"] and payload["data"]["validation"]["passed"]
    xml_path = out / "define.xml"
    assert xml_path.is_file() and (out / "define.html").is_file()

    ok = runner.invoke(app, ["validate", str(xml_path), "--json"])
    assert ok.exit_code == 0
    assert (out / "define.validation.json").is_file()
    plain = runner.invoke(app, ["validate", str(xml_path)])
    assert plain.exit_code == 0 and "valid" in plain.output

    bad = tmp_path / "bad.xml"
    bad.write_bytes(
        _mutate(
            xml_path.read_bytes(), lambda r: next(r.iter(ODM + "ItemRef")).set("ItemOID", "IT.X.Y")
        )
    )
    res = runner.invoke(app, ["validate", str(bad)])
    assert res.exit_code == 2
    assert "DEF-ITEMREF" in res.output
    assert json.loads(bad.with_suffix(".validation.json").read_text())["passed"] is False
    res = runner.invoke(app, ["validate", str(bad), "--json"])
    assert res.exit_code == 2 and json.loads(res.output)["exit_code"] == 2

    html = tmp_path / "x" / "r.html"
    res = runner.invoke(app, ["render", str(xml_path), "--out", str(html), "--json"])
    assert res.exit_code == 0 and html.is_file()
    res = runner.invoke(app, ["render", str(xml_path)])
    assert res.exit_code == 0 and xml_path.with_suffix(".html").is_file()


def test_cli_errors(tmp_path: Path) -> None:
    res = runner.invoke(app, ["validate", str(tmp_path / "missing.xml"), "--json"])
    assert res.exit_code == 1
    res = runner.invoke(app, ["render", str(tmp_path / "missing.xml")])
    assert res.exit_code == 1
    res = runner.invoke(app, ["build", str(tmp_path), "--json"])
    assert res.exit_code == 1
    unsafe = tmp_path / "u.xml"
    unsafe.write_bytes(b'<!DOCTYPE a [<!ENTITY x "y">]><a>&x;</a>')
    res = runner.invoke(app, ["render", str(unsafe)])
    assert res.exit_code == 1
    ro = tmp_path / "blocker"
    ro.write_text("x")
    good = tmp_path / "g.xml"
    good.write_bytes(
        b'<ODM xmlns="http://www.cdisc.org/ns/odm/v1.3"><Study OID="a"><MetaDataVersion OID="b"'
        b' Name="n"/></Study></ODM>'
    )
    res = runner.invoke(app, ["render", str(good), "--out", str(ro / "sub" / "o.html")])
    assert res.exit_code == 1
