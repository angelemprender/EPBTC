#!/usr/bin/env bash
# Reproduce CP20 candidate using the already compiled CP16 libraries. No running node.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
if [[ -x "$ROOT/.toolchain/cargo/bin/cargo" ]]; then
  export RUSTUP_HOME="$ROOT/.toolchain/rustup" CARGO_HOME="$ROOT/.toolchain/cargo"
  export PATH="$CARGO_HOME/bin:$PATH"
fi
export CARGO_TARGET_DIR="$ROOT/.build/epb-sidecar-target"
mkdir -p .build/phase4b3a evidence/phase4b3a
(
 cd epb-sidecar
 rustfmt --edition 2021 --config skip_children=true --check ../reference/phase4/carrier.rs src/bin/epb-succession-verify-lab.rs examples/phase4b3a_carrier.rs
 cargo clippy --locked --offline --bin epb-succession-verify-lab --example phase4b3a_carrier -- -D warnings
) > evidence/phase4b3a/clippy.log 2>&1
(cd epb-sidecar && cargo build --locked --offline --release --bin epb-succession-verify-lab) > evidence/phase4b3a/rust-build.log 2>&1
(cd epb-sidecar && cargo run --locked --offline --release --example phase4b3a_carrier) > evidence/phase4b3a/rust-fixture.log 2>&1
grep -v '^FIXTURE ' evidence/phase4b3a/rust-fixture.log
cp "$CARGO_TARGET_DIR/release/epb-succession-verify-lab" .build/phase4b3a/
sha256sum .build/phase4b3a/epb-succession-verify-lab | cut -d' ' -f1 > .build/phase4b3a/epb-succession-verify-lab.sha256
chmod 600 .build/phase4b3a/epb-succession-verify-lab.sha256
"${CXX:-c++}" -std=c++20 -O2 -Wall -Wextra -Wpedantic -Werror \
  -isystem upstream/epb-core-lab/src -isystem .build/epb-core-lab/src \
  reference/phase4/carrier_demo.cpp \
  -Wl,--start-group .build/epb-core-lab/lib/libbitcoin_consensus.a .build/epb-core-lab/lib/libbitcoin_crypto.a .build/epb-core-lab/lib/libbitcoin_util.a .build/epb-core-lab/src/secp256k1/lib/libsecp256k1.a -Wl,--end-group -pthread -o .build/phase4b3a/carrier-demo > evidence/phase4b3a/native-build.log 2>&1
sed -n 's/^FIXTURE //p' evidence/phase4b3a/rust-fixture.log | .build/phase4b3a/carrier-demo .build/phase4b3a/epb-succession-verify-lab | tee evidence/phase4b3a/native-carrier.log
python3 -B scripts/check-phase4b3a-evidence.py | tee evidence/phase4b3a/worker-protocol.log
