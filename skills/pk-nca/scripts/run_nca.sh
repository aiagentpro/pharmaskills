#!/bin/sh
# Thin wrapper: run noncompartmental analysis on a concentration-time CSV.
# Usage: run_nca.sh <input.csv> [extra pharmaskills stats nca options]
set -eu
input="${1:?usage: run_nca.sh <input.csv> [options]}"
shift
exec pharmaskills stats nca "$input" --out out/nca_report.json "$@"
