# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""Rewrite repository-relative images and links in the README for the PyPI page (D59).

PyPI renders the README outside the repository, so ``docs/assets/logo.svg`` or ``LICENSE`` would
break. Images point at raw.githubusercontent.com and links at github.com, both pinned to the
release tag so the page for a version keeps showing that version. Fenced code is left as is.
No third-party imports: the hatch metadata hook loads this file during the build.
"""

from __future__ import annotations

import re

REPO = "aiagentpro/pharmaskills"
IMAGE_EXT = (".svg", ".png", ".jpg", ".jpeg", ".gif", ".webp")
_SKIP = re.compile(r"^(?:[a-z][a-z0-9+.-]*:|#|//)", re.I)
_FENCE = re.compile(r"(^```.*?^```[^\n]*$)", re.S | re.M)
_HTML = re.compile(r'\b(src|srcset|href)="([^"]+)"')
_MD = re.compile(r"(!?)\[([^\]]*)\]\(([^)\s]+)\)")


def _url(path: str, ref: str, image: bool) -> str:
    clean = path[2:] if path.startswith("./") else path
    if image or clean.lower().split("#")[0].endswith(IMAGE_EXT):
        return f"https://raw.githubusercontent.com/{REPO}/{ref}/{clean}"
    return f"https://github.com/{REPO}/blob/{ref}/{clean}"


def _rewrite(chunk: str, ref: str) -> str:
    def html(m: re.Match[str]) -> str:
        attr, path = m.group(1), m.group(2)
        if _SKIP.match(path):
            return m.group(0)
        return f'{attr}="{_url(path, ref, attr in ("src", "srcset"))}"'

    def md(m: re.Match[str]) -> str:
        bang, label, path = m.groups()
        if _SKIP.match(path):
            return m.group(0)
        return f"{bang}[{label}]({_url(path, ref, bool(bang))})"

    return _MD.sub(md, _HTML.sub(html, chunk))


def absolutize(text: str, ref: str) -> str:
    """Return ``text`` with relative images and links made absolute at git ``ref``."""
    parts = _FENCE.split(text)
    return "".join(p if i % 2 else _rewrite(p, ref) for i, p in enumerate(parts))
