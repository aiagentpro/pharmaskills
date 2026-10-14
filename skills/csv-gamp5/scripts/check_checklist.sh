#!/bin/sh
# Thin wrapper: check a completed Part 11 and Annex 11 checklist.
# Usage: check_checklist.sh <part11_checklist.csv> [out-dir]
set -eu
csv="${1:?usage: check_checklist.sh <part11_checklist.csv> [out-dir]}"
out="${2:-out}"
pharmaskills quality part11-checklist --check "$csv" --out "$out/checklist_check.json"
