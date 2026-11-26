# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""Builder for ICH E2B(R3) ICSR messages (HL7 v3 MCCI_IN200100UV01 / PORR_IN049016UV).

IMPORTANT: the element structure and identifiers below were written from knowledge of the ICH
E2B(R3) Implementation Guide without access to the published package. Every identifier that
the author is not certain of is marked ``VERIFY`` in a comment. A human must verify the output
against the published ICH E2B(R3) Implementation Guide and the regional (EMA, FDA, PMDA)
technical specifications before any submission. See ``pharmaskills.safety.schema``.

Reaction terms are never coded without a configured MedDRA dictionary: they stay verbatim in
``originalText`` and the ``value`` element carries ``nullFlavor="UNK"`` (documented
convention: nullFlavor UNK plus originalText means "uncoded, verbatim only").
"""

from __future__ import annotations

import re
import uuid

from lxml import etree

from pharmaskills.safety.case import Case, blank
from pharmaskills.safety.meddra import MeddraDictionary

HL7 = "urn:hl7-org:v3"
XSI = "http://www.w3.org/2001/XMLSchema-instance"
NSMAP = {None: HL7, "xsi": XSI}

# ICH OIDs. VERIFY every OID in this block against the E2B(R3) IG (section "OIDs").
OID_ICH_ROOT = "2.16.840.1.113883.3.989.2.1"
OID_MESSAGE_ID = "2.16.840.1.113883.3.989.2.1.3.22"  # VERIFY batch number (N.1.2)
OID_MESSAGE_ID_MSG = "2.16.840.1.113883.3.989.2.1.3.1"  # VERIFY message number / C.1.1
OID_WW_CASE_ID = "2.16.840.1.113883.3.989.2.1.3.2"  # VERIFY worldwide unique case id C.1.8.1
OID_SENDER_ID = "2.16.840.1.113883.3.989.2.1.3.11"  # VERIFY batch sender identifier
OID_RECEIVER_ID = "2.16.840.1.113883.3.989.2.1.3.12"  # VERIFY batch receiver identifier
OID_BATCH_TYPE = "2.16.840.1.113883.3.989.2.1.1.1"  # VERIFY N.1.1 type of messages in batch
OID_ENTITY_TYPE = "2.16.840.1.113883.3.989.2.1.1.3"  # VERIFY relatedInvestigation role codes
OID_DOC_TYPE = "2.16.840.1.113883.3.989.2.1.1.4"  # VERIFY literature reference document code
OID_QUALIFICATION = "2.16.840.1.113883.3.989.2.1.1.6"  # VERIFY C.2.r.4 qualification
OID_OBS_CODE = "2.16.840.1.113883.3.989.2.1.1.19"  # VERIFY ICH observation/organizer codes
OID_OUTCOME = "2.16.840.1.113883.3.989.2.1.1.11"  # VERIFY E.i.7 outcome
OID_DRUG_ROLE = "2.16.840.1.113883.3.989.2.1.1.13"  # VERIFY G.k.1 characterisation of role
OID_MEDDRA = "2.16.840.1.113883.6.163"  # MedDRA code system OID (fairly certain)
OID_HL7_ACT_CODE = "2.16.840.1.113883.5.4"  # HL7 ActCode (PAT_ADV_EVNT)
OID_HL7_INTERACTION = "2.16.840.1.113883.1.6"  # HL7 interactionId root
OID_HL7_TRIGGER = "2.16.840.1.113883.1.18"  # HL7 trigger event code system
OID_ISO_SEX = "1.0.5218"  # ISO 5218 sex
OID_ISO_COUNTRY = "1.0.3166.1.2.2"  # ISO 3166-1 alpha-2
UUID_NS = uuid.UUID("5f0f8f2e-3a4b-4c55-9c43-5a1a0b7e0e11")

# Observation / organizer codes (VERIFY all against the IG).
CODE_REACTION = "29"
CODE_RESULTS_IN_DEATH = "34"
CODE_LIFE_THREATENING = "21"
CODE_HOSPITALISATION = "33"
CODE_DISABLING = "35"
CODE_CONGENITAL = "12"
CODE_OTHER_MEDICALLY_IMPORTANT = "26"
CODE_SERIOUS = "36"  # VERIFY E.i.3.1
CODE_OUTCOME = "27"
CODE_DRUG_ROLE = "20"
CODE_AGE = "3"  # VERIFY D.2.2
CODE_WEIGHT = "7"  # VERIFY D.3
CODE_TESTS_ORGANIZER = "3"  # VERIFY F organizer
CODE_DRUGS_ORGANIZER = "4"  # VERIFY G organizer

SERIOUS_CODES: dict[str, str] = {
    "death": CODE_RESULTS_IN_DEATH,
    "life_threatening": CODE_LIFE_THREATENING,
    "hospitalisation": CODE_HOSPITALISATION,
    "disability": CODE_DISABLING,
    "congenital_anomaly": CODE_CONGENITAL,
    "other_medically_important": CODE_OTHER_MEDICALLY_IMPORTANT,
}
OUTCOME_CODES: dict[str, str] = {
    "unknown": "0",
    "recovered": "1",
    "recovering": "2",
    "not_recovered": "3",
    "recovered_with_sequelae": "4",
    "fatal": "5",
}
ROLE_CODES: dict[str, str] = {"suspect": "1", "concomitant": "2", "interacting": "3"}
SEX_CODES: dict[str, str] = {"male": "1", "female": "2"}
UCUM_AGE: dict[str, str] = {"year": "a", "month": "mo", "week": "wk", "day": "d", "hour": "h"}

_PARTIAL = re.compile(r"^(\d{4})(?:-(\d{2})(?:-(\d{2})(?:T(\d{2}):(\d{2})(?::(\d{2}))?)?)?)?$")


def to_ts(value: str) -> str:
    """Convert an ISO partial date or datetime to an HL7 TS value."""
    m = _PARTIAL.match(value)
    if not m:
        raise ValueError(f"not an ISO partial date or datetime: {value!r}")
    return "".join(g for g in m.groups() if g is not None)


def _q(tag: str) -> str:
    return f"{{{HL7}}}{tag}"


def _el(parent: etree._Element | None, tag: str, **attrs: str) -> etree._Element:
    clean = {k.replace("_xsi_", "{" + XSI + "}"): v for k, v in attrs.items()}
    if parent is None:
        return etree.Element(_q(tag), attrib=clean, nsmap=NSMAP)  # type: ignore[arg-type]
    return etree.SubElement(parent, _q(tag), attrib=clean)


def _xsi_type(el: etree._Element, value: str) -> None:
    el.set(f"{{{XSI}}}type", value)


class _Ids:
    def __init__(self, case_id: str | None) -> None:
        self.base = case_id or "no-case-id"

    def new(self, kind: str, i: int = 0) -> str:
        return str(uuid.uuid5(UUID_NS, f"{self.base}|{kind}|{i}"))


def _obs(
    parent: etree._Element, code: str, ids: _Ids | None = None, key: str = ""
) -> etree._Element:
    wrap = _el(parent, "subjectOf2", typeCode="SBJ")
    obs = _el(wrap, "observation", classCode="OBS", moodCode="EVN")
    if ids is not None:
        _el(obs, "id", root=ids.new(key, 0))
    _el(obs, "code", code=code, codeSystem=OID_OBS_CODE)
    return obs


def _reaction(
    parent: etree._Element,
    ids: _Ids,
    i: int,
    ev_verbatim: str | None,
    onset: str | None,
    end: str | None,
    dictionary: MeddraDictionary | None,
    flags: dict[str, bool],
    outcome: str | None,
) -> str | None:
    """Add one reaction observation. Returns the PT code when coded, else None."""
    obs = _obs(parent, CODE_REACTION)
    obs.insert(0, etree.Element(_q("id"), root=ids.new("reaction", i)))
    if onset or end:
        et = _el(obs, "effectiveTime")
        _xsi_type(et, "IVL_TS")
        if onset:
            _el(et, "low", value=to_ts(onset))
        if end:
            _el(et, "high", value=to_ts(end))
    value = _el(obs, "value")
    _xsi_type(value, "CE")
    coding = dictionary.code_term(ev_verbatim) if dictionary and ev_verbatim else None
    if coding is not None:
        value.set("code", coding.pt_code)
        value.set("codeSystem", OID_MEDDRA)
        # E.i.2.1 would carry the LLT in the IG; PT coding only here. VERIFY level.
        orig = _el(value, "originalText")
        orig.text = ev_verbatim
    else:
        value.set("nullFlavor", "UNK")  # documented convention: uncoded, verbatim only
        orig = _el(value, "originalText")
        orig.text = ev_verbatim or ""
    serious = any(flags.values()) or outcome == "fatal"
    sr = _el(obs, "outboundRelationship2", typeCode="PERT")
    so = _el(sr, "observation", classCode="OBS", moodCode="EVN")
    _el(so, "code", code=CODE_SERIOUS, codeSystem=OID_OBS_CODE)
    sv = _el(so, "value", value="true" if serious else "false")
    _xsi_type(sv, "BL")
    for name, code in SERIOUS_CODES.items():
        if flags.get(name) or (name == "death" and outcome == "fatal"):
            r = _el(obs, "outboundRelationship2", typeCode="PERT")
            o = _el(r, "observation", classCode="OBS", moodCode="EVN")
            _el(o, "code", code=code, codeSystem=OID_OBS_CODE)
            v = _el(o, "value", value="true")
            _xsi_type(v, "BL")
    if outcome:
        r = _el(obs, "outboundRelationship2", typeCode="PERT")
        o = _el(r, "observation", classCode="OBS", moodCode="EVN")
        _el(o, "code", code=CODE_OUTCOME, codeSystem=OID_OBS_CODE)
        v = _el(o, "value", code=OUTCOME_CODES[outcome], codeSystem=OID_OUTCOME)
        _xsi_type(v, "CE")
    return coding.pt_code if coding else None


def build_icsr(
    case: Case,
    message_date: str,
    *,
    sender_id: str = "SENDER-UNSPECIFIED",
    receiver_id: str = "RECEIVER-UNSPECIFIED",
    dictionary: MeddraDictionary | None = None,
) -> bytes:
    """Build an E2B(R3) ICSR. Output is deterministic for a given case and message date."""
    msg_ts = to_ts(message_date)
    ids = _Ids(case.case_id)
    case_ext = case.case_id or ""

    root = _el(None, "MCCI_IN200100UV01", ITSVersion="XML_1.0")
    _el(root, "id", extension=f"BATCH-{case_ext or 'NOCASE'}-{msg_ts}", root=OID_MESSAGE_ID)
    _el(root, "creationTime", value=msg_ts)
    _el(root, "responseModeCode", code="D")
    _el(root, "interactionId", extension="MCCI_IN200100UV01", root=OID_HL7_INTERACTION)
    _el(root, "name", code="1", codeSystem=OID_BATCH_TYPE)  # VERIFY N.1.1
    msg = _el(root, "PORR_IN049016UV")
    _el(msg, "id", extension=f"MSG-{case_ext or 'NOCASE'}-{msg_ts}", root=OID_MESSAGE_ID_MSG)
    _el(msg, "creationTime", value=msg_ts)
    _el(msg, "interactionId", extension="PORR_IN049016UV", root=OID_HL7_INTERACTION)
    _el(msg, "processingCode", code="P")
    _el(msg, "processingModeCode", code="T")
    _el(msg, "acceptAckCode", code="AL")
    for tag, type_code, oid, ext in (
        ("receiver", "RCV", OID_RECEIVER_ID, receiver_id),
        ("sender", "SND", OID_SENDER_ID, sender_id),
    ):
        party = _el(msg, tag, typeCode=type_code)
        dev = _el(party, "device", classCode="DEV", determinerCode="INSTANCE")
        _el(dev, "id", extension=ext, root=oid)

    cap = _el(msg, "controlActProcess", classCode="CACT", moodCode="EVN")
    _el(cap, "code", code="PORR_TE049016UV", codeSystem=OID_HL7_TRIGGER)
    subj = _el(cap, "subject", typeCode="SUBJ")
    inv = _el(subj, "investigationEvent", classCode="INVSTG", moodCode="EVN")

    # C.1.1 sender's (case) safety report unique identifier
    if case_ext:
        _el(inv, "id", extension=case_ext, root=OID_MESSAGE_ID_MSG)
        _el(inv, "id", extension=case_ext, root=OID_WW_CASE_ID)  # C.1.8.1 (VERIFY)
    else:
        _el(inv, "id", nullFlavor="NI", root=OID_MESSAGE_ID_MSG)
        _el(inv, "id", nullFlavor="NI", root=OID_WW_CASE_ID)
    _el(inv, "code", code="PAT_ADV_EVNT", codeSystem=OID_HL7_ACT_CODE)
    # H.1 case narrative
    text = _el(inv, "text")
    if blank(case.narrative):
        text.set("nullFlavor", "NI")
    else:
        text.text = case.narrative
    _el(inv, "statusCode", code="active")
    # C.1.4 date report first received from source
    if case.dates.first_received:
        et = _el(inv, "effectiveTime")
        _el(et, "low", value=to_ts(case.dates.first_received))
    # C.1.5 date of most recent information (receipt date). VERIFY element mapping.
    if case.dates.receipt_date:
        _el(inv, "availabilityTime", value=to_ts(case.dates.receipt_date))
    # C.4.r literature reference
    if case.source.type == "literature" and not blank(case.source.citation):
        ref = _el(inv, "reference", typeCode="REFR")
        doc = _el(ref, "document", classCode="DOC", moodCode="EVN")
        _el(doc, "code", code="1", codeSystem=OID_DOC_TYPE)  # VERIFY
        bib = _el(doc, "bibliographicDesignationText")
        bib.text = case.source.citation
    # C.2.r primary source
    rep = case.reporter
    ps = _el(inv, "outboundRelationship", typeCode="SPRT")
    ri = _el(ps, "relatedInvestigation", classCode="INVSTG", moodCode="EVN")
    _el(ri, "code", code="2", codeSystem=OID_ENTITY_TYPE)  # VERIFY primary source code
    so = _el(ri, "subjectOf2", typeCode="SUBJ")
    cae = _el(so, "controlActEvent", classCode="CACT", moodCode="EVN")
    au = _el(cae, "author", typeCode="AUT")
    ae = _el(au, "assignedEntity", classCode="ASSIGNED")
    if not blank(rep.qualification):
        q = _el(ae, "code", code=rep.qualification or "", codeSystem=OID_QUALIFICATION)
        q.set("displayName", rep.qualification or "")
    person = _el(ae, "assignedPerson", classCode="PSN")
    if not blank(rep.name) or not blank(rep.initials):
        nm = _el(person, "name")
        nm.text = rep.name if not blank(rep.name) else rep.initials
    else:
        _el(person, "name", nullFlavor="NI")
    if not blank(rep.country):
        loc = _el(person, "asLocatedEntity", classCode="LOCE")
        location = _el(loc, "location", classCode="COUNTRY", determinerCode="INSTANCE")
        _el(location, "code", code=rep.country or "", codeSystem=OID_ISO_COUNTRY)
    # C.5 study
    if case.study and not (blank(case.study.name) and blank(case.study.registration_number)):
        sr = _el(inv, "outboundRelationship", typeCode="SPRT")
        sri = _el(sr, "relatedInvestigation", classCode="INVSTG", moodCode="EVN")
        _el(sri, "code", code="1", codeSystem=OID_ENTITY_TYPE)  # VERIFY study code
        ssub = _el(sri, "subjectOf2", typeCode="SUBJ")
        rs = _el(ssub, "researchStudy", classCode="CLNTRL", moodCode="EVN")
        if not blank(case.study.registration_number):
            _el(rs, "id", extension=case.study.registration_number or "", root=OID_ICH_ROOT)
        if not blank(case.study.name):
            title = _el(rs, "title")
            title.text = case.study.name

    # D patient and E reactions, F tests, G drugs
    comp = _el(inv, "component", typeCode="COMP")
    aea = _el(comp, "adverseEventAssessment", classCode="INVSTG", moodCode="EVN")
    s1 = _el(aea, "subject1", typeCode="SBJ")
    role = _el(s1, "primaryRole", classCode="INVSBJ")
    player = _el(role, "player1", classCode="PSN", determinerCode="INSTANCE")
    pat = case.patient
    if not blank(pat.initials):
        nm = _el(player, "name")
        nm.text = pat.initials
    if pat.sex in SEX_CODES:
        _el(
            player,
            "administrativeGenderCode",
            code=SEX_CODES[pat.sex or ""],
            codeSystem=OID_ISO_SEX,
        )
    else:
        _el(player, "administrativeGenderCode", nullFlavor="UNK")
    if pat.year_of_birth is not None:
        _el(player, "birthTime", value=f"{pat.year_of_birth:04d}")
    else:
        _el(player, "birthTime", nullFlavor="UNK")
    if pat.age is not None and pat.age_unit:
        o = _obs(role, CODE_AGE)
        v = _el(o, "value", value=f"{pat.age:g}", unit=UCUM_AGE[pat.age_unit])
        _xsi_type(v, "PQ")
    if pat.weight_kg is not None:
        o = _obs(role, CODE_WEIGHT)
        v = _el(o, "value", value=f"{pat.weight_kg:g}", unit="kg")
        _xsi_type(v, "PQ")

    for i, ev in enumerate(case.events):
        flags = {k: bool(getattr(ev, k)) for k in SERIOUS_CODES}
        _reaction(role, ids, i, ev.verbatim, ev.onset, ev.end, dictionary, flags, ev.outcome)

    if case.tests:
        wrap = _el(role, "subjectOf2", typeCode="SBJ")
        org = _el(wrap, "organizer", classCode="CATEGORY", moodCode="EVN")
        _el(org, "code", code=CODE_TESTS_ORGANIZER, codeSystem=OID_OBS_CODE)
        for i, t in enumerate(case.tests):
            c = _el(org, "component", typeCode="COMP")
            o = _el(c, "observation", classCode="OBS", moodCode="EVN")
            _el(o, "id", root=ids.new("test", i))
            code = _el(o, "code")
            ot = _el(code, "originalText")
            ot.text = t.name
            if t.date:
                _el(o, "effectiveTime", value=to_ts(t.date))
            if t.result is not None:
                v = _el(o, "value", value=t.result)
                _xsi_type(v, "ST" if not t.unit else "PQ")
                if t.unit:
                    v.set("unit", t.unit)

    if case.products:
        wrap = _el(role, "subjectOf2", typeCode="SBJ")
        org = _el(wrap, "organizer", classCode="CATEGORY", moodCode="EVN")
        _el(org, "code", code=CODE_DRUGS_ORGANIZER, codeSystem=OID_OBS_CODE)
        for i, p in enumerate(case.products):
            c = _el(org, "component", typeCode="COMP")
            sa = _el(c, "substanceAdministration", classCode="SBADM", moodCode="EVN")
            _el(sa, "id", root=ids.new("drug", i))
            if p.start or p.stop:
                et = _el(sa, "effectiveTime")
                _xsi_type(et, "IVL_TS")
                if p.start:
                    _el(et, "low", value=to_ts(p.start))
                if p.stop:
                    _el(et, "high", value=to_ts(p.stop))
            if not blank(p.route):
                rc = _el(sa, "routeCode")
                ot = _el(rc, "originalText")
                ot.text = p.route
            if not blank(p.dose):
                dq = _el(sa, "doseQuantity", nullFlavor="UNK")
                ot2 = _el(dq, "originalText")
                ot2.text = p.dose
            cons = _el(sa, "consumable", typeCode="CSM")
            ioc = _el(cons, "instanceOfKind", classCode="INST")
            kop = _el(ioc, "kindOfProduct", classCode="MMAT", determinerCode="KIND")
            nm = _el(kop, "name")
            nm.text = p.name or ""
            if not blank(p.batch):
                lot = _el(
                    ioc, "productInstanceInstance", classCode="INST", determinerCode="INSTANCE"
                )
                _el(lot, "lotNumberText").text = p.batch
            if not blank(p.indication):
                rel = _el(sa, "inboundRelationship", typeCode="RSON")
                io = _el(rel, "observation", classCode="OBS", moodCode="EVN")
                _el(io, "code", code="19", codeSystem=OID_OBS_CODE)  # VERIFY G.k.7
                iv = _el(io, "value", nullFlavor="UNK")
                _xsi_type(iv, "CE")
                _el(iv, "originalText").text = p.indication
        for i, p in enumerate(case.products):
            c = _el(aea, "component", typeCode="COMP")
            ca = _el(c, "causalityAssessment", classCode="OBS", moodCode="EVN")
            _el(ca, "code", code=CODE_DRUG_ROLE, codeSystem=OID_OBS_CODE)
            v = _el(ca, "value", code=ROLE_CODES[p.role], codeSystem=OID_DRUG_ROLE)
            _xsi_type(v, "CE")
            s2 = _el(ca, "subject2", typeCode="SUBJ")
            pur = _el(s2, "productUseReference", classCode="SBADM", moodCode="EVN")
            _el(pur, "id", root=ids.new("drug", i))

    return etree.tostring(root, pretty_print=True, xml_declaration=True, encoding="UTF-8")
