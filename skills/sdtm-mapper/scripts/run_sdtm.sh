#!/bin/sh
# Thin wrapper: run the full SDTM pipeline for a study folder.
# Usage: run_sdtm.sh <study-folder> [extra pharmaskills sdtm run options]
set -eu
study="${1:?usage: run_sdtm.sh <study-folder> [options]}"
shift
exec pharmaskills sdtm run "$study" "$@"
