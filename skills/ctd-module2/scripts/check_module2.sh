#!/bin/sh
# Thin wrapper: check a combined Module 2 document against ICH M4 numbering.
# Usage: check_module2.sh <module2_combined.docx> [out-dir]
set -eu
doc="${1:?usage: check_module2.sh <module2_combined.docx> [out-dir]}"
out="${2:-out}"
exec pharmaskills docs check-structure "$doc" --standard ich-m4 --out "$out/structure_report.json"
