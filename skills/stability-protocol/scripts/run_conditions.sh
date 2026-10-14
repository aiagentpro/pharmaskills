#!/bin/sh
# Thin wrapper: ICH Q1A(R2) conditions for a zone and pack.
# Usage: run_conditions.sh <zone> <pack> [out.json]
set -eu
zone="${1:?usage: run_conditions.sh <zone> <pack> [out.json]}"
pack="${2:?usage: run_conditions.sh <zone> <pack> [out.json]}"
out="${3:-out/cmc_stability.json}"
exec pharmaskills cmc stability-conditions --zone "$zone" --pack "$pack" --out "$out"
