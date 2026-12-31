#!/usr/bin/env bash
# Private regtest only; no root, no LAN exposure, no real credentials or value.
# Requires the reproducibly built binaries; see spec/mint-lab.md.
set -euo pipefail
umask 077
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
if [[ -n "${EPB_BUILD_VENV:-}" ]]; then export PATH="$EPB_BUILD_VENV/bin:$PATH"; fi
PYTHON="${EPB_PYTHON:-python3}"
export EPB_PYTHON="$PYTHON"
# Original pending script writes into evidence/, so preserve historical logs in a fresh results dir.
OUT=$(mktemp -d "$ROOT/mint-results.XXXXXX")
echo "Results: $OUT"
{
  date -u +'%FT%TZ'
  uname -smr
  lscpu | grep -E '^(Architecture|CPU\(s\)|Model name):' || true
  free -m
  cmake --version | head -1
  rustc --version
  "$PYTHON" --version
} > "$OUT/environment.txt"
failures=0
run() {
  local label="$1"; shift
  set +e
  "$@" 2>&1 | tee "$OUT/$label.log"
  local rc=${PIPESTATUS[0]}
  set -e
  printf '%d\n' "$rc" > "$OUT/$label.exit"
  if ((rc != 0)); then failures=$((failures+1)); fi
}
run pending-upstream "$ROOT/scripts/test-bitcoin-pending.sh"
for file in "$ROOT"/evidence/bitcoin-pending-*; do [[ ! -f "$file" ]] || cp "$file" "$OUT/"; done
run regtest-full "$PYTHON" "$ROOT/scripts/test-epb-regtest.py" --full --output "$OUT/epb-regtest.json"
run tunnel-p2p "$PYTHON" "$ROOT/scripts/test-epb-tunnel-p2p.py" --output "$OUT/epb-tunnel-p2p.json"
run rewards-differential "$PYTHON" "$ROOT/scripts/test-rewards-differential.py"
run candidate-verifier "$PYTHON" "$ROOT/scripts/verify-auth-vector.py"
printf '%d\n' "$failures" > "$OUT/failed-groups.txt"
(cd "$OUT"; find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 sha256sum > SHA256SUMS)
tar -czf "$OUT.tar.gz" -C "$ROOT" "$(basename "$OUT")"
echo "Send this evidence archive: $OUT.tar.gz"
((failures == 0))
