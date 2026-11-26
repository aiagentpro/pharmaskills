# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""Record the README terminal demo from real runs and render it as animated SVG.

The demo is a tour of the lifecycle, one scene per stage: each scene runs real ``pharmaskills``
commands on synthetic inputs in a temporary directory, captures what the CLI prints and shows
it in a terminal window. ``docs/assets/demo-light.svg`` and ``demo-dark.svg`` are written.
Nothing is typed by hand. The captured output is changed in two visible ways only: the
temporary directory is shown as ``.``, and lines a scene leaves out are replaced by a
``... N more lines`` marker. Run by ``make demo``::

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
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
CT_FIXTURE = "tests/fixtures/ct/sdtm_terminology_subset.txt"
STUDY = "PSK-001"
ASPIRIN = "CC(=O)Oc1ccccc1C(=O)O"

# (stage, comment, [(argv run from the temporary directory, indexes of output lines to show
# or None for all)]). The first scene is the one shown when animation is off.
SCENES: list[tuple[str, str, list[tuple[list[str], list[int] | None]]]] = [
    (
        "Clinical data",
        "# Clinical data: raw EDC exports to SDTM, then proof against the gold datasets",
        [
            (["pharmaskills", "sdtm", "run", STUDY, "--spec", f"{STUDY}/gold/spec.yaml",
              "--ct-file", "ct.txt"], [0, 1, 2]),
            (["pharmaskills", "bench", "sdtm", "--ct-file", "ct.txt"], None),
        ],
    ),
    (
        "Discovery",
        "# Discovery: profile a compound with RDKit (aspirin)",
        [(["pharmaskills", "chem", "profile", "--smiles", ASPIRIN], None)],
    ),
    (
        "Preclinical",
        "# Preclinical: first-in-human dose from an animal NOAEL (FDA 2005 guidance)",
        [(["pharmaskills", "stats", "hed", "--noael", "rat=50"], [0, 1, 2])],
    ),
    (
        "Clinical",
        "# Clinical: sample size for a two-arm trial (textbook value: 64 per arm)",
        [(["pharmaskills", "stats", "sample-size", "--design", "two-means", "--delta", "0.5",
           "--sd", "1", "--power", "0.8", "--alpha", "0.05"], [0, 5, 8])],
    ),
    (
        "Safety",
        "# Safety: disproportionality screening, with the tool's own caveats",
        [(["pharmaskills", "stats", "disproportionality", "--a", "42", "--b", "958",
           "--c", "310", "--d", "98690"], [0, 1, 2, 3, 5])],
    ),
    (
        "CMC",
        "# CMC: ICH Q3A impurity thresholds for a 0.5 g/day dose",
        [(["pharmaskills", "cmc", "impurity-thresholds", "--dose-g-per-day", "0.5"], None)],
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
TAB_SIZE = 13
TAB_CHAR_W = 7.83
LINE_H = 22
PAD = 24
BAR_H = 38
MAX_COLS = 118  # widest line a scene may show; wider output fails the recording

# Timeline in seconds.
SCENE_IN = 0.3
TYPE_PER_CHAR = 0.025
AFTER_TYPING = 0.4
PER_OUTPUT = 0.14
HOLD_FIRST = 3.5
HOLD = 2.6

OK_TOKENS = re.compile(
    r"(errors=0(?![\d.])|spec=100\.0%|records=100\.0%|identical=True|\bOK\b"
    r"|Ro5 violations 0|Veber pass|n per group \d+ / \d+|Evans criteria met: True)"
)

Line = tuple[str, str]
Session = list[dict[str, Any]]


def escape(text: str) -> str:
    return _escape(text, quote=False)


def sanitize(text: str, tmp: Path) -> list[str]:
    """Show the temporary directory as ``.`` and drop blank lines."""
    for prefix in sorted({str(tmp.resolve()), str(tmp)}, key=len, reverse=True):
        text = text.replace(prefix, ".")
    return [line.rstrip() for line in text.splitlines() if line.strip()]


def keep(lines: list[str], show: list[int] | None) -> list[Line]:
    """Keep the chosen output lines; every omitted run becomes a visible marker."""
    chosen = range(len(lines)) if show is None else show
    out: list[Line] = []
    last = -1
    for i in chosen:
        if i - last > 1:
            n = i - last - 1
            out.append(("skip", f"... {n} more line{'s' if n > 1 else ''}"))
        out.append(("output", lines[i]))
        last = i
    if len(lines) - 1 > last:
        n = len(lines) - 1 - last
        out.append(("skip", f"... {n} more line{'s' if n > 1 else ''}"))
    for _kind, text in out:
        if len(text) > MAX_COLS:
            raise ValueError(f"line too wide for the terminal ({len(text)} > {MAX_COLS}): {text}")
    return out


def record() -> Session:
    """Run every scene in a scratch directory and return what the terminal shows."""
    session: Session = []
    with tempfile.TemporaryDirectory() as name:
        tmp = Path(name)
        shutil.copytree(ROOT / "synthetic" / "studies" / STUDY, tmp / STUDY)
        (tmp / "synthetic").symlink_to(ROOT / "synthetic")
        shutil.copy(ROOT / CT_FIXTURE, tmp / "ct.txt")
        for stage, comment, steps in SCENES:
            lines: list[Line] = [("comment", comment)]
            for argv, show in steps:
                proc = subprocess.run(  # noqa: S603 - fixed argv, no user input
                    ["uv", "run", "--project", str(ROOT), *argv],
                    cwd=tmp, capture_output=True, text=True, check=True,
                )
                lines.append(("command", " ".join(argv)))
                lines.extend(keep(sanitize(proc.stdout, tmp), show))
            session.append({"stage": stage, "lines": lines})
    return session


def _line_markup(kind: str, text: str) -> str:
    if kind in ("comment", "skip"):
        return f'<tspan class="muted">{escape(text)}</tspan>'
    if kind == "command":
        return f'<tspan class="prompt">$ </tspan>{escape(text)}'
    parts = OK_TOKENS.split(text)
    return "".join(
        f'<tspan class="ok">{escape(p)}</tspan>' if i % 2 else escape(p)
        for i, p in enumerate(parts)
    )


def render_svg(session: Session, theme: str) -> str:
    """Animated terminal tour: one scene per stage, commands type out, output follows, and a
    stage strip in the title bar marks the current scene."""
    c = THEMES[theme]
    every = [line for scene in session for line in scene["lines"]]
    width = round(max(len(t) + (2 if k == "command" else 0) for k, t in every) * CHAR_W
                  + 2 * PAD)
    rows = max(len(scene["lines"]) for scene in session)
    height = BAR_H + PAD + rows * LINE_H + PAD - 6

    # Schedule every scene: (start, end) and per line (appear, typing end or None).
    windows: list[tuple[float, float]] = []
    times: list[list[tuple[float, float | None]]] = []
    t = 0.0
    for k, scene in enumerate(session):
        start = t
        t += SCENE_IN
        sched: list[tuple[float, float | None]] = []
        for kind, text in scene["lines"]:
            if kind == "command":
                end = t + len(text) * TYPE_PER_CHAR
                sched.append((t, end))
                t = end + AFTER_TYPING
            else:
                sched.append((t, None))
                t += PER_OUTPUT if kind in ("output", "skip") else 0.25
        t += HOLD_FIRST if k == 0 else HOLD
        windows.append((start, t))
        times.append(sched)
    total = t

    def pct(s: float) -> str:
        return f"{s / total * 100:.3f}%"

    dur = f"{total:.2f}s"
    css = [
        f"text{{font-family:{FONT};font-size:{SIZE}px;fill:{c['text']};white-space:pre}}",
        f".muted{{fill:{c['muted']}}}.prompt{{fill:{c['prompt']};font-weight:700}}",
        f".ok{{fill:{c['ok']};font-weight:700}}",
        f".tab{{font-size:{TAB_SIZE}px;fill:{c['muted']}}}",
    ]

    # Stage strip, centred in the title bar; the active stage is bold and underlined.
    labels = [scene["stage"] for scene in session]
    sep = 3
    strip_w = (sum(len(s) for s in labels) + sep * (len(labels) - 1)) * TAB_CHAR_W
    x = (width - strip_w) / 2
    tabs: list[str] = []
    for k, label in enumerate(labels):
        start, end = windows[k]
        w = len(label) * TAB_CHAR_W
        on = f"fill:{c['prompt']};font-weight:700"
        off = f"fill:{c['muted']};font-weight:400"
        css.append(f".t{k}{{{on if k == 0 else off};animation:t{k} {dur} step-end infinite}}")
        css.append(f"@keyframes t{k}{{0%{{{on if k == 0 else off}}}{pct(start)}{{{on}}}"
                   f"{pct(end)}{{{off}}}}}")
        css.append(f".u{k}{{opacity:{1 if k == 0 else 0};animation:u{k} {dur} step-end infinite}}")
        css.append(f"@keyframes u{k}{{0%{{opacity:{1 if k == 0 else 0}}}{pct(start)}{{opacity:1}}"
                   f"{pct(end)}{{opacity:0}}}}")
        tabs.append(
            f'<text class="tab t{k}" x="{x:.1f}" y="{BAR_H / 2 + 4}">{escape(label)}</text>'
        )
        tabs.append(f'<rect class="u{k}" x="{x:.1f}" y="{BAR_H - 4}" width="{w:.1f}" height="2" '
                    f'fill="{c["prompt"]}"/>')
        x += w + sep * TAB_CHAR_W

    body: list[str] = []
    x0 = PAD
    n = 0
    for k, (scene, sched) in enumerate(zip(session, times, strict=True)):
        start, end = windows[k]
        css.append(f".s{k}{{opacity:{1 if k == 0 else 0};animation:s{k} {dur} step-end infinite}}")
        css.append(f"@keyframes s{k}{{0%{{opacity:{1 if k == 0 else 0}}}{pct(start)}{{opacity:1}}"
                   f"{pct(end)}{{opacity:0}}}}")
        body.append(f'<g class="s{k}">')
        for row, ((kind, text), (appear, typed)) in enumerate(
            zip(scene["lines"], sched, strict=True)
        ):
            y = BAR_H + PAD + 8 + row * LINE_H
            css.append(f".l{n}{{animation:l{n} {dur} step-end infinite}}")
            css.append(f"@keyframes l{n}{{0%{{opacity:0}}{pct(appear)}{{opacity:1}}}}")
            line = f'<text x="{x0}" y="{y}">{_line_markup(kind, text)}</text>'
            if typed is not None:
                # A cover with a cursor slides right, one glyph per step, revealing the
                # command; the cursor leaves the line once the command has run.
                dx = round(len(text) * CHAR_W, 2)
                left = round(x0 + 2 * CHAR_W, 2)
                gone = min(typed + AFTER_TYPING * 0.6, total)
                css.append(f".c{n}{{transform:translateX({width}px);"
                           f"animation:c{n} {dur} linear infinite}}")
                css.append(
                    f"@keyframes c{n}{{0%{{transform:translateX(0)}}"
                    f"{pct(appear)}{{transform:translateX(0);"
                    f"animation-timing-function:steps({len(text)},end)}}"
                    f"{pct(typed)}{{transform:translateX({dx}px);"
                    f"animation-timing-function:step-end}}"
                    f"{pct(gone)},100%{{transform:translateX({width}px)}}}}"
                )
                line += (
                    f'<g class="c{n}"><rect x="{left}" y="{y - SIZE}" width="{width}" '
                    f'height="{LINE_H}" fill="{c["bg"]}"/><rect x="{left}" y="{y - SIZE + 1}" '
                    f'width="{CHAR_W}" height="{SIZE + 4}" fill="{c["prompt"]}"/></g>'
                )
            body.append(f'<g class="l{n}">{line}</g>')
            n += 1
        body.append("</g>")
    css.append("@media (prefers-reduced-motion:reduce){*{animation:none!important}}")

    tour = "; ".join(
        f"{scene['stage']}: " + ", then ".join(t for k, t in scene["lines"] if k == "command")
        for scene in session
    )
    results = " ".join(t for k, t in every if k == "output" and OK_TOKENS.search(t))
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
        f'width="100%" role="img" aria-labelledby="demo-title demo-desc">',
        '<title id="demo-title">PharmaSkills terminal demo</title>',
        f'<desc id="demo-desc">Recorded runs on synthetic data, one scene per lifecycle stage. '
        f"{escape(tour)}. Results: {escape(results)}</desc>",
        f"<style>{''.join(css)}</style>",
        f'<defs><clipPath id="demo-clip"><rect width="{width}" height="{height}" rx="10"/>'
        "</clipPath></defs>",
        '<g clip-path="url(#demo-clip)">',
        f'<rect width="{width}" height="{height}" fill="{c["bg"]}"/>',
        f'<rect width="{width}" height="{BAR_H}" fill="{c["bar"]}"/>',
        *(f'<circle cx="{20 + j * 20}" cy="{BAR_H / 2}" r="6" fill="{d}"/>'
          for j, d in enumerate(DOTS)),
        *tabs,
        f'<text x="{width - PAD}" y="{BAR_H / 2 + 4}" text-anchor="end" class="tab">'
        "synthetic data</text>",
        *body,
        "</g>",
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
    print(f"demo: {len(session)} scenes -> {args.out}/demo-{{light,dark}}.svg")
    return 0


if __name__ == "__main__":
    sys.exit(main())
