#!/bin/sh
# Thin wrapper: numbering and SAP cross-reference check for TLF shells.
# Usage: check_shells.sh out/tlf_index.csv --sap sap.md [--shells out/tlf_shells.docx]
set -eu
exec pharmaskills protocol check-tlf-shells "$@"
