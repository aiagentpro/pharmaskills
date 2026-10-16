# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""Define-XML 2.1 generation from engine datasets, the mapping spec and SDTMIG metadata.

The output is deterministic: the same inputs give byte-identical bytes. The only timestamp is
``study.timestamp``. Datasets are emitted sorted by (parent domain, SUPP flag, name).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from lxml import etree

from pharmaskills._meta import DISPLAY_NAME, VERSION
from pharmaskills.ct.loader import Codelist, CTPackage
from pharmaskills.sdtm.engine import Dataset
from pharmaskills.sdtm.metadata import SdtmigMetadata, VarMeta
from pharmaskills.sdtm.spec import Spec, StudyConfig, VarSpec

ODM_NS = "http://www.cdisc.org/ns/odm/v1.3"
DEF_NS = "http://www.cdisc.org/ns/def/v2.1"
XLINK_NS = "http://www.w3.org/1999/xlink"
XML_NS = "http://www.w3.org/XML/1998/namespace"
NSMAP: dict[Any, str] = {None: ODM_NS, "def": DEF_NS, "xlink": XLINK_NS}

COLLECTED_OPS = frozenset({"direct", "ct_map", "iso8601"})
ASSIGNED_OPS = frozenset({"constant"})
DEFINE_VERSION = "2.1.0"
NUM_LENGTH = 8

_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_DATETIME = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(:\d{2}(\.\d+)?)?$")
_PARTIAL_DATE = re.compile(r"^\d{4}(-\d{2})?$")
_PARTIAL_DATETIME = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}$")
_BAD_OID = re.compile(r"[^A-Za-z0-9_.-]")


def _q(ns: str, tag: str) -> str:
    return f"{{{ns}}}{tag}"


def safe_oid(text: str) -> str:
    """Make a string usable inside an OID (letters, digits, underscore, dot, hyphen)."""
    out = _BAD_OID.sub("_", text)
    return out if out and not out[0].isdigit() else f"_{out}"


def class_name(label: str) -> str:
    """SDTMIG class label to the Define-XML ``def:Class/@Name`` value."""
    return label.replace("-", " ").upper()


def op_text(vs: VarSpec) -> str:
    """Plain-text rendering of a mapping operation (never evaluated)."""
    src = ", ".join(vs.sources())
    parts = [vs.op]
    if src:
        parts.append(f"from {src}")
    if vs.op == "concat" and vs.sep:
        parts.append(f"separator {vs.sep!r}")
    if vs.op == "constant":
        parts.append(f"value {vs.value!r}")
    if vs.op == "expr" and vs.value is not None:
        parts.append(str(vs.value))
    if vs.op in ("study_day", "epoch", "baseline_flag") and vs.dtc:
        parts.append(f"using {vs.dtc}")
    if vs.op == "lookup" and vs.from_:
        parts.append(f"in {vs.from_}")
    if vs.op == "unit_convert" and vs.unit:
        parts.append(f"to unit {vs.unit}")
    if vs.op == "seq" and vs.by:
        parts.append("by " + ", ".join(vs.by))
    return " ".join(parts)


def _date_type(values: list[str]) -> str:
    kinds: set[str] = set()
    for v in values:
        if _DATE.match(v):
            kinds.add("date")
        elif _DATETIME.match(v):
            kinds.add("datetime")
        elif _PARTIAL_DATE.match(v):
            kinds.add("partialDate")
        elif _PARTIAL_DATETIME.match(v):
            kinds.add("partialDatetime")
        else:
            return "text"
    return kinds.pop() if len(kinds) == 1 else "text"


@dataclass
class _Var:
    name: str
    label: str
    datatype: str
    length: int
    numeric: bool
    mandatory: bool
    order: int
    key_seq: int | None
    codelist: str | None
    origin: str  # Collected | Derived | Assigned
    method_oid: str | None
    method_text: str
    source: str = "Sponsor"


@dataclass
class _Ctx:
    ct: CTPackage | None
    ct_oids: dict[str, str] = field(default_factory=dict)  # codelist code -> OID
    used: dict[str, set[str]] = field(default_factory=dict)  # codelist code -> used values
    methods: dict[str, tuple[str, str]] = field(default_factory=dict)  # OID -> (name, text)
    comments: dict[str, str] = field(default_factory=dict)  # OID -> text


def _dataset_vars(ds: Dataset, spec: Spec, metadata: SdtmigMetadata, ctx: _Ctx) -> list[_Var]:
    meta = ds.meta or metadata.domain("SUPPQUAL" if ds.supp else ds.domain)
    dom_spec = spec.domains.get(ds.domain)
    keys = [k for k in (meta.keys if meta else []) if k in ds.df.columns]
    out: list[_Var] = []
    for idx, col in enumerate(ds.df.columns, start=1):
        vm: VarMeta | None = meta.var(col) if meta else None
        vs: VarSpec | None = None
        if dom_spec is not None and not ds.supp:
            vs = dom_spec.variables.get(col)
        numeric = ds.is_numeric(col)
        values = [str(v) for v in ds.df[col].to_list() if v is not None]
        if numeric:
            integer = not ds.df.schema[col].is_float()
            datatype, length = ("integer" if integer else "float"), NUM_LENGTH
        else:
            length = ds.char_length(col)
            datatype = _date_type(values) if col.endswith("DTC") and values else "text"
        codelist: str | None = None
        if ctx.ct is not None and not numeric:
            wanted = (vs.codelist if vs and vs.codelist else None) or (vm.codelist if vm else "")
            cl = ctx.ct.codelist(wanted) if wanted else None
            if cl is not None:
                codelist = cl.code
                ctx.used.setdefault(cl.code, set()).update(values)
        origin, method_oid, method_text, source = "Collected", None, "", "Investigator"
        if ds.supp:
            if col == "QVAL":
                qorigs = {v.qorig for d in spec.domains.values() for v in d.supp}
                origin = "Collected" if not qorigs or qorigs == {"CRF"} else "Derived"
            else:
                origin, source = "Assigned", "Sponsor"
        elif vs is not None:
            if vs.op in ASSIGNED_OPS:
                origin, source = "Assigned", "Sponsor"
            elif vs.op not in COLLECTED_OPS:
                origin, source = "Derived", "Sponsor"
                method_oid = f"MT.{ds.name}.{col}"
                method_text = vs.rationale.strip() or op_text(vs)
                ctx.methods[method_oid] = (f"Algorithm to derive {col}", method_text)
        out.append(
            _Var(
                name=col,
                label=(vm.label if vm else col),
                datatype=datatype,
                length=length,
                numeric=numeric,
                mandatory=bool(vm and vm.core == "Req"),
                order=idx,
                key_seq=(keys.index(col) + 1) if col in keys else None,
                codelist=codelist,
                origin=origin,
                method_oid=method_oid,
                method_text=method_text,
                source=source,
            )
        )
    return out


def _text(parent: etree._Element, tag: str, text: str, ns: str = ODM_NS) -> etree._Element:
    el = etree.SubElement(parent, _q(ns, tag))
    el.text = text
    return el


def _translated(parent: etree._Element, tag: str, text: str) -> etree._Element:
    desc = etree.SubElement(parent, _q(ODM_NS, tag))
    tt = etree.SubElement(desc, _q(ODM_NS, "TranslatedText"))
    tt.set(_q(XML_NS, "lang"), "en")
    tt.text = text
    return desc


def _codelist_element(
    mdv: etree._Element, code: str, cl: Codelist, used: set[str], std_oid: str | None
) -> None:
    el = etree.SubElement(mdv, _q(ODM_NS, "CodeList"))
    el.set("OID", f"CL.{code}")
    el.set("Name", cl.name)
    el.set("DataType", "text")
    if std_oid:
        el.set(_q(DEF_NS, "StandardOID"), std_oid)
    for value in sorted(used):
        term = cl.terms.get(value)
        item = etree.SubElement(el, _q(ODM_NS, "CodeListItem"))
        item.set("CodedValue", value)
        if term is None:
            item.set(_q(DEF_NS, "ExtendedValue"), "Yes")
        _translated(item, "Decode", (term.preferred_term if term else "") or value)
        if term is not None:
            alias = etree.SubElement(item, _q(ODM_NS, "Alias"))
            alias.set("Context", "nci:ExtCodeID")
            alias.set("Name", term.code)
    alias = etree.SubElement(el, _q(ODM_NS, "Alias"))
    alias.set("Context", "nci:ExtCodeID")
    alias.set("Name", code)


def build_define(
    datasets: dict[str, Dataset],
    spec: Spec,
    study: StudyConfig,
    ct: CTPackage | None,
    metadata: SdtmigMetadata,
    ct_version: str = "",
) -> bytes:
    """Build a Define-XML 2.1 document (UTF-8 bytes) for the given datasets."""
    ctx = _Ctx(ct=ct)
    ct_ver = ct_version or (ct.version if ct else "")
    sid = safe_oid(study.studyid)
    ordered = sorted(datasets.values(), key=lambda d: (d.domain, d.supp, d.name))

    root = etree.Element(_q(ODM_NS, "ODM"), nsmap=NSMAP)
    root.set("FileType", "Snapshot")
    root.set("FileOID", f"DEFINE.{sid}")
    root.set("CreationDateTime", study.timestamp)
    root.set("ODMVersion", "1.3.2")
    root.set("Originator", DISPLAY_NAME)
    root.set("SourceSystem", DISPLAY_NAME)
    root.set("SourceSystemVersion", VERSION)
    root.set(_q(DEF_NS, "Context"), "Submission")

    study_el = etree.SubElement(root, _q(ODM_NS, "Study"))
    study_el.set("OID", f"ST.{sid}")
    gv = etree.SubElement(study_el, _q(ODM_NS, "GlobalVariables"))
    _text(gv, "StudyName", study.studyid)
    _text(gv, "StudyDescription", study.title or study.studyid)
    _text(gv, "ProtocolName", study.studyid)

    mdv = etree.SubElement(study_el, _q(ODM_NS, "MetaDataVersion"))
    mdv.set("OID", f"MDV.{sid}.SDTMIG.{metadata.version}")
    mdv.set("Name", f"Study {study.studyid}, Data Definitions")
    mdv.set("Description", f"SDTM tabulation datasets for {study.studyid}")
    mdv.set(_q(DEF_NS, "DefineVersion"), DEFINE_VERSION)

    stds = etree.SubElement(mdv, _q(DEF_NS, "Standards"))
    ig = etree.SubElement(stds, _q(DEF_NS, "Standard"))
    for key, val in (
        ("OID", "STD.1"),
        ("Name", "SDTMIG"),
        ("Type", "IG"),
        ("Status", "Final"),
        ("Version", metadata.version),
    ):
        ig.set(key, val)
    ct_std: str | None = None
    if ct is not None or ct_ver:
        ct_std = "STD.2"
        cs = etree.SubElement(stds, _q(DEF_NS, "Standard"))
        for key, val in (
            ("OID", ct_std),
            ("Name", "CDISC/NCI"),
            ("Type", "CT"),
            ("PublishingSet", "SDTM"),
            ("Status", "Final"),
            ("Version", ct_ver or "unspecified"),
        ):
            cs.set(key, val)

    groups: list[tuple[Dataset, list[_Var]]] = []
    for ds in ordered:
        groups.append((ds, _dataset_vars(ds, spec, metadata, ctx)))

    for ds, vars_ in groups:
        meta = ds.meta or metadata.domain("SUPPQUAL" if ds.supp else ds.domain)
        cls = meta.class_ if meta else "Findings"
        ig_el = etree.SubElement(mdv, _q(ODM_NS, "ItemGroupDef"))
        ig_el.set("OID", f"IG.{ds.name}")
        ig_el.set("Name", ds.name)
        trial = class_name(cls) == "TRIAL DESIGN"
        ig_el.set("Repeating", "No" if trial or ds.name == "DM" else "Yes")
        if trial:
            ig_el.set("IsReferenceData", "Yes")
        ig_el.set("Purpose", "Tabulation")
        ig_el.set("SASDatasetName", ds.name)
        ig_el.set(_q(DEF_NS, "Structure"), meta.structure if meta else "")
        ig_el.set(_q(DEF_NS, "ArchiveLocationID"), f"LF.{ds.name}")
        dom_spec = spec.domains.get(ds.domain)
        if dom_spec is not None and dom_spec.omit and not ds.supp:
            coid = f"COM.{ds.name}.OMIT"
            ig_el.set(_q(DEF_NS, "CommentOID"), coid)
            ctx.comments[coid] = "Expected variables not collected: " + "; ".join(
                f"{k} ({v})" for k, v in sorted(dom_spec.omit.items())
            )
        _translated(ig_el, "Description", ds.label)
        for v in vars_:
            ref = etree.SubElement(ig_el, _q(ODM_NS, "ItemRef"))
            ref.set("ItemOID", f"IT.{ds.name}.{v.name}")
            ref.set("OrderNumber", str(v.order))
            ref.set("Mandatory", "Yes" if v.mandatory else "No")
            if v.key_seq is not None:
                ref.set("KeySequence", str(v.key_seq))
            if v.method_oid:
                ref.set("MethodOID", v.method_oid)
        cl_el = etree.SubElement(ig_el, _q(DEF_NS, "Class"))
        cl_el.set("Name", class_name(cls))
        leaf = etree.SubElement(ig_el, _q(DEF_NS, "leaf"))
        leaf.set("ID", f"LF.{ds.name}")
        leaf.set(_q(XLINK_NS, "href"), f"{ds.name.lower()}.xpt")
        _text(leaf, "title", f"{ds.name.lower()}.xpt", DEF_NS)

    for ds, vars_ in groups:
        for v in vars_:
            item = etree.SubElement(mdv, _q(ODM_NS, "ItemDef"))
            item.set("OID", f"IT.{ds.name}.{v.name}")
            item.set("Name", v.name)
            item.set("DataType", v.datatype)
            item.set("Length", str(v.length))
            item.set("SASFieldName", v.name[:8])
            _translated(item, "Description", v.label)
            if v.codelist:
                ref = etree.SubElement(item, _q(ODM_NS, "CodeListRef"))
                ref.set("CodeListOID", f"CL.{v.codelist}")
                ctx.ct_oids[v.codelist] = f"CL.{v.codelist}"
            org = etree.SubElement(item, _q(DEF_NS, "Origin"))
            org.set("Type", v.origin)
            org.set("Source", v.source)

    if ct is not None:
        for code in sorted(ctx.ct_oids):
            cl = ct.codelist(code)
            if cl is not None:
                _codelist_element(mdv, code, cl, ctx.used.get(code, set()), ct_std)

    for oid in sorted(ctx.methods):
        name, text = ctx.methods[oid]
        m = etree.SubElement(mdv, _q(ODM_NS, "MethodDef"))
        m.set("OID", oid)
        m.set("Name", name)
        m.set("Type", "Computation")
        _translated(m, "Description", text)

    for oid in sorted(ctx.comments):
        c = etree.SubElement(mdv, _q(ODM_NS, "CommentDef"))
        c.set("OID", oid)
        _translated(c, "Description", ctx.comments[oid])

    return etree.tostring(root, xml_declaration=True, encoding="UTF-8", pretty_print=True)
