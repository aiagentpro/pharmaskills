#!/bin/sh
# Thin wrapper: verify every skill:<id> reference in a plan exists in the skill registry.
# Usage: route_check.sh out/program_plan.md
set -eu
exec pharmaskills skills route "$@"
