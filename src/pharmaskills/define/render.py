# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""Self-contained, accessible HTML rendering of a Define-XML 2.1 document.

No external assets and no JavaScript. All text from the document is escaped.
"""

from __future__ import annotations

from html import escape
from pathlib import Path

from lxml import etree

from pharmaskills.util.xmlsafe import parse_xml_bytes

ODM = "http://www.cdisc.org/ns/odm/v1.3"
DEF = "http://www.cdisc.org/ns/def/v2.1"

CSS = """
:root{color-scheme:light dark;--bg:#fff;--fg:#1a1a1a;--mut:#555;--line:#c8c8c8;--hd:#eef1f5}
@media (prefers-color-scheme:dark){:root{--bg:#16181c;--fg:#e8e8e8;--mut:#a0a0a0;
--line:#444;--hd:#23272e}}
body{background:var(--bg);color:var(--fg);font:15px/1.5 system-ui,sans-serif;margin:0 auto;
max-width:1200px;padding:16px}
table{border-collapse:collapse;width:100%;margin:8px 0 24px}
caption{text-align:left;font-weight:600;padding:4px 0}
th,td{border:1px solid var(--line);padding:4px 8px;text-align:left;vertical-align:top}
th{background:var(--hd)}
a{color:inherit}
.skip{position:absolute;left:-999px}.skip:focus{left:8px}
.mut{color:var(--mut)}
"""


def _q(ns: str, tag: str) -> str:
    return f"{{{ns}}}{tag}"


def _desc(el: etree._Element | None) -> str:
    if el is None:
        return ""
    tt = el.find(f"{_q(ODM, 'Description')}/{_q(ODM, 'TranslatedText')}")
    return (tt.text or "") if tt is not None else ""


def _e(text: str | None) -> str:
    return escape(text or "", quote=True)


def _anchor(prefix: str, oid: str) -> str:
    return prefix + "-" + "".join(c if c.isalnum() or c in "-_." else "_" for c in oid)


def _row(cells: list[str], head: bool = False) -> str:
    tag = "th" if head else "td"
    scope = ' scope="col"' if head else ""
    return "<tr>" + "".join(f"<{tag}{scope}>{c}</{tag}>" for c in cells) + "</tr>"


def render_html(xml: bytes | Path) -> str:
    """Render a Define-XML 2.1 document as a single self-contained HTML page."""
    data = xml.read_bytes() if isinstance(xml, Path) else xml
    root = parse_xml_bytes(data)
    study = root.find(_q(ODM, "Study"))
    mdv = study.find(_q(ODM, "MetaDataVersion")) if study is not None else None
    if mdv is None:
        raise ValueError("document has no Study/MetaDataVersion")
    name = (
        study.findtext(f"{_q(ODM, 'GlobalVariables')}/{_q(ODM, 'StudyName')}")
        if study is not None
        else ""
    ) or ""
    items = {i.get("OID", ""): i for i in mdv.iter(_q(ODM, "ItemDef"))}
    methods = {m.get("OID", ""): m for m in mdv.iter(_q(ODM, "MethodDef"))}
    comments = {c.get("OID", ""): c for c in mdv.iter(_q(ODM, "CommentDef"))}
    codelists = {c.get("OID", ""): c for c in mdv.iter(_q(ODM, "CodeList"))}
    groups = list(mdv.iter(_q(ODM, "ItemGroupDef")))

    out: list[str] = []
    out.append("<!DOCTYPE html>")
    out.append('<html lang="en"><head><meta charset="utf-8">')
    out.append('<meta name="viewport" content="width=device-width, initial-scale=1">')
    out.append(f"<title>Define-XML 2.1 - {_e(name)}</title><style>{CSS}</style></head><body>")
    out.append('<a class="skip" href="#datasets">Skip to datasets</a>')
    out.append(f"<header><h1>Define-XML 2.1: {_e(name)}</h1>")
    out.append(
        f'<p class="mut">Metadata version {_e(mdv.get("Name"))}; ODM '
        f"{_e(root.get('ODMVersion'))}; created {_e(root.get('CreationDateTime'))}</p></header>"
    )
    out.append('<nav aria-label="Sections"><ul>')
    out.append('<li><a href="#standards">Standards</a></li>')
    out.append('<li><a href="#datasets">Datasets</a></li>')
    out.append('<li><a href="#codelists">Codelists</a></li>')
    out.append('<li><a href="#methods">Methods</a></li></ul></nav><main>')

    out.append('<section id="standards"><h2>Standards</h2><table><caption>Standards</caption>')
    out.append(_row(["Name", "Type", "Version", "Status"], True))
    for s in mdv.iter(_q(DEF, "Standard")):
        out.append(_row([_e(s.get(k)) for k in ("Name", "Type", "Version", "Status")]))
    out.append("</table></section>")

    out.append('<section id="datasets"><h2>Datasets</h2><table><caption>Datasets</caption>')
    out.append(
        _row(["Dataset", "Description", "Class", "Structure", "Repeating", "Keys", "File"], True)
    )
    for g in groups:
        oid = g.get("OID", "")
        refs = g.findall(_q(ODM, "ItemRef"))
        keys = sorted(
            (r for r in refs if r.get("KeySequence")), key=lambda r: int(r.get("KeySequence", "0"))
        )
        keynames = ", ".join(
            _e(items[r.get("ItemOID", "")].get("Name")) for r in keys if r.get("ItemOID") in items
        )
        cls = g.find(_q(DEF, "Class"))
        leaf = g.find(_q(DEF, "leaf"))
        href = leaf.get(_q("http://www.w3.org/1999/xlink", "href")) if leaf is not None else ""
        out.append(
            _row(
                [
                    f'<a href="#{_e(_anchor("ds", oid))}">{_e(g.get("Name"))}</a>',
                    _e(_desc(g)),
                    _e(cls.get("Name") if cls is not None else ""),
                    _e(g.get(_q(DEF, "Structure"))),
                    _e(g.get("Repeating")),
                    keynames,
                    _e(href),
                ]
            )
        )
    out.append("</table></section>")

    for g in groups:
        oid = g.get("OID", "")
        out.append(f'<section id="{_e(_anchor("ds", oid))}">')
        out.append(f"<h2>{_e(g.get('Name'))} - {_e(_desc(g))}</h2>")
        com = g.get(_q(DEF, "CommentOID"))
        if com and com in comments:
            out.append(f"<p>{_e(_desc(comments[com]))}</p>")
        out.append(f"<table><caption>Variables of {_e(g.get('Name'))}</caption>")
        out.append(
            _row(
                ["#", "Variable", "Label", "Type", "Length", "Req", "Origin", "Codelist", "Method"],
                True,
            )
        )
        for ref in g.findall(_q(ODM, "ItemRef")):
            item = items.get(ref.get("ItemOID", ""))
            if item is None:
                out.append(_row([_e(ref.get("OrderNumber")), _e(ref.get("ItemOID"))] + [""] * 7))
                continue
            origin = item.find(_q(DEF, "Origin"))
            clr = item.find(_q(ODM, "CodeListRef"))
            cl_cell = ""
            if clr is not None:
                cloid = clr.get("CodeListOID", "")
                cl_cell = f'<a href="#{_e(_anchor("cl", cloid))}">{_e(cloid)}</a>'
            moid = ref.get("MethodOID")
            m_cell = ""
            if moid:
                m_cell = f'<a href="#{_e(_anchor("mt", moid))}">{_e(moid)}</a>'
            out.append(
                _row(
                    [
                        _e(ref.get("OrderNumber")),
                        _e(item.get("Name")),
                        _e(_desc(item)),
                        _e(item.get("DataType")),
                        _e(item.get("Length")),
                        _e(ref.get("Mandatory")),
                        _e(origin.get("Type") if origin is not None else ""),
                        cl_cell,
                        m_cell,
                    ]
                )
            )
        out.append("</table></section>")

    out.append('<section id="codelists"><h2>Codelists</h2>')
    for oid in sorted(codelists):
        cl = codelists[oid]
        out.append(f'<table id="{_e(_anchor("cl", oid))}"><caption>')
        out.append(f"{_e(cl.get('Name'))} ({_e(oid)})</caption>")
        out.append(_row(["Coded value", "Decode", "NCI code", "Extended"], True))
        for it in cl.findall(_q(ODM, "CodeListItem")):
            alias = it.find(_q(ODM, "Alias"))
            dec = it.find(f"{_q(ODM, 'Decode')}/{_q(ODM, 'TranslatedText')}")
            out.append(
                _row(
                    [
                        _e(it.get("CodedValue")),
                        _e(dec.text if dec is not None else ""),
                        _e(alias.get("Name") if alias is not None else ""),
                        _e(it.get(_q(DEF, "ExtendedValue"))),
                    ]
                )
            )
        out.append("</table>")
    out.append("</section>")

    out.append('<section id="methods"><h2>Methods</h2><table><caption>Methods</caption>')
    out.append(_row(["OID", "Name", "Type", "Description"], True))
    for oid in sorted(methods):
        m = methods[oid]
        out.append(
            _row(
                [
                    f'<span id="{_e(_anchor("mt", oid))}">{_e(oid)}</span>',
                    _e(m.get("Name")),
                    _e(m.get("Type")),
                    _e(_desc(m)),
                ]
            )
        )
    out.append("</table></section></main></body></html>")
    return "\n".join(out) + "\n"
