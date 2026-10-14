#!/bin/sh
# Thin wrapper: validate a folder of SEND XPT datasets.
# Usage: run_send_validate.sh <folder> [extra pharmaskills send validate options]
set -eu
folder="${1:?usage: run_send_validate.sh <folder> [options]}"
shift
exec pharmaskills send validate "$folder" --report out/core_report.json "$@"
