#!/bin/sh
# Thin wrapper: compute HED and MRSD.
# Usage: run_hed.sh --noael rat=50 [--noael dog=10] [--mechanism agonist] [options]
set -eu
exec pharmaskills stats hed "$@" --out out/hed.json
