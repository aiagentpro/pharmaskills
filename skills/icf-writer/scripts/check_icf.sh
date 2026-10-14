#!/bin/sh
# Thin wrapper: element check and readability check for an ICF file.
# Usage: check_icf.sh <icf.docx|icf.md> [target-grade]
set -eu
doc="${1:?usage: check_icf.sh <icf file> [target-grade]}"
grade="${2:-8}"
status=0
pharmaskills docs check-icf "$doc" --out out/icf_check.json || status=$?
pharmaskills docs readability "$doc" --target-grade "$grade" --out out/icf_readability.json || status=$?
exit "$status"
