#!/bin/sh
# Thin wrapper: Q3A or Q3B impurity thresholds for a maximum daily dose.
# Usage: run_thresholds.sh <dose-g-per-day> [substance|product] [out.json]
set -eu
dose="${1:?usage: run_thresholds.sh <dose-g-per-day> [substance|product] [out.json]}"
kind="${2:-substance}"
out="${3:-out/cmc_impurity_thresholds.json}"
exec pharmaskills cmc impurity-thresholds --dose-g-per-day "$dose" --kind "$kind" --out "$out"
