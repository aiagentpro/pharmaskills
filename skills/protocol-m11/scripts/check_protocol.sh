#!/bin/sh
# Thin wrapper: M11 structure, estimand and schedule-of-activities checks.
# Usage: check_protocol.sh <protocol.docx|protocol.md> <soa.csv>
set -eu
doc="${1:?usage: check_protocol.sh <protocol> <soa.csv>}"
soa="${2:?usage: check_protocol.sh <protocol> <soa.csv>}"
status=0
pharmaskills docs check-structure "$doc" --standard ich-m11 --out out/structure_report.json || status=$?
pharmaskills protocol check-estimands "$doc" --out out/estimand_check.json || status=$?
pharmaskills protocol check-soa "$soa" --out out/soa_check.json || status=$?
exit "$status"
