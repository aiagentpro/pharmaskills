#!/bin/sh
# Thin wrapper: build a DOCX with banner and provenance from a Markdown file.
# Usage: make_docx.sh <input.md> <output.docx> [title]
set -eu
src="${1:?usage: make_docx.sh <input.md> <output.docx> [title]}"
dst="${2:?usage: make_docx.sh <input.md> <output.docx> [title]}"
title="${3:-Draft document}"
exec python3 -c 'import sys; from pathlib import Path; from pharmaskills.docs.builders import build_docx; build_docx(Path(sys.argv[1]).read_text(encoding="utf-8"), sys.argv[2], title=sys.argv[3])' "$src" "$dst" "$title"
