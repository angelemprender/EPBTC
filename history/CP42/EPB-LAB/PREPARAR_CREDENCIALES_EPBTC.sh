#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
(cd "$ROOT" && sha256sum -c CP41_CEREMONY_SHA256SUMS >/dev/null)
exec python3 -B "$ROOT/distribution/phase5b/prepare_credentials.py" "$@"
