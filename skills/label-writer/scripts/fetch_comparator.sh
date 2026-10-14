#!/bin/sh
# Thin wrapper: search DailyMed by drug name, or fetch an SPL by set id.
# Usage: fetch_comparator.sh search <drug name> | fetch <set id>
set -eu
mode="${1:?usage: fetch_comparator.sh search <drug name> | fetch <set id>}"
arg="${2:?usage: fetch_comparator.sh search <drug name> | fetch <set id>}"
exec pharmaskills connectors dailymed "$mode" "$arg" --json
