#!/bin/sh
# Thin wrapper: completeness check of a risk register.
# Usage: check_risk_register.sh out/risk_register.csv
set -eu
exec pharmaskills protocol check-risk-register "$@"
