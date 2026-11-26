# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""Structural validation of Define-XML 2.1 files.

Checks run (engine ``pharmaskills-define-structural``): root element and namespaces, required
attributes, OID uniqueness, resolution of ItemRef, CodeListRef, MethodOID, CommentOID,
ArchiveLocationID and StandardOID references, unique KeySequence and OrderNumber per
ItemGroupDef, and, when datasets are supplied, presence of every dataset and variable with
matching names and lengths.

XSD validation: the official CDISC Define-XML 2.1 schema is distributed by CDISC under terms
that do not allow vendoring it here, so it is not bundled. Supply it with ``xsd_path`` to run
an additional ``lxml.etree.XMLSchema`` pass (no network access is used). The report always
records which passes ran as ``info`` issues (rules ``DEF-RAN-STRUCT`` and ``DEF-RAN-XSD`` or
``DEF-SKIP-XSD``).
"""

from __future__ import annotations

from collections import Counter
from pathlib import Path

from lxml import etree

from pharmaskills._meta import VERSION
from pharmaskills.sdtm.engine import Dataset
from pharmaskills.util.xmlsafe import UnsafeXmlError, parse_xml_bytes
from pharmaskills.validators import ValidationIssue, ValidationReport

ENGINE = "pharmaskills-define-structural"
ODM_NS = "http://www.cdisc.org/ns/odm/v1.3"
DEF_NS = "http://www.cdisc.org/ns/def/v2.1"
NUM_LENGTH = 8

REQUIRED_ATTRS: dict[str, tuple[str, ...]] = {
    "ODM": ("FileType", "FileOID", "CreationDateTime", "ODMVersion"),
    "Study": ("OID",),
    "MetaDataVersion": ("OID", "Name"),
    "ItemGroupDef": ("OID", "Name", "Repeating", "Purpose"),
    "ItemRef": ("ItemOID", "Mandatory"),
    "ItemDef": ("OID", "Name", "DataType"),
    "CodeList": ("OID", "Name", "DataType"),
    "CodeListItem": ("CodedValue",),
    "MethodDef": ("OID", "Name", "Type"),
    "CommentDef": ("OID",),
}


def _q(tag: str, ns: str = ODM_NS) -> str:
    return f"{{{ns}}}{tag}"


class _Checker:
    def __init__(self, target: str) -> None:
        self.report = ValidationReport(ENGINE, VERSION, target)

    def add(
        self,
        rule: str,
        severity: str,
        message: str,
        domain: str = "",
        variable: str = "",
    ) -> None:
        self.report.issues.append(ValidationIssue(rule, severity, message, domain, variable))


def _xsd_pass(chk: _Checker, doc: etree._Element, xsd_path: Path | str | None) -> None:
    if xsd_path is None:
        chk.add("DEF-SKIP-XSD", "info", "XSD validation skipped: no xsd_path supplied")
        return
    try:
        parser = etree.XMLParser(no_network=True, load_dtd=False, resolve_entities=False)
        schema = etree.XMLSchema(etree.parse(str(xsd_path), parser))
    except (OSError, etree.XMLSyntaxError, etree.XMLSchemaParseError) as exc:
        chk.add("DEF-XSD-LOAD", "error", f"cannot load XSD {xsd_path}: {exc}")
        return
    chk.add("DEF-RAN-XSD", "info", f"XSD validation ran with {Path(xsd_path).name}")
    schema.validate(doc.getroottree())
    for err in schema.error_log:  # type: ignore[attr-defined]
        chk.add("DEF-XSD", "error", f"line {err.line}: {err.message}")


def validate_define(
    xml: bytes | Path,
    datasets: dict[str, Dataset] | None = None,
    xsd_path: Path | str | None = None,
) -> ValidationReport:
    """Validate a Define-XML 2.1 document; optionally compare it with built datasets."""
    target = str(xml) if isinstance(xml, Path) else "<bytes>"
    chk = _Checker(target)
    try:
        data = xml.read_bytes() if isinstance(xml, Path) else xml
        root = parse_xml_bytes(data)
    except UnsafeXmlError as exc:
        chk.add("DEF-XXE", "error", f"unsafe XML rejected: {exc}")
        return chk.report
    except (OSError, etree.XMLSyntaxError) as exc:
        chk.add("DEF-PARSE", "error", f"cannot parse document: {exc}")
        return chk.report

    chk.add("DEF-RAN-STRUCT", "info", "structural validation ran")
    _check_root(chk, root)
    mdvs = root.findall(f"{_q('Study')}/{_q('MetaDataVersion')}")
    if len(mdvs) != 1:
        chk.add("DEF-MDV", "error", f"expected exactly one MetaDataVersion, found {len(mdvs)}")
        _xsd_pass(chk, root, xsd_path)
        return chk.report
    mdv = mdvs[0]
    if mdv.get(_q("DefineVersion", DEF_NS)) != "2.1.0":
        chk.add("DEF-VER", "error", "def:DefineVersion must be 2.1.0")
    _check_required(chk, root)
    oids = _check_oids(chk, mdv)
    _check_refs(chk, mdv, oids)
    _check_groups(chk, mdv)
    if datasets is not None:
        _check_datasets(chk, mdv, datasets)
    _xsd_pass(chk, root, xsd_path)
    return chk.report


def _check_root(chk: _Checker, root: etree._Element) -> None:
    if root.tag != _q("ODM"):
        chk.add("DEF-ROOT", "error", f"root element must be ODM in {ODM_NS}, found {root.tag}")
    if DEF_NS not in root.nsmap.values():
        chk.add("DEF-NS", "error", f"namespace {DEF_NS} is not declared")
    if root.get(_q("Context", DEF_NS)) != "Submission":
        chk.add("DEF-CTX", "error", "def:Context must be Submission")
    if root.get("ODMVersion") != "1.3.2":
        chk.add("DEF-ODMVER", "error", "ODMVersion must be 1.3.2")


def _check_required(chk: _Checker, root: etree._Element) -> None:
    for el in root.iter():
        if not isinstance(el.tag, str) or not el.tag.startswith("{" + ODM_NS):
            continue
        local = etree.QName(el).localname
        for attr in REQUIRED_ATTRS.get(local, ()):
            if el.get(attr) is None:
                ident = el.get("OID") or el.get("Name") or el.get("ItemOID") or ""
                chk.add("DEF-ATTR", "error", f"{local} {ident} is missing attribute {attr}")


def _check_oids(chk: _Checker, mdv: etree._Element) -> dict[str, set[str]]:
    kinds = {
        "ItemGroupDef": "ig",
        "ItemDef": "item",
        "CodeList": "cl",
        "MethodDef": "method",
        "CommentDef": "comment",
    }
    found: dict[str, set[str]] = {k: set() for k in (*kinds.values(), "leaf", "std")}
    seen: Counter[str] = Counter()
    for el in mdv.iter():
        if not isinstance(el.tag, str):
            continue
        qn = etree.QName(el)
        kind = None
        oid = None
        if qn.namespace == ODM_NS and qn.localname in kinds:
            kind, oid = kinds[qn.localname], el.get("OID")
        elif qn.namespace == DEF_NS and qn.localname == "leaf":
            kind, oid = "leaf", el.get("ID")
        elif qn.namespace == DEF_NS and qn.localname == "Standard":
            kind, oid = "std", el.get("OID")
        if kind and oid:
            seen[oid] += 1
            found[kind].add(oid)
    for oid, n in sorted(seen.items()):
        if n > 1:
            chk.add("DEF-OID-DUP", "error", f"OID {oid} is defined {n} times")
    return found


def _check_refs(chk: _Checker, mdv: etree._Element, oids: dict[str, set[str]]) -> None:
    for ref in mdv.iter(_q("ItemRef")):
        if ref.get("ItemOID") not in oids["item"]:
            chk.add("DEF-ITEMREF", "error", f"ItemRef to unknown ItemDef {ref.get('ItemOID')}")
        m = ref.get("MethodOID")
        if m is not None and m not in oids["method"]:
            chk.add("DEF-METHODREF", "error", f"MethodOID {m} does not resolve")
    for ref in mdv.iter(_q("CodeListRef")):
        if ref.get("CodeListOID") not in oids["cl"]:
            chk.add(
                "DEF-CLREF", "error", f"CodeListRef to unknown CodeList {ref.get('CodeListOID')}"
            )
    for grp in mdv.iter(_q("ItemGroupDef")):
        name = grp.get("Name", "")
        arch = grp.get(_q("ArchiveLocationID", DEF_NS))
        if arch is None or arch not in oids["leaf"]:
            chk.add("DEF-LEAFREF", "error", f"ArchiveLocationID {arch} does not resolve", name)
        com = grp.get(_q("CommentOID", DEF_NS))
        if com is not None and com not in oids["comment"]:
            chk.add("DEF-COMMENTREF", "error", f"CommentOID {com} does not resolve", name)
    for cl in mdv.iter(_q("CodeList")):
        std = cl.get(_q("StandardOID", DEF_NS))
        if std is not None and std not in oids["std"]:
            chk.add("DEF-STDREF", "error", f"def:StandardOID {std} does not resolve")


def _check_groups(chk: _Checker, mdv: etree._Element) -> None:
    for grp in mdv.iter(_q("ItemGroupDef")):
        name = grp.get("Name", "")
        for attr, rule in (("KeySequence", "DEF-KEYSEQ"), ("OrderNumber", "DEF-ORDER")):
            vals = [r.get(attr) for r in grp.findall(_q("ItemRef")) if r.get(attr) is not None]
            for v, n in sorted(Counter(vals).items(), key=lambda kv: str(kv[0])):
                if n > 1:
                    chk.add(rule, "error", f"{attr} {v} is used {n} times in {name}", name)


def _check_datasets(chk: _Checker, mdv: etree._Element, datasets: dict[str, Dataset]) -> None:
    items = {i.get("OID", ""): i for i in mdv.iter(_q("ItemDef"))}
    groups = {g.get("Name", ""): g for g in mdv.iter(_q("ItemGroupDef"))}
    for name in sorted(datasets):
        ds = datasets[name]
        grp = groups.get(ds.name)
        if grp is None:
            chk.add("DEF-DS-MISSING", "error", f"dataset {ds.name} is not defined", ds.name)
            continue
        defined: dict[str, etree._Element] = {}
        for ref in grp.findall(_q("ItemRef")):
            item = items.get(ref.get("ItemOID", ""))
            if item is not None:
                defined[item.get("Name", "")] = item
        for col in ds.df.columns:
            item = defined.get(col)
            if item is None:
                chk.add("DEF-VAR-MISSING", "error", f"{ds.name}.{col} is not defined", ds.name, col)
                continue
            expected = NUM_LENGTH if ds.is_numeric(col) else ds.char_length(col)
            if item.get("Length") != str(expected):
                chk.add(
                    "DEF-LENGTH",
                    "error",
                    f"{ds.name}.{col} Length is {item.get('Length')}, data requires {expected}",
                    ds.name,
                    col,
                )
        for extra in sorted(set(defined) - set(ds.df.columns)):
            chk.add(
                "DEF-VAR-EXTRA",
                "error",
                f"{ds.name}.{extra} is defined but absent from the dataset",
                ds.name,
                extra,
            )
    for gname in sorted(set(groups) - set(datasets)):
        chk.add("DEF-DS-EXTRA", "warning", f"{gname} is defined but no dataset was supplied", gname)
