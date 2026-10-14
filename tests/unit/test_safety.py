"""Safety: case model, E2D criteria, E2A seriousness, expectedness, MedDRA hook, E2B(R3)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from lxml import etree
from typer.testing import CliRunner

from pharmaskills.cli import app
from pharmaskills.config import Settings
from pharmaskills.safety import SAFETY_NOTE
from pharmaskills.safety.case import Case
from pharmaskills.safety.criteria import check_minimum_criteria
from pharmaskills.safety.e2b import OID_MEDDRA, build_icsr, to_ts
from pharmaskills.safety.expectedness import (
    CANNOT_DETERMINE,
    LISTED,
    NOT_LISTED,
    UNKNOWN_NO_LABEL,
    assess_expectedness,
    normalise,
    parse_label_text,
)
from pharmaskills.safety.meddra import MeddraError, load_configured, load_meddra
from pharmaskills.safety.schema import validate_e2b
from pharmaskills.safety.seriousness import assess_seriousness

runner = CliRunner()
DATE = "2025-03-10T12:00:00"
NS = {"h": "urn:hl7-org:v3"}


def good_case(**over: Any) -> dict[str, Any]:
    data: dict[str, Any] = {
        "case_id": "SYN-0001",
        "reporter": {"name": "Synthetic Reporter", "qualification": "physician", "country": "GB"},
        "patient": {
            "initials": "AB",
            "age": 54,
            "age_unit": "year",
            "sex": "female",
            "weight_kg": 70.5,
            "year_of_birth": 1971,
        },
        "products": [
            {
                "name": "Examplamab",
                "role": "suspect",
                "dose": "10 mg",
                "route": "oral",
                "start": "2025-01-01",
                "stop": "2025-02-01",
                "indication": "test indication",
                "batch": "B123",
            },
            {"name": "Otherdrug", "role": "concomitant"},
        ],
        "events": [
            {
                "verbatim": "Severe headache",
                "onset": "2025-02-02",
                "outcome": "recovered",
                "hospitalisation": True,
            },
            {"verbatim": "Zorblax syndrome", "onset": "2025-02-03"},
        ],
        "tests": [{"name": "ALT", "date": "2025-02-04", "result": "55", "unit": "U/L"}],
        "narrative": "The patient was hospitalised after a headache. No death occurred.",
        "source": {"type": "literature", "citation": "Doe J. Synth J. 2025;1:1."},
        "dates": {"receipt_date": "2025-03-01", "first_received": "2025-02-20"},
        "study": {"name": "SYN-STUDY", "registration_number": "NCT00000000"},
    }
    data.update(over)
    return data


def case_of(**over: Any) -> Case:
    return Case.model_validate(good_case(**over))


def write_case(tmp_path: Path, **over: Any) -> Path:
    p = tmp_path / "case.json"
    p.write_text(json.dumps(good_case(**over)))
    return p


def errors_of(doc: str | bytes) -> set[str]:
    data = doc.encode() if isinstance(doc, str) else doc
    return {i.rule for i in validate_e2b(data).issues if i.severity == "error"}


@pytest.fixture
def meddra_dir(tmp_path: Path) -> Path:
    d = tmp_path / "dict"
    d.mkdir()
    (d / "llt.asc").write_text(
        "90000001$Invented Ache$80000001$$$$$$$$$$$\n"
        "90000002$invented ache lower$80000001$$$$$$$$$$$\n"
        "90000003$Fake Rash$80000002$$$$$$$$$$$\n"
    )
    (d / "pt.asc").write_text(
        "80000001$Invented ache pt$$70000001$$$$$$$$$$\n80000002$Fake rash pt$$70000001$$$$$$$$$$\n"
    )
    (d / "mdhier.asc").write_text(
        "80000001$1$2$70000001$Invented ache pt$h$hg$Invented SOC$ISOC$$70000001$Y$\n"
        "80000002$1$2$70000002$Fake rash pt$h$hg$Other SOC$OSOC$$70000001$N$\n"
    )
    (d / "hlt_pt.asc").write_text("1$80000001$\n1$80000002$\n")
    return d


# ------------------------------------------------------------- case model
def test_case_model_rejects_bad_date_and_unknown_field() -> None:
    with pytest.raises(ValueError):
        Case.model_validate({"dates": {"receipt_date": "03/01/2025"}})
    with pytest.raises(ValueError):
        Case.model_validate({"bogus": 1})
    assert Case.model_validate({"dates": {"receipt_date": ""}}).dates.receipt_date is None


# ------------------------------------------------------------- criteria
def test_valid_case() -> None:
    r = check_minimum_criteria(case_of())
    assert r.valid and r.missing == []
    assert r.to_dict()["valid"] is True


def test_missing_reporter_is_not_valid_case() -> None:
    r = check_minimum_criteria(case_of(reporter={}))
    assert not r.valid
    assert r.missing == ["identifiable reporter"]
    assert "not valid case" in r.message
    assert "not valid case" in r.criteria[0].reason


def test_all_criteria_missing() -> None:
    assert len(check_minimum_criteria(Case()).missing) == 4
    r2 = check_minimum_criteria(
        case_of(products=[{"name": "Conc", "role": "concomitant"}], events=[{"verbatim": "  "}])
    )
    assert "suspect product" in r2.missing and "adverse event" in r2.missing


# ------------------------------------------------------------- seriousness
def test_death_marks_case_serious() -> None:
    r = assess_seriousness(case_of(events=[{"verbatim": "Cardiac event", "death": True}]))
    assert r.serious and "death" in r.case_criteria
    assert r.events[0].criteria == ["death"]
    assert r.regulatory_clock_hint["label"] == "hint"
    assert "7 calendar days" in r.regulatory_clock_hint["timeline"]
    assert "does not replace" in r.to_dict()["note"]


def test_fatal_outcome_is_death() -> None:
    r = assess_seriousness(case_of(events=[{"verbatim": "Stroke", "outcome": "fatal"}]))
    assert r.events[0].criteria == ["death"]


def test_narrative_keyword_evidence_and_negation() -> None:
    r = assess_seriousness(
        case_of(
            events=[{"verbatim": "Rash"}],
            narrative="The patient had a Rash and was hospitalized for two days. "
            "There was no life-threatening reaction.",
        )
    )
    ev = r.events[0]
    assert ev.criteria == ["hospitalisation"]
    assert any("hospitalized" in e.snippet for e in ev.evidence)
    assert "life_threatening" not in r.case_criteria
    assert r.regulatory_clock_hint["timeline"].startswith("15 calendar days")


def test_nonserious_case_and_event_text_keywords() -> None:
    r = assess_seriousness(case_of(events=[{"verbatim": "Mild nausea"}], narrative=None))
    assert not r.serious and r.case_criteria == []
    assert "no expedited clock" in r.regulatory_clock_hint["timeline"]
    r2 = assess_seriousness(case_of(events=[{"verbatim": "congenital malformation"}]))
    assert r2.events[0].criteria == ["congenital_anomaly"]
    assert r2.events[0].evidence[0].source == "event-text"


def test_case_level_narrative_only() -> None:
    r = assess_seriousness(case_of(events=[{"verbatim": "Xyz"}], narrative="Patient died."))
    assert r.serious and r.events[0].criteria == []
    assert r.narrative_evidence[0].criterion == "death"


# ------------------------------------------------------------- expectedness
def test_normalise() -> None:
    assert normalise("Headaches!") == "headache"
    assert normalise("Tummy ache") == "abdominal pain"
    assert normalise("Diarrhea") == "diarrhoea"
    assert normalise("Allergies") == "allergy"
    assert normalise("hives") == "urticaria"


def test_label_text_parsing() -> None:
    assert parse_label_text("- Nausea\n* Headache; rash, dizziness\n\n") == [
        "Nausea",
        "Headache",
        "rash",
        "dizziness",
    ]


def test_expectedness_classes() -> None:
    case = case_of(
        events=[
            {"verbatim": "headaches"},
            {"verbatim": "Severe nausea"},
            {"verbatim": "pain"},
            {"verbatim": "Zorblax"},
            {"verbatim": ""},
        ]
    )
    r = assess_expectedness(case, "Headache\nNausea\nAbdominal pain")
    assert [e.status for e in r.events] == [
        LISTED,
        LISTED,
        CANNOT_DETERMINE,
        NOT_LISTED,
        CANNOT_DETERMINE,
    ]
    assert "exact normalised match" in r.events[0].evidence
    assert "contains" in r.events[1].evidence
    assert r.listed_reaction_count == 3


def test_expectedness_without_label() -> None:
    r = assess_expectedness(case_of())
    assert not r.label_supplied
    assert {e.status for e in r.events} == {UNKNOWN_NO_LABEL}


def test_expectedness_case_inputs_and_empty_label() -> None:
    c = case_of(expectedness={"listed_reactions": ["Headache"]}, events=[{"verbatim": "headache"}])
    assert assess_expectedness(c).events[0].status == LISTED
    c2 = case_of(expectedness={"label_text": "  ;; "}, events=[{"verbatim": "headache"}])
    assert assess_expectedness(c2).events[0].status == CANNOT_DETERMINE
    c3 = case_of(events=[{"verbatim": "headache"}])
    assert assess_expectedness(c3, listed_reactions=[" "]).events[0].status == UNKNOWN_NO_LABEL


# ------------------------------------------------------------- MedDRA hook
def test_meddra_hook_with_synthetic_dictionary(meddra_dir: Path) -> None:
    d = load_meddra(meddra_dir)
    c = d.code_term("Invented Ache")
    assert c is not None
    assert (c.llt_code, c.pt_code, c.pt_name, c.match) == (
        "90000001",
        "80000001",
        "Invented ache pt",
        "exact",
    )
    assert c.soc_name == "Invented SOC"
    ci = d.code_term("INVENTED ACHE")
    assert ci is not None and ci.match == "case-insensitive" and ci.llt_code == "90000001"
    assert d.code_term("nothing like it") is None
    assert d.code_term("   ") is None
    assert d.hlt_pt_links == 2
    assert d.code_term("Fake Rash") is not None


def test_meddra_orphan_llt_not_coded(tmp_path: Path) -> None:
    (tmp_path / "llt.asc").write_text("1$Orphan term$999$\n")
    (tmp_path / "pt.asc").write_text("5$Other$$6$\n")
    assert load_meddra(tmp_path).code_term("Orphan term") is None


def test_meddra_errors_and_unconfigured(tmp_path: Path) -> None:
    with pytest.raises(MeddraError):
        load_meddra(tmp_path)
    assert load_configured(Settings()) is None
    s = Settings()
    s.dictionaries.meddra_path = str(tmp_path)
    with pytest.raises(MeddraError):
        load_configured(s)


# ------------------------------------------------------------- E2B build and validate
def test_to_ts() -> None:
    assert to_ts("2025-03-04") == "20250304"
    assert to_ts("2025-03") == "202503"
    assert to_ts("2025") == "2025"
    assert to_ts("2025-03-04T12:30:05") == "20250304123005"
    assert to_ts("2025-03-04T12:30") == "202503041230"
    with pytest.raises(ValueError):
        to_ts("4 March")


def test_built_xml_passes_validator_and_is_deterministic() -> None:
    a = build_icsr(case_of(), DATE)
    b = build_icsr(case_of(), DATE)
    assert a == b
    rep = validate_e2b(a)
    assert rep.passed, rep.issues
    assert {"E2B-RAN-STRUCT", "E2B-SKIP-XSD"} <= {i.rule for i in rep.issues}
    root = etree.fromstring(a)
    assert root.tag == "{urn:hl7-org:v3}MCCI_IN200100UV01"
    assert root.find("{urn:hl7-org:v3}creationTime").get("value") == "20250310120000"
    assert b"PORR_IN049016UV" in a


def test_message_date_changes_output() -> None:
    assert build_icsr(case_of(), DATE) != build_icsr(case_of(), "2025-03-11")


def test_no_meddra_codes_without_dictionary() -> None:
    xml = build_icsr(case_of(), DATE)
    assert OID_MEDDRA.encode() not in xml
    vals = etree.fromstring(xml).xpath("//h:observation[h:code/@code='29']/h:value", namespaces=NS)
    assert len(vals) == 2
    assert all(v.get("nullFlavor") == "UNK" and v.get("code") is None for v in vals)
    assert vals[0].find("{urn:hl7-org:v3}originalText").text == "Severe headache"


def test_meddra_coding_when_dictionary_given(meddra_dir: Path) -> None:
    d = load_meddra(meddra_dir)
    case = case_of(events=[{"verbatim": "Invented Ache"}, {"verbatim": "Other"}])
    xml = build_icsr(case, DATE, dictionary=d)
    vals = etree.fromstring(xml).xpath("//h:observation[h:code/@code='29']/h:value", namespaces=NS)
    assert vals[0].get("code") == "80000001" and vals[0].get("codeSystem") == OID_MEDDRA
    assert vals[1].get("nullFlavor") == "UNK"
    assert validate_e2b(xml).passed


def test_minimal_case_builds_but_fails_validation() -> None:
    rules = errors_of(build_icsr(Case(), DATE))
    assert {"E2B-C11", "E2B-E", "E2B-G"} <= rules


def _swap(xml: str, old: str, new: str) -> str:
    assert old in xml
    return xml.replace(old, new, 1)


def test_validator_structural_mutations() -> None:
    xml = build_icsr(case_of(), DATE).decode()
    ts = 'value="20250310120000"'
    assert "E2B-TS" in errors_of(_swap(xml, ts, 'value="2025-03-10"'))
    assert "E2B-TS" in errors_of(_swap(xml, ts, 'value="20251310"'))
    assert "E2B-TS" in errors_of(_swap(xml, ts, 'value="20250340"'))
    assert "E2B-TS" in errors_of(_swap(xml, ts, 'value="2025031099"'))
    assert "E2B-ROOT" in errors_of(xml.replace("MCCI_IN200100UV01", "OTHER"))
    outcome = 'code="1" codeSystem="2.16.840.1.113883.3.989.2.1.1.11"'
    assert "E2B-E7" in errors_of(_swap(xml, outcome, outcome.replace('"1"', '"9"', 1)))
    role = 'code="1" codeSystem="2.16.840.1.113883.3.989.2.1.1.13"'
    assert "E2B-G1" in errors_of(_swap(xml, role, role.replace('"1"', '"7"', 1)))
    sex = 'code="2" codeSystem="1.0.5218"'
    assert "E2B-D5" in errors_of(_swap(xml, sex, sex.replace('"2"', '"7"', 1)))
    assert "E2B-MSG" in errors_of(
        xml.replace("<sender", "<senderX").replace("</sender>", "</senderX>")
    )
    assert "E2B-REF" in errors_of(_break_reference(xml))
    assert "E2B-UNIQ" in errors_of(_dup_id(xml))
    assert "E2B-ID" in errors_of(_swap(xml, '<id root="', '<id root="not-an-oid'))


def _break_reference(xml: str) -> str:
    i = xml.index("<productUseReference")
    j = xml.index('root="', i) + 6
    return xml[:j] + "00000000-0000-0000-0000-000000000000" + xml[j + 36 :]


def _dup_id(xml: str) -> str:
    root = etree.fromstring(xml.encode())
    ids = root.xpath("//h:observation/h:id", namespaces=NS)
    ids[1].set("root", ids[0].get("root"))
    return etree.tostring(root).decode()


@pytest.mark.parametrize(
    "xp",
    [
        "//h:investigationEvent/h:text",
        "//h:investigationEvent/h:outboundRelationship",
        "//h:primaryRole/h:player1",
        "//h:kindOfProduct/h:name",
        "//h:causalityAssessment",
        "//h:substanceAdministration",
    ],
)
def test_validator_missing_pieces(xp: str) -> None:
    root = etree.fromstring(build_icsr(case_of(), DATE))
    node = root.xpath(xp, namespaces=NS)[0]
    if xp.endswith("name"):
        node.text = ""
    else:
        node.getparent().remove(node)
    assert not validate_e2b(etree.tostring(root)).passed


def test_validator_uncoded_without_verbatim_and_empty_narrative() -> None:
    root = etree.fromstring(build_icsr(case_of(), DATE))
    o = root.xpath("//h:value[@nullFlavor='UNK']/h:originalText", namespaces=NS)[0]
    o.text = ""
    assert "E2B-E-UNCODED" in errors_of(etree.tostring(root))
    rep = validate_e2b(build_icsr(case_of(narrative=None), DATE))
    assert rep.passed
    assert any(i.rule == "E2B-H1" and i.severity == "warning" for i in rep.issues)
    root2 = etree.fromstring(build_icsr(case_of(narrative="x"), DATE))
    root2.xpath("//h:investigationEvent/h:text", namespaces=NS)[0].text = "  "
    assert "E2B-H1" in errors_of(etree.tostring(root2))


def test_validator_coded_reaction_requires_meddra_codesystem() -> None:
    root = etree.fromstring(build_icsr(case_of(), DATE))
    v = root.xpath("//h:value[@nullFlavor='UNK']", namespaces=NS)[0]
    del v.attrib["nullFlavor"]
    v.set("code", "1")
    assert "E2B-E-CODE" in errors_of(etree.tostring(root))


def test_validator_other_batch_checks() -> None:
    xml = build_icsr(case_of(), DATE).decode()
    bad = _swap(xml, 'extension="MCCI_IN200100UV01"', 'extension="WRONG"')
    assert "E2B-BATCH" in errors_of(bad)
    assert "E2B-MSG" in errors_of(xml.replace('extension="PORR_IN049016UV"', 'extension="NOPE"'))
    root = etree.fromstring(xml.encode())
    for el in root.xpath("//h:PORR_IN049016UV", namespaces=NS):
        el.getparent().remove(el)
    assert "E2B-MSG" in errors_of(etree.tostring(root))


def test_validator_seriousness_value_and_unknown_code() -> None:
    xml = build_icsr(case_of(), DATE).decode()
    bad = _swap(xml, '<value value="true" xsi:type="BL"/>', '<value value="yes" xsi:type="BL"/>')
    assert "E2B-E-BL" in errors_of(bad)
    assert "E2B-E-CODE" in errors_of(_swap(xml, '<code code="36"', '<code code="99"'))


def test_no_suspect_warning() -> None:
    c = case_of(products=[{"name": "Conc", "role": "concomitant"}])
    rep = validate_e2b(build_icsr(c, DATE))
    assert rep.passed
    assert any(i.rule == "E2B-G-SUSPECT" for i in rep.issues)


# ------------------------------------------------------------- adversarial XML
XXE = (
    b'<?xml version="1.0"?><!DOCTYPE r [<!ENTITY x SYSTEM "file:///etc/passwd">]>'
    b'<MCCI_IN200100UV01 xmlns="urn:hl7-org:v3">&x;</MCCI_IN200100UV01>'
)


@pytest.mark.parametrize(
    "payload",
    [
        XXE,
        b'<!DOCTYPE r [<!ENTITY a "aaa">]><r>&a;</r>',
        b'<?xml version="1.0"?><!DOCTYPE r SYSTEM "http://127.0.0.1/x.dtd"><r/><!ENTITY y "z">',
    ],
)
def test_xxe_rejected(payload: bytes) -> None:
    rep = validate_e2b(payload)
    assert not rep.passed
    assert rep.issues[0].rule == "E2B-XXE"


def test_malformed_and_file_input(tmp_path: Path) -> None:
    assert [i.rule for i in validate_e2b(b"<a><b></a>").issues] == ["E2B-PARSE"]
    assert validate_e2b(b"").issues[0].rule == "E2B-PARSE"
    assert validate_e2b(tmp_path / "missing.xml").issues[0].rule == "E2B-PARSE"
    p = tmp_path / "ok.xml"
    p.write_bytes(build_icsr(case_of(), DATE))
    assert validate_e2b(p).passed


def test_xsd_pass(tmp_path: Path) -> None:
    xsd = tmp_path / "s.xsd"
    xsd.write_text(
        '<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema">'
        '<xs:element name="MCCI_IN200100UV01"/></xs:schema>'
    )
    xml = build_icsr(case_of(), DATE)
    rep = validate_e2b(xml, xsd)
    assert any(i.rule == "E2B-RAN-XSD" for i in rep.issues)
    assert any(i.rule == "E2B-XSD" for i in rep.issues)  # wrong namespace for the toy schema
    assert not rep.passed
    rep2 = validate_e2b(xml, tmp_path / "nope.xsd")
    assert any(i.rule == "E2B-XSD-LOAD" for i in rep2.issues)


# ------------------------------------------------------------- CLI
def test_cli_minimum_criteria(tmp_path: Path) -> None:
    ok = runner.invoke(app, ["safety", "minimum-criteria", str(write_case(tmp_path))])
    assert ok.exit_code == 0, ok.output
    assert "valid case" in ok.output and "does not replace" in ok.output
    assert (tmp_path / "case.minimum-criteria.json").is_file()
    bad_path = tmp_path / "bad.json"
    bad_path.write_text(json.dumps(good_case(reporter={})))
    out = tmp_path / "r.json"
    bad = runner.invoke(app, ["safety", "minimum-criteria", str(bad_path), "--out", str(out)])
    assert bad.exit_code == 2
    assert "not valid case" in bad.output
    assert json.loads(out.read_text())["valid"] is False
    js = runner.invoke(
        app, ["safety", "minimum-criteria", str(bad_path), "--json", "--out", str(out)]
    )
    assert js.exit_code == 2
    assert json.loads(js.output)["data"]["missing"] == ["identifiable reporter"]


def test_cli_stdout_has_no_case_content(tmp_path: Path) -> None:
    res = runner.invoke(app, ["safety", "seriousness", str(write_case(tmp_path))])
    assert res.exit_code == 0, res.output
    assert "headache" not in res.output.lower()
    assert "case serious: True" in res.output
    assert "hint only" in res.output


def test_cli_seriousness_json(tmp_path: Path) -> None:
    res = runner.invoke(
        app,
        [
            "safety",
            "seriousness",
            str(write_case(tmp_path)),
            "--json",
            "--out",
            str(tmp_path / "s.json"),
        ],
    )
    data = json.loads(res.output)
    assert data["ok"] and data["data"]["serious"] is True
    assert "hospitalisation" in data["data"]["case_criteria"]


def test_cli_expectedness(tmp_path: Path) -> None:
    case = str(write_case(tmp_path))

    def run(*extra: str) -> Any:
        return runner.invoke(app, ["safety", "expectedness", case, *extra])

    nolabel = run("--json")
    assert nolabel.exit_code == 0 and UNKNOWN_NO_LABEL in nolabel.output
    label = tmp_path / "label.txt"
    label.write_text("Headache\nNausea")
    r = run("--label", str(label))
    assert r.exit_code == 0 and "listed: 1" in r.output and "not_listed: 1" in r.output
    jl = tmp_path / "label.json"
    jl.write_text('["Headache"]')
    r2 = run("--label", str(jl), "--json")
    assert r2.exit_code == 0 and '"listed_reaction_count": 1' in r2.output
    jl.write_text('{"a": 1}')
    assert run("--label", str(jl)).exit_code == 1
    jl.write_text("{broken")
    assert run("--label", str(jl)).exit_code == 1
    assert run("--label", str(tmp_path / "missing.txt")).exit_code == 1


def test_cli_runtime_errors(tmp_path: Path) -> None:
    assert runner.invoke(app, ["safety", "seriousness", str(tmp_path / "n.json")]).exit_code == 1
    broken = tmp_path / "b.json"
    broken.write_text("{nope")
    assert runner.invoke(app, ["safety", "minimum-criteria", str(broken)]).exit_code == 1
    wrong = tmp_path / "w.json"
    wrong.write_text(json.dumps({"events": [{"onset": "yesterday"}]}))
    r = runner.invoke(app, ["safety", "minimum-criteria", str(wrong), "--json"])
    assert r.exit_code == 1 and json.loads(r.output)["ok"] is False


def test_cli_build_and_validate_roundtrip(tmp_path: Path) -> None:
    case = str(write_case(tmp_path))
    out = tmp_path / "icsr.xml"
    args = ["safety", "build-e2b", case, "--out", str(out), "--message-date", DATE]
    b = runner.invoke(app, args)
    assert b.exit_code == 0, b.output
    first = out.read_bytes()
    assert (tmp_path / "icsr.xml.report.json").is_file()
    assert runner.invoke(app, [*args, "--json"]).exit_code == 0
    assert out.read_bytes() == first
    v = runner.invoke(app, ["safety", "validate-e2b", str(out)])
    assert v.exit_code == 0 and "E2B-RAN-STRUCT" in v.output
    vj = runner.invoke(app, ["safety", "validate-e2b", str(out), "--json"])
    assert json.loads(vj.output)["data"]["passed"] is True


def test_cli_validate_corrupted_exit_2(tmp_path: Path) -> None:
    bad = tmp_path / "bad.xml"
    bad.write_text("<MCCI_IN200100UV01 xmlns='urn:hl7-org:v3'><oops></MCCI_IN200100UV01>")
    r = runner.invoke(app, ["safety", "validate-e2b", str(bad)])
    assert r.exit_code == 2
    assert (tmp_path / "bad.validation.json").is_file()
    xxe = tmp_path / "xxe.xml"
    xxe.write_bytes(XXE)
    assert runner.invoke(app, ["safety", "validate-e2b", str(xxe), "--json"]).exit_code == 2
    assert runner.invoke(app, ["safety", "validate-e2b", str(tmp_path / "no.xml")]).exit_code == 1


def test_cli_build_invalid_case_exit_2(tmp_path: Path) -> None:
    case = write_case(tmp_path, reporter={})
    out = tmp_path / "i.xml"
    r = runner.invoke(
        app, ["safety", "build-e2b", str(case), "--out", str(out), "--message-date", DATE]
    )
    assert r.exit_code == 2
    assert "not valid case" in r.output


def test_cli_build_bad_message_date(tmp_path: Path) -> None:
    case = write_case(tmp_path)
    r = runner.invoke(
        app,
        [
            "safety",
            "build-e2b",
            str(case),
            "--out",
            str(tmp_path / "x.xml"),
            "--message-date",
            "not a date",
        ],
    )
    assert r.exit_code == 1


def test_cli_build_with_configured_meddra(
    tmp_path: Path, meddra_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("PHARMASKILLS_MEDDRA_PATH", str(meddra_dir))
    case = write_case(tmp_path, events=[{"verbatim": "Invented Ache"}])
    out = tmp_path / "m.xml"
    args = ["safety", "build-e2b", str(case), "--out", str(out), "--message-date", DATE]
    r = runner.invoke(app, args)
    assert r.exit_code == 0, r.output
    assert OID_MEDDRA.encode() in out.read_bytes()
    monkeypatch.setenv("PHARMASKILLS_MEDDRA_PATH", str(tmp_path / "missing"))
    assert runner.invoke(app, args).exit_code == 1


def test_safety_note_constant() -> None:
    assert "15-day" in SAFETY_NOTE and "does not replace" in SAFETY_NOTE
