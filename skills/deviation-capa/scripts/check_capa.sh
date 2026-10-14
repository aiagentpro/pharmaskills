#!/bin/sh
# Thin wrapper: check an investigation record and CAPA list for required fields.
# Usage: check_capa.sh <investigation.md> <capa.csv> [out-dir]
set -eu
inv="${1:?usage: check_capa.sh <investigation.md> <capa.csv> [out-dir]}"
capa="${2:?missing capa.csv}"
out="${3:-out}"
pharmaskills quality check-capa "$inv" "$capa" --out "$out/capa_check.json"
