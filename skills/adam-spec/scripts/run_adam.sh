#!/bin/sh
# Thin wrapper: build ADSL and ADAE, then run the derivation tests.
# Usage: run_adam.sh <sdtm-or-study-folder> <adam_spec.yaml> [expected_values.yaml] [out-dir]
set -eu
sdtm="${1:?usage: run_adam.sh <sdtm-or-study-folder> <adam_spec.yaml> [expected.yaml] [out]}"
spec="${2:?missing adam_spec.yaml}"
expected="${3:-}"
out="${4:-out}"
pharmaskills adam build "$sdtm" --spec "$spec" --out "$out"
if [ -n "$expected" ]; then
  exec pharmaskills adam test "$sdtm" --spec "$spec" --expected "$expected" \
    --out "$out/adam_test_report.json"
fi
exec pharmaskills adam test "$sdtm" --spec "$spec" --out "$out/adam_test_report.json"
