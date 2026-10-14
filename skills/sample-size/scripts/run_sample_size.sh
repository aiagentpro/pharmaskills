#!/bin/sh
# Thin wrapper: sample size calculation with sensitivity table.
# Usage: run_sample_size.sh --design two-means --delta 0.5 --sd 1 --power 0.9 [options]
set -eu
exec pharmaskills stats sample-size "$@"
