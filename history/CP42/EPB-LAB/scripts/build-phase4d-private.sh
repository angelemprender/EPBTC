#!/usr/bin/env bash
# Rebuild CP23 private transport from CP16 pinned source + CP21, CP22 and CP23 overlays.
# No existing upstream or runtime is overwritten. Requires locally present dependencies.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
if [[ -x .toolchain/build-venv/bin/cmake ]]; then export PATH="$ROOT/.toolchain/build-venv/bin:$PATH"; fi
if [[ -x .toolchain/cargo/bin/cargo ]]; then
  export RUSTUP_HOME="$ROOT/.toolchain/rustup" CARGO_HOME="$ROOT/.toolchain/cargo"
  export PATH="$CARGO_HOME/bin:$PATH"
fi
sha256sum -c evidence/source-bundles-sha256.txt
src="$ROOT/upstream/epb-core-cp23"
if [[ ! -d "$src" ]]; then
  mkdir "$src"
  tar -xzf sources/bitcoin-core-v32.1.tar.gz --strip-components=1 -C "$src"
  (cd "$src";patch --batch -p1 < "$ROOT/patches/epb-core-lab.patch";patch --batch -p1 < "$ROOT/patches/epb-core-cp21-overlay.patch";patch --batch -p1 < "$ROOT/patches/epb-core-cp22-overlay.patch";patch --batch -p1 < "$ROOT/patches/epb-core-cp23-overlay.patch")
else
  (cd "$src";patch --batch --dry-run -R -p1 < "$ROOT/patches/epb-core-cp23-overlay.patch")
fi
toolchain=$(find "$ROOT/upstream/bitcoin-core/depends" -mindepth 2 -maxdepth 2 -name toolchain.cmake -print -quit)
[[ -f "$toolchain" ]] || { echo "Missing existing pinned depends toolchain"; exit 1; }
cmake -S "$src" -B "$ROOT/.build/epb-core-cp23" -G Ninja --toolchain "$toolchain" -DCMAKE_BUILD_TYPE=Release -DBUILD_GUI=OFF -DENABLE_IPC=ON -DWITH_ZMQ=ON -DBUILD_TESTS=OFF
cmake --build "$ROOT/.build/epb-core-cp23" -j "${EPB_BUILD_JOBS:-3}" --target bitcoind bitcoin-cli
export CARGO_TARGET_DIR="$ROOT/.build/phase4d-rust"
(cd epb-sidecar;cargo build --release --locked --offline --features epb4-testnet --bin epb-policy-verify-lab --bin epb-succession-verify-lab --bin epb-4b3b-fixture --bin epb-tunnel-lab --bin epb-peer-lab)
mkdir -p "$ROOT/.build/phase4d/bin"
cp "$ROOT/.build/epb-core-cp23/bin/"{bitcoind,bitcoin-cli} "$ROOT/.build/phase4d/bin/"
cp "$CARGO_TARGET_DIR/release/"{epb-policy-verify-lab,epb-succession-verify-lab,epb-4b3b-fixture,epb-tunnel-lab,epb-peer-lab} "$ROOT/.build/phase4d/bin/"
for n in epb-policy-verify-lab epb-succession-verify-lab;do sha256sum "$ROOT/.build/phase4d/bin/$n" | cut -d' ' -f1 > "$ROOT/.build/phase4d/bin/$n.sha256";chmod 600 "$ROOT/.build/phase4d/bin/$n.sha256";done

