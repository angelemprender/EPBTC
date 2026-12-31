#!/bin/bash
set -euo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
(cd "$ROOT" && sha256sum -c CP42_GENESIS_SHA256SUMS >/dev/null)
exec python3 -B "$ROOT/distribution/phase5b/final_genesis.py" "$@"
