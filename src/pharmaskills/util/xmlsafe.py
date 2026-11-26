# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""Safe XML parsing: no entity resolution, no network, no DTD loading."""

from __future__ import annotations

from pathlib import Path

from lxml import etree

MAX_XML_BYTES = 64 * 1024 * 1024


def safe_parser() -> etree.XMLParser:
    return etree.XMLParser(
        resolve_entities=False,
        no_network=True,
        load_dtd=False,
        dtd_validation=False,
        huge_tree=False,
        remove_comments=True,
        remove_pis=True,
    )


class UnsafeXmlError(ValueError):
    """The document contains a DOCTYPE with entity declarations or is too large."""


def parse_xml_bytes(data: bytes) -> etree._Element:
    if len(data) > MAX_XML_BYTES:
        raise UnsafeXmlError("XML document too large")
    lowered = data[:4096].lower()
    if b"<!entity" in data.lower() or (b"<!doctype" in lowered and b"[" in lowered):
        raise UnsafeXmlError("DOCTYPE with internal subset or entities is not allowed")
    return etree.fromstring(data, parser=safe_parser())  # noqa: S320 - hardened parser


def parse_xml_file(path: Path | str) -> etree._Element:
    return parse_xml_bytes(Path(path).read_bytes())
