#!/bin/sh
# Thin wrapper: ICER with dominance logic from NAME:COST:EFFECT strategies, comparator first.
# Usage: run_icer.sh <wtp> <out.json> "NAME:COST:EFFECT" ["NAME:COST:EFFECT" ...]
set -eu
wtp="${1:?usage: run_icer.sh <wtp> <out.json> NAME:COST:EFFECT ...}"
out="${2:?usage: run_icer.sh <wtp> <out.json> NAME:COST:EFFECT ...}"
shift 2
args=""
for s in "$@"; do args="$args --strategy $s"; done
# shellcheck disable=SC2086
exec pharmaskills stats icer $args --wtp "$wtp" --out "$out"
