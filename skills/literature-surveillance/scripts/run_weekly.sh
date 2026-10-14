#!/bin/sh
# Thin wrapper: run a PubMed query, save the raw response and check an existing screening log.
# Usage: run_weekly.sh "<query>" <response.json> [screening_log.csv]
set -eu
query="${1:?usage: run_weekly.sh <query> <response.json> [screening_log.csv]}"
resp="${2:?usage: run_weekly.sh <query> <response.json> [screening_log.csv]}"
pharmaskills connectors pubmed search "$query" --limit 200 --json > "$resp"
if [ "${3:-}" != "" ]; then
  exec pharmaskills lit check-screening-log "$3" --out screening_check.json
fi
