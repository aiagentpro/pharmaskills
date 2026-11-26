# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""Validation of ICH E2B(R3) ICSR files produced by ``pharmaskills.safety.e2b``.

Which validation ran is always recorded as ``info`` issues on the report:

- ``E2B-RAN-STRUCT``: the structural validator (this module) ran. It checks the elements the
  builder emits: root and message wrappers, required ids and interaction ids, HL7 TS formats,
  code lists (seriousness, outcome, drug role, sex, boolean values), presence of at least one
  reaction, drug role and reaction/drug referential integrity, unique ids, and the uncoded
  convention (nullFlavor plus originalText).
- ``E2B-RAN-XSD`` / ``E2B-SKIP-XSD``: validation against an XSD supplied with ``xsd_path``
  (no network use). The official ICH ICSR schema package is NOT bundled: its redistribution
  terms could not be confirmed here, so supply the XSD from the ICH E2B(R3) package yourself.

Passing the structural validator does NOT prove conformance to the official ICH schema or to
regional business rules. PharmaSkills output does not replace regulatory obligations.
"""

from __future__ import annotations

import re
from pathlib import Path

from lxml import etree

from pharmaskills._meta import VERSION
from pharmaskills.safety.e2b import (
    CODE_REACTION,
    CODE_SERIOUS,
    HL7,
    OID_MEDDRA,
    OID_OBS_CODE,
    OUTCOME_CODES,
    ROLE_CODES,
    SERIOUS_CODES,
)
from pharmaskills.util.xmlsafe import UnsafeXmlError, parse_xml_bytes
from pharmaskills.validators import ValidationIssue, ValidationReport

ENGINE = "pharmaskills-e2b-structural"
NS = {"h": HL7, "xsi": "http://www.w3.org/2001/XMLSchema-instance"}
TS_RE = re.compile(r"^\d{4}(\d{2}(\d{2}(\d{2}(\d{2}(\d{2}(\.\d+)?)?)?)?)?)?([+-]\d{4})?$")
OID_RE = re.compile(r"^[0-2](\.(0|[1-9]\d*))+$")
UUID_RE = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")
SEX_CODES = {"0", "1", "2", "9"}
SERIOUS_VALUE_CODES = set(SERIOUS_CODES.values()) | {CODE_SERIOUS}


def _x(el: etree._Element, path: str) -> list[etree._Element]:
    res = el.xpath(path, namespaces=NS)
    return [r for r in res if isinstance(r, etree._Element)] if isinstance(res, list) else []


class _Checker:
    def __init__(self, target: str) -> None:
        self.report = ValidationReport(ENGINE, VERSION, target)

    def add(self, rule: str, severity: str, message: str) -> None:
        self.report.issues.append(ValidationIssue(rule, severity, message))

    def err(self, rule: str, message: str) -> None:
        self.add(rule, "error", message)


def _xsd_pass(chk: _Checker, doc: etree._Element, xsd_path: Path | str | None) -> None:
    if xsd_path is None:
        chk.add(
            "E2B-SKIP-XSD",
            "info",
            "XSD validation skipped: no xsd_path supplied; official ICH schema is not bundled",
        )
        return
    try:
        parser = etree.XMLParser(no_network=True, load_dtd=False, resolve_entities=False)
        schema = etree.XMLSchema(etree.parse(str(xsd_path), parser))
    except (OSError, etree.XMLSyntaxError, etree.XMLSchemaParseError) as exc:
        chk.err("E2B-XSD-LOAD", f"cannot load XSD {xsd_path}: {exc}")
        return
    chk.add("E2B-RAN-XSD", "info", f"XSD validation ran with {Path(xsd_path).name}")
    schema.validate(doc.getroottree())
    for e in schema.error_log:  # type: ignore[attr-defined]
        chk.err("E2B-XSD", f"line {e.line}: {e.message}")


def validate_e2b(xml: bytes | Path, xsd_path: Path | str | None = None) -> ValidationReport:
    """Validate an E2B(R3) ICSR document structurally and, optionally, against an XSD."""
    target = str(xml) if isinstance(xml, Path) else "<bytes>"
    chk = _Checker(target)
    try:
        data = xml.read_bytes() if isinstance(xml, Path) else xml
        root = parse_xml_bytes(data)
    except UnsafeXmlError as exc:
        chk.err("E2B-XXE", f"unsafe XML rejected: {exc}")
        return chk.report
    except (OSError, etree.XMLSyntaxError) as exc:
        chk.err("E2B-PARSE", f"cannot parse document: {exc}")
        return chk.report

    chk.add("E2B-RAN-STRUCT", "info", "structural validation ran")
    _check_batch(chk, root)
    _check_ts_values(chk, root)
    _xsd_pass(chk, root, xsd_path)
    return chk.report


def _check_batch(chk: _Checker, root: etree._Element) -> None:
    if root.tag != f"{{{HL7}}}MCCI_IN200100UV01":
        chk.err("E2B-ROOT", f"root must be MCCI_IN200100UV01 in {HL7}, found {root.tag}")
        return
    for tag in ("id", "creationTime", "interactionId"):
        if not _x(root, f"h:{tag}"):
            chk.err("E2B-BATCH", f"batch is missing {tag}")
    inter = _x(root, "h:interactionId")
    if inter and inter[0].get("extension") != "MCCI_IN200100UV01":
        chk.err("E2B-BATCH", "batch interactionId extension must be MCCI_IN200100UV01")
    msgs = _x(root, "h:PORR_IN049016UV")
    if not msgs:
        chk.err("E2B-MSG", "no PORR_IN049016UV message in batch")
    all_ids: dict[str, int] = {}
    for el in root.iter(f"{{{HL7}}}id"):
        r = el.get("root")
        if r is None and el.get("nullFlavor") is None:
            chk.err("E2B-ID", "id element has neither root nor nullFlavor")
        elif r is not None and not (OID_RE.match(r) or UUID_RE.match(r)):
            chk.err("E2B-ID", f"id root is neither an OID nor a UUID: {r}")
        if r and UUID_RE.match(r):
            all_ids[r] = all_ids.get(r, 0) + 1
    for r, n in all_ids.items():
        if n > 1 and not _is_reference(root, r, n):
            chk.err("E2B-UNIQ", f"duplicate id {r}")
    for msg in msgs:
        _check_message(chk, msg)


def _is_reference(root: etree._Element, uid: str, n: int) -> bool:
    """A UUID may appear once as a definition plus once per reference."""
    refs = root.xpath(f"count(.//h:productUseReference/h:id[@root='{uid}'])", namespaces=NS)
    return isinstance(refs, float) and n == int(refs) + 1


def _check_message(chk: _Checker, msg: etree._Element) -> None:
    for tag in ("id", "creationTime", "interactionId", "sender", "receiver"):
        if not _x(msg, f"h:{tag}"):
            chk.err("E2B-MSG", f"message is missing {tag}")
    inter = _x(msg, "h:interactionId")
    if inter and inter[0].get("extension") != "PORR_IN049016UV":
        chk.err("E2B-MSG", "message interactionId extension must be PORR_IN049016UV")
    invs = _x(msg, "h:controlActProcess/h:subject/h:investigationEvent")
    if len(invs) != 1:
        chk.err("E2B-C1", f"expected exactly one investigationEvent, found {len(invs)}")
        return
    inv = invs[0]
    ids = _x(inv, "h:id")
    if len(ids) < 2:
        chk.err("E2B-C1", "C.1.1 and C.1.8.1 identifiers are required (two id elements)")
    for i in ids:
        if i.get("nullFlavor") is not None or not i.get("extension"):
            chk.err("E2B-C11", "case identifier is missing (C.1.1 / C.1.8.1)")
    code = _x(inv, "h:code")
    if not code or code[0].get("code") != "PAT_ADV_EVNT":
        chk.err("E2B-C1", "investigationEvent code must be PAT_ADV_EVNT")
    text = _x(inv, "h:text")
    if not text:
        chk.err("E2B-H1", "H.1 case narrative element is missing")
    elif not (text[0].text or "").strip():
        sev = "warning" if text[0].get("nullFlavor") else "error"
        chk.add("E2B-H1", sev, "H.1 case narrative is empty")
    if not _x(inv, "h:outboundRelationship/h:relatedInvestigation[h:code/@code='2']"):
        chk.err("E2B-C2", "C.2 primary source is missing")
    _check_patient(chk, inv)
    _check_reactions(chk, inv)
    _check_drugs(chk, inv)


def _check_patient(chk: _Checker, inv: etree._Element) -> None:
    players = _x(inv, ".//h:primaryRole/h:player1")
    if len(players) != 1:
        chk.err("E2B-D", f"expected one patient (player1), found {len(players)}")
        return
    sex = _x(players[0], "h:administrativeGenderCode")
    if sex and sex[0].get("nullFlavor") is None and sex[0].get("code") not in SEX_CODES:
        chk.err("E2B-D5", f"invalid sex code {sex[0].get('code')!r}")


def _obs_code(el: etree._Element) -> str | None:
    c = _x(el, "h:code")
    return c[0].get("code") if c else None


def _check_reactions(chk: _Checker, inv: etree._Element) -> None:
    reactions = [
        o
        for o in _x(inv, ".//h:primaryRole/h:subjectOf2/h:observation")
        if _obs_code(o) == CODE_REACTION
    ]
    if not reactions:
        chk.err("E2B-E", "at least one reaction/event (E.i) is required")
    for o in reactions:
        vals = _x(o, "h:value")
        if len(vals) != 1:
            chk.err("E2B-E", "reaction must have exactly one value element")
            continue
        v = vals[0]
        orig = _x(v, "h:originalText")
        if v.get("nullFlavor") is not None:
            if not orig or not (orig[0].text or "").strip():
                chk.err("E2B-E-UNCODED", "uncoded reaction (nullFlavor) lacks verbatim text")
        else:
            if v.get("codeSystem") != OID_MEDDRA or not v.get("code"):
                chk.err("E2B-E-CODE", "coded reaction must carry a MedDRA code and codeSystem")
        for rel in _x(o, "h:outboundRelationship2/h:observation"):
            c = _obs_code(rel)
            val = _x(rel, "h:value")
            if c in SERIOUS_VALUE_CODES:
                if not val or val[0].get("value") not in ("true", "false"):
                    chk.err("E2B-E-BL", f"seriousness observation {c} needs boolean value")
            elif c == "27":
                code = val[0].get("code") if val else None
                if code not in OUTCOME_CODES.values():
                    chk.err("E2B-E7", f"invalid outcome code {code!r}")
            else:
                chk.err("E2B-E-CODE", f"unknown reaction sub-observation code {c!r}")
        for rel in _x(o, "h:outboundRelationship2/h:observation/h:code"):
            if rel.get("codeSystem") != OID_OBS_CODE:
                chk.err("E2B-E-CS", "reaction sub-observation has unexpected codeSystem")


def _check_drugs(chk: _Checker, inv: etree._Element) -> None:
    sbadm = {
        i.get("root")
        for i in _x(inv, ".//h:substanceAdministration/h:id")
        if i.get("root") is not None
    }
    if not sbadm:
        chk.err("E2B-G", "at least one drug (G.k) is required")
    roles: list[str | None] = []
    for ca in _x(inv, ".//h:causalityAssessment"):
        v = _x(ca, "h:value")
        role = v[0].get("code") if v else None
        roles.append(role)
        if role not in ROLE_CODES.values():
            chk.err("E2B-G1", f"invalid drug role code {role!r}")
        for ref in _x(ca, "h:subject2/h:productUseReference/h:id"):
            if ref.get("root") not in sbadm:
                chk.err("E2B-REF", f"productUseReference {ref.get('root')} has no drug")
    if sbadm and len(roles) != len(sbadm):
        chk.err("E2B-G1", "every drug needs exactly one role (G.k.1) assessment")
    if sbadm and "1" not in roles:
        chk.add("E2B-G-SUSPECT", "warning", "no suspect drug (role 1) present")
    for sa in _x(inv, ".//h:substanceAdministration"):
        name = _x(sa, "h:consumable/h:instanceOfKind/h:kindOfProduct/h:name")
        if not name or not (name[0].text or "").strip():
            chk.err("E2B-G2", "drug name (G.k.2.2) is missing")


def _check_ts_values(chk: _Checker, root: etree._Element) -> None:
    for tag in ("creationTime", "low", "high", "availabilityTime", "birthTime", "effectiveTime"):
        for el in root.iter(f"{{{HL7}}}{tag}"):
            v = el.get("value")
            if v is None:
                continue
            if not TS_RE.match(v):
                chk.err("E2B-TS", f"{tag} value {v!r} is not an HL7 TS")
            else:
                _check_ts_range(chk, tag, v)


def _check_ts_range(chk: _Checker, tag: str, v: str) -> None:
    digits = re.match(r"\d+", v)
    s = digits.group(0) if digits else ""
    if len(s) >= 6 and not 1 <= int(s[4:6]) <= 12:
        chk.err("E2B-TS", f"{tag} value {v!r} has an invalid month")
    if len(s) >= 8 and not 1 <= int(s[6:8]) <= 31:
        chk.err("E2B-TS", f"{tag} value {v!r} has an invalid day")
    if len(s) >= 10 and int(s[8:10]) > 23:
        chk.err("E2B-TS", f"{tag} value {v!r} has an invalid hour")
