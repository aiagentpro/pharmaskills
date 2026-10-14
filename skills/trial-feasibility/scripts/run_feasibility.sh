#!/bin/sh
# Thin wrapper: enrolment rate, country footprint and exclusion themes from a studies JSON.
# Usage: run_feasibility.sh <studies.json> [extra pharmaskills trials feasibility options]
set -eu
studies="${1:?usage: run_feasibility.sh <studies.json> [options]}"
shift
exec pharmaskills trials feasibility --input "$studies" "$@"
