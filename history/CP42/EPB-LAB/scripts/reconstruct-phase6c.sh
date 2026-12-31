#!/usr/bin/env bash
# Restore CP28 candidate source; no compile, no mining, no network.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
OUT="${1:?new absolute output directory}"
[[ "$OUT" = /* && ! -e "$OUT" ]] || { echo "Use a new absolute directory" >&2; exit 1; }
(cd "$ROOT"; sha256sum -c evidence/source-bundles-sha256.txt)
mkdir -m 700 "$OUT"
mkdir "$OUT/bitcoin"
tar -xzf "$ROOT/sources/bitcoin-core-v32.1.tar.gz" --strip-components=1 -C "$OUT/bitcoin"
for p in epb-core-lab epb-core-cp21-overlay epb-core-cp22-overlay epb-core-cp23-overlay epb-core-cp28-overlay; do
 (cd "$OUT/bitcoin"; patch --batch --fuzz=0 --forward -p1 < "$ROOT/patches/$p.patch")
done
cp "$ROOT/reference/phase5/generated-regtest-identity.hpp" "$OUT/bitcoin/src/epb/regtest_identity.hpp"
mkdir "$OUT/bpqa"
unzip -q "$ROOT/sources/bpqa-project-v0.2.0.zip" -d "$OUT/bpqa"
(cd "$OUT/bitcoin"; find src -type f -print0 | sort -z | xargs -0 sha256sum) > "$OUT/cpp-source.sha256"
echo "Restored $(wc -l < "$OUT/cpp-source.sha256") C++ sources, public rehearsal header from CP28."
