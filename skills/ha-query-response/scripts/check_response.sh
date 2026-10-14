#!/bin/sh
# Thin wrapper: citation check of a response draft.
# Usage: check_response.sh <response.md> [--source file ...]
set -eu
doc="${1:?usage: check_response.sh <response.md> [--source file ...]}"
shift
exec pharmaskills docs check-citations "$doc" --require-commitments --out citations_check.json "$@"
