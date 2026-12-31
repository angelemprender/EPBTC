#!/usr/bin/env bash
# Download the exact official Bitcoin Core QA vector used in this laboratory.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DIR="$ROOT/.build/qa-assets"
HASH=cd789a58ec45916e1721cdd14e82ca4c93100959f1cef4e229b22e3bf539f095
COMMIT=0742ab8d70ce703a720ccaa47ac22c3dbcd3a2f9
mkdir -p "$DIR"
FILE="$DIR/script_assets_test.json"
if [[ -f "$FILE" ]]; then
  printf '%s  %s\n' "$HASH" "$FILE" | sha256sum -c -
  exit 0
fi
TMP=$(mktemp "$DIR/.script-assets.XXXXXX")
trap 'rm -f "$TMP"' EXIT
curl --fail --location --silent --show-error --max-time 120 "https://raw.githubusercontent.com/bitcoin-core/qa-assets/$COMMIT/unit_test_data/script_assets_test.json" -o "$TMP"
printf '%s  %s\n' "$HASH" "$TMP" | sha256sum -c -
mv "$TMP" "$FILE"
