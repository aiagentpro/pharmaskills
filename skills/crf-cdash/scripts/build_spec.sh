#!/bin/sh
# Thin wrapper: build the eCRF specification workbook from a SoA and field lists.
# Usage: build_spec.sh <soa.csv> <FORM=fields.csv> [<FORM=fields.csv> ...] [-- extra options]
set -eu
soa="${1:?usage: build_spec.sh <soa.csv> <FORM=fields.csv>...}"
shift
args=""
while [ "$#" -gt 0 ] && [ "$1" != "--" ]; do
  args="$args --fields $1"
  shift
done
[ "$#" -gt 0 ] && shift
# shellcheck disable=SC2086
exec pharmaskills cdash build-spec --soa "$soa" $args "$@"
