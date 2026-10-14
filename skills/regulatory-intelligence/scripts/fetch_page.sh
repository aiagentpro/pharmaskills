#!/bin/sh
# Thin wrapper: fetch an official guidance page after an official-host check.
# The host policy lives in one place (src/pharmaskills/docs/data/official_domains.yaml).
# Usage: fetch_page.sh <https-url> > page.html
set -eu
url="${1:?usage: fetch_page.sh <https url>}"
pharmaskills docs official-host "$url" >/dev/null || {
  echo "refusing to fetch $url: not an official https source" >&2
  exit 2
}
exec curl -sSL --max-time 40 --proto '=https' -A "pharmaskills-regulatory-intelligence" "$url"
