#!/bin/sh
# Thin wrapper: FAERS 2x2 counts for a drug and an event term (openFDA connector).
# Usage: run_signal.sh <drug> <event term>
set -eu
drug="${1:?usage: run_signal.sh <drug> <event term>}"
event="${2:?usage: run_signal.sh <drug> <event term>}"
exec pharmaskills connectors openfda search "$drug" --param endpoint=event --param "event=$event" --json
