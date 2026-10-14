#!/bin/sh
# Thin wrapper: profile molecules from a .smi or .sdf file.
# Usage: run_profile.sh <file.smi|file.sdf> [extra pharmaskills chem profile options]
set -eu
input="${1:?usage: run_profile.sh <file.smi|file.sdf> [options]}"
shift
exec pharmaskills chem profile --file "$input" --out out/profile.json "$@"
