#!/bin/sh
# Thin wrapper: map documents to 21 CFR 312.23(a) items and write the gap list.
# Usage: run_ind.sh <docs-folder> [facts.yaml] [out-dir]
set -eu
docs="${1:?usage: run_ind.sh <docs-folder> [facts.yaml] [out-dir]}"
facts="${2:-}"
out="${3:-out}"
if [ -n "$facts" ]; then
  exec pharmaskills reg ind-checklist --docs "$docs" --facts "$facts" \
    --out "$out/ind_checklist.json" --gaps "$out/ind_gaps.csv"
fi
exec pharmaskills reg ind-checklist --docs "$docs" --out "$out/ind_checklist.json" \
  --gaps "$out/ind_gaps.csv"
