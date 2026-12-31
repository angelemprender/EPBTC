#!/usr/bin/env bash
# Offline research-only tests. Requires CP07's source restoration and prior EPB build.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
if [[ -x "$ROOT/.toolchain/cargo/bin/cargo" ]]; then
    export RUSTUP_HOME="$ROOT/.toolchain/rustup" CARGO_HOME="$ROOT/.toolchain/cargo"
    export PATH="$CARGO_HOME/bin:$PATH"
fi
export CARGO_TARGET_DIR="$ROOT/.build/epb-sidecar-target"
mkdir -p "$ROOT/.build"
OUT="$(mktemp -d "$ROOT/phase3a-results.XXXXXX")"
cd "$ROOT/epb-sidecar"
cargo fmt --all -- --check
cargo test --offline --locked --release --all-targets 2>&1 | tee "$OUT/rust-tests.log"
cargo clippy --offline --locked --all-targets -- -D warnings 2>&1 | tee "$OUT/clippy.log"
cargo build --offline --locked --release --bin epb-policy-verify-lab 2>&1 | tee "$OUT/build-verifier.log"
cargo run --offline --locked --release --example phase3_vectors > "$OUT/vectors.json" 2> "$OUT/generate.log"
cd "$ROOT"
CXX="${CXX:-c++}"
"$CXX" -std=c++20 -O2 -Wall -Wextra -Wpedantic -Werror reference/phase3/wire_demo.cpp -o .build/phase3-wire-demo
"$CXX" -std=c++20 -O2 -Wall -Wextra -Wpedantic -Werror reference/phase3/worker_demo.cpp -o .build/phase3-worker-demo
"$CXX" -std=c++20 -O2 -Wall -Wextra -Wpedantic -Werror -isystem upstream/epb-core-lab/src -isystem .build/epb-core-lab/src reference/phase3/bitcoin_adapter_demo.cpp -Wl,--start-group .build/epb-core-lab/lib/libbitcoin_consensus.a .build/epb-core-lab/lib/libbitcoin_crypto.a .build/epb-core-lab/lib/libbitcoin_util.a .build/epb-core-lab/src/secp256k1/lib/libsecp256k1.a -Wl,--end-group -pthread -o .build/phase3-bitcoin-adapter
python3 scripts/test-phase3-policy.py --vectors "$OUT/vectors.json" --output "$OUT/cross-language.json" 2>&1 | tee "$OUT/cross-language.log"
(cd "$OUT"; find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 sha256sum > SHA256SUMS)
echo "Resultados: $OUT"
