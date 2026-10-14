#!/bin/sh
# Thin wrapper: verify PRISMA counts and the screening log for a review folder.
# Usage: run_prisma_check.sh <review-out-folder>
set -eu
dir="${1:?usage: run_prisma_check.sh <folder with prisma.json and screening_log.csv>}"
pharmaskills lit check-prisma "$dir/prisma.json" --out "$dir/prisma_check.json"
exec pharmaskills lit check-screening-log "$dir/screening_log.csv" --out "$dir/screening_check.json"
