#!/usr/bin/env bash
# EPBTC: fresh test network only, no real genesis, no sudo, no automatic deletion.
set -euo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
exec python3 -B "$ROOT/distribution/phase7e/run-7e.py" "$@"
