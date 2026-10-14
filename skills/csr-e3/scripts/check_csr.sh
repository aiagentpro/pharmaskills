#!/bin/sh
# Thin wrapper: trace numbers and check ICH E3 structure for a CSR draft.
# Usage: check_csr.sh <csr_sections.docx> <tlf-folder> [out-dir]
set -eu
doc="${1:?usage: check_csr.sh <csr.docx> <tlf-folder> [out-dir]}"
tlf="${2:?missing tlf folder}"
out="${3:-out}"
rc=0
pharmaskills docs trace-numbers "$doc" --tlf "$tlf" --out "$out/trace_report.json" || rc=$?
pharmaskills docs check-structure "$doc" --standard ich-e3 --out "$out/structure_report.json" || rc=$?
exit "$rc"
