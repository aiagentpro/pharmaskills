#!/bin/sh
# Thin wrapper: check, build and validate an ICSR from case.json.
# Usage: run_icsr.sh <case.json> <out-dir>
set -eu
case_file="${1:?usage: run_icsr.sh <case.json> <out-dir>}"
out="${2:?usage: run_icsr.sh <case.json> <out-dir>}"
mkdir -p "$out"
pharmaskills safety minimum-criteria "$case_file" --out "$out/minimum_criteria.json" || true
pharmaskills safety seriousness "$case_file" --out "$out/seriousness.json"
pharmaskills safety build-e2b "$case_file" --out "$out/icsr.xml"
exec pharmaskills safety validate-e2b "$out/icsr.xml" --out "$out/validation_report.json"
