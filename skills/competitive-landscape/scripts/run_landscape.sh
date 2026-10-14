#!/bin/sh
# Thin wrapper: group a studies JSON into a landscape report and programs.csv.
# Usage: run_landscape.sh <studies.json> [extra pharmaskills trials landscape options]
set -eu
studies="${1:?usage: run_landscape.sh <studies.json> [options]}"
shift
exec pharmaskills trials landscape --input "$studies" "$@"
