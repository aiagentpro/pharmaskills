# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""Record the README terminal demo from a real run and render it as animated SVG.

The demo builds SDTM for synthetic study PSK-001 and runs the SDTM benchmark in a temporary
directory, captures what the CLI prints and writes ``docs/assets/demo-light.svg`` and
``demo-dark.svg``. Nothing in the demo is typed by hand: the only change to the captured output
is that the temporary directory is shown as ``.``. Run by ``make demo``::

    uv run python scripts/gen_demo.py

Timings in the output are measured on the machine that runs it, so rerun it deliberately (for a
release or a pipeline change), not on every ``make docs``.
"""

from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
import tempfile
from html import escape as _escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CT_FIXTURE = "tests/fixtures/ct/sdtm_terminology_subset.txt"
STUDY = "PSK-001"

# (comment, argv shown and run, from a temporary directory)
STEPS = [
    (
        "# 1. Raw EDC exports to SDTM datasets, Define-XML and a validation report",
        ["pharmaskills", "sdtm", "run", STUDY, "--spec", f"{STUDY}/gold/spec.yaml",
         "--ct-file", "ct.txt"],
    ),
    (
        "# 2. Prove it: compare every record to the gold datasets, rebuild and diff",
        ["pharmaskills", "bench", "sdtm", "--ct-file", "ct.txt"],
    ),
]

THEMES = {
    "light": {
        "bg": "#ffffff", "frame": "#d0d7de", "bar": "#f6f8fa", "text": "#1f2328",
        "muted": "#59636e", "prompt": "#0e7490", "ok": "#1a7f37", "title": "#59636e",
    },
    "dark": {
        "bg": "#0d1117", "frame": "#30363d", "bar": "#161b22", "text": "#e6edf3",
        "muted": "#8b949e", "prompt": "#5eead4", "ok": "#3fb950", "title": "#8b949e",
    },
}
DOTS = ("#ff5f57", "#febc2e", "#28c840")

FONT = "ui-monospace, SFMono-Regular, Menlo, Consolas, 'Liberation Mono', monospace"
SIZE = 14
CHAR_W = 8.43  # advance width of a 14px monospace glyph
LINE_H = 22
PAD = 24
BAR_H = 36

# Timeline in seconds.
START = 0.4
TYPE_PER_CHAR = 0.03
AFTER_TYPING = 0.5
PER_OUTPUT = 0.16
BETWEEN_STEPS = 1.0
HOLD = 5.0
FADE = 0.6

OK_TOKENS = re.compile(
    r"(errors=0(?![\d.])|spec=100\.0%|records=100\.0%|identical=True|\bOK\b)"
)

Session = list[tuple[str, str]]


def escape(text: str) -> str:
    return _escape(text, quote=False)


def sanitize(text: str, tmp: Path) -> list[str]:
    """Show the temporary directory as ``.`` and drop blank lines."""
    for prefix in sorted({str(tmp.resolve()), str(tmp)}, key=len, reverse=True):
        text = text.replace(prefix, ".")
    return [line.rstrip() for line in text.splitlines() if line.strip()]


def record() -> Session:
    """Run every step in a scratch directory and return the session as (kind, text) pairs."""
    session: Session = []
    with tempfile.TemporaryDirectory() as name:
        tmp = Path(name)
        shutil.copytree(ROOT / "synthetic" / "studies" / STUDY, tmp / STUDY)
        (tmp / "synthetic").symlink_to(ROOT / "synthetic")
        shutil.copy(ROOT / CT_FIXTURE, tmp / "ct.txt")
        for comment, argv in STEPS:
            proc = subprocess.run(  # noqa: S603 - fixed argv, no user input
                ["uv", "run", "--project", str(ROOT), *argv],
                cwd=tmp, capture_output=True, text=True, check=True,
            )
            session.append(("comment", comment))
            session.append(("command", " ".join(argv)))
            session.extend(("output", line) for line in sanitize(proc.stdout, tmp))
    return session


def _line_markup(kind: str, text: str) -> str:
    if kind == "comment":
        return f'<tspan class="muted">{escape(text)}</tspan>'
    if kind == "command":
        return f'<tspan class="prompt">$ </tspan>{escape(text)}'
    parts = OK_TOKENS.split(text)
    return "".join(
        f'<tspan class="ok">{escape(p)}</tspan>' if i % 2 else escape(p)
        for i, p in enumerate(parts)
    )


def render_svg(session: Session, theme: str) -> str:
    """Animated terminal: comments appear, commands type out, output lines follow."""
    c = THEMES[theme]
    width = round(max(len(t) + (2 if k == "command" else 0) for k, t in session) * CHAR_W
                  + 2 * PAD)
    height = BAR_H + PAD + len(session) * LINE_H + PAD - 6

    # Schedule: (appear time, typing end time or None) per line.
    times: list[tuple[float, float | None]] = []
    t = START
    for i, (kind, text) in enumerate(session):
        if kind == "comment" and i:
            t += BETWEEN_STEPS
        if kind == "command":
            end = t + len(text) * TYPE_PER_CHAR
            times.append((t, end))
            t = end + AFTER_TYPING
        else:
            times.append((t, None))
            t += PER_OUTPUT if kind == "output" else 0.25
    total = t + HOLD + FADE

    def pct(s: float) -> str:
        return f"{s / total * 100:.3f}%"

    css = [
        f"text{{font-family:{FONT};font-size:{SIZE}px;fill:{c['text']};white-space:pre}}",
        f".muted{{fill:{c['muted']}}}.prompt{{fill:{c['prompt']};font-weight:700}}",
        f".ok{{fill:{c['ok']};font-weight:700}}",
        f".all{{animation:all {total:.2f}s linear infinite}}",
        f"@keyframes all{{0%,{pct(total - FADE)}{{opacity:1}}100%{{opacity:0}}}}",
    ]
    body: list[str] = []
    x0 = PAD
    for i, ((kind, text), (start, typed)) in enumerate(zip(session, times, strict=True)):
        y = BAR_H + PAD + 8 + i * LINE_H
        css.append(f".l{i}{{animation:l{i} {total:.2f}s step-end infinite}}")
        css.append(f"@keyframes l{i}{{0%{{opacity:0}}{pct(start)}{{opacity:1}}}}")
        line = f'<text x="{x0}" y="{y}">{_line_markup(kind, text)}</text>'
        if typed is not None:
            # A cover with a cursor slides right, one glyph per step, revealing the command;
            # the cursor leaves the line once the command has run.
            dx = round(len(text) * CHAR_W, 2)
            left = round(x0 + 2 * CHAR_W, 2)
            gone = min(typed + AFTER_TYPING * 0.6, total)
            css.append(
                f".c{i}{{transform:translateX({width}px);"
                f"animation:c{i} {total:.2f}s linear infinite}}"
            )
            css.append(
                f"@keyframes c{i}{{0%{{transform:translateX(0)}}"
                f"{pct(start)}{{transform:translateX(0);"
                f"animation-timing-function:steps({len(text)},end)}}"
                f"{pct(typed)}{{transform:translateX({dx}px);animation-timing-function:step-end}}"
                f"{pct(gone)},100%{{transform:translateX({width}px)}}}}"
            )
            line += (
                f'<g class="c{i}"><rect x="{left}" y="{y - SIZE}" width="{width}" '
                f'height="{LINE_H}" fill="{c["bg"]}"/><rect x="{left}" y="{y - SIZE + 1}" '
                f'width="{CHAR_W}" height="{SIZE + 4}" fill="{c["prompt"]}"/></g>'
            )
        body.append(f'<g class="l{i}">{line}</g>')
    css.append("@media (prefers-reduced-motion:reduce){*{animation:none!important}}")

    commands = "; then ".join(t for k, t in session if k == "command")
    results = " ".join(t for k, t in session if k == "output" and OK_TOKENS.search(t))
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
        f'width="100%" role="img" aria-labelledby="demo-title demo-desc">',
        '<title id="demo-title">PharmaSkills terminal demo</title>',
        f'<desc id="demo-desc">Recorded run on synthetic data: {escape(commands)}. '
        f"Results: {escape(results)}</desc>",
        f"<style>{''.join(css)}</style>",
        f'<defs><clipPath id="demo-clip"><rect width="{width}" height="{height}" rx="10"/>'
        "</clipPath></defs>",
        '<g clip-path="url(#demo-clip)">',
        f'<rect width="{width}" height="{height}" fill="{c["bg"]}"/>',
        f'<rect width="{width}" height="{BAR_H}" fill="{c["bar"]}"/>',
        *(f'<circle cx="{20 + j * 20}" cy="{BAR_H / 2}" r="6" fill="{d}"/>'
          for j, d in enumerate(DOTS)),
        f'<text x="{width / 2}" y="{BAR_H / 2 + 5}" text-anchor="middle" class="muted" '
        f'style="font-size:13px">pharmaskills: raw EDC to SDTM, synthetic data</text>',
        '<g class="all">',
        *body,
        "</g></g>",
        f'<rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="10" '
        f'fill="none" stroke="{c["frame"]}"/>',
        "</svg>",
    ]
    return "\n".join(out) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", type=Path, default=ROOT / "docs" / "assets")
    args = ap.parse_args(argv)
    session = record()
    for theme in THEMES:
        (args.out / f"demo-{theme}.svg").write_text(render_svg(session, theme), encoding="utf-8")
    print(f"demo: {len(session)} lines -> {args.out}/demo-{{light,dark}}.svg")
    return 0


if __name__ == "__main__":
    sys.exit(main())
