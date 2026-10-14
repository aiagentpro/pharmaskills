#!/bin/sh
# Thin wrapper: structure and estimand checks for a SAP.
# Usage: check_sap.sh out/sap.docx
set -eu
pharmaskills docs check-structure "$1" --standard sap
pharmaskills protocol check-estimands "$1"
