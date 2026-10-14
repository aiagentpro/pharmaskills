#!/bin/sh
# Thin wrapper: build define.xml and define.html, then validate.
# Usage: run_define.sh <study-folder> <spec.yaml> [out-dir] [extra define build options]
set -eu
study="${1:?usage: run_define.sh <study-folder> <spec.yaml> [out-dir]}"
spec="${2:?missing spec.yaml}"
out="${3:-out}"
shift 3 2>/dev/null || shift $#
pharmaskills define build "$study" --spec "$spec" --out "$out" "$@"
exec pharmaskills define validate "$out/define.xml"
