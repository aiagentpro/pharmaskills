#!/bin/sh
# Thin wrapper: section check of a PBRER or DSUR draft.
# Usage: check_aggregate.sh <file.docx|file.md> <pbrer|dsur> [report.json]
set -eu
doc="${1:?usage: check_aggregate.sh <file> <pbrer|dsur> [report.json]}"
std="${2:?usage: check_aggregate.sh <file> <pbrer|dsur> [report.json]}"
report="${3:-${std}_structure_report.json}"
exec pharmaskills docs check-structure "$doc" --standard "$std" --out "$report"
