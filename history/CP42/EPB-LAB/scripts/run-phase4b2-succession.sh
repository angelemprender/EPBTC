#!/usr/bin/env bash
# Offline CP18 successor experiment. No running nodes or production credentials.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
if [[ -x "$ROOT/.toolchain/cargo/bin/cargo" ]]; then
  export RUSTUP_HOME="$ROOT/.toolchain/rustup" CARGO_HOME="$ROOT/.toolchain/cargo"
  export PATH="$CARGO_HOME/bin:$PATH"
fi
export CARGO_TARGET_DIR="$ROOT/.build/epb-sidecar-target"
mkdir -p .build/phase4b2 evidence/phase4b2
(
 cd epb-sidecar
 rustfmt --edition 2021 --check examples/phase4b2_succession.rs ../reference/phase4/succession.rs
 cargo clippy --locked --offline --example phase4b2_succession -- -D warnings 2>&1 | tee ../evidence/phase4b2/clippy.log
 cargo run --locked --offline --release --example phase4b2_succession
) 2>&1 | tee evidence/phase4b2/rust-succession.log
"${CXX:-c++}" -std=c++20 -O2 -Wall -Wextra -Wpedantic -Werror \
  -isystem upstream/epb-core-lab/src -isystem .build/epb-core-lab/src \
  reference/phase4/succession_coinbase_demo.cpp \
  -Wl,--start-group .build/epb-core-lab/lib/libbitcoin_consensus.a .build/epb-core-lab/lib/libbitcoin_crypto.a .build/epb-core-lab/lib/libbitcoin_util.a .build/epb-core-lab/src/secp256k1/lib/libsecp256k1.a -Wl,--end-group -pthread -o .build/phase4b2/succession-coinbase
sed -n 's/^VECTOR //p' evidence/phase4b2/rust-succession.log | .build/phase4b2/succession-coinbase | tee evidence/phase4b2/cpp-coinbase.log
python3 -B scripts/check-phase4b2-evidence.py
