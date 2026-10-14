#!/bin/sh
# Thin wrapper: structure check of an IB draft against the IB content list.
# Usage: check_ib.sh <ib.docx or ib.md> [report.json]
set -eu
doc="${1:?usage: check_ib.sh <ib.docx|ib.md> [report.json]}"
report="${2:-structure_report.json}"
exec pharmaskills docs check-structure "$doc" --standard ib --out "$report"
