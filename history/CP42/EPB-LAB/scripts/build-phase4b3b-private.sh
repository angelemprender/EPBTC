#!/usr/bin/env bash
# Rebuild independent CP21 regtest from CP16 pinned source + CP21 overlay.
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
src="$ROOT/upstream/epb-core-cp21"
if [[ ! -d "$src" ]]; then
  mkdir "$src"
  tar -xzf sources/bitcoin-core-v32.1.tar.gz --strip-components=1 -C "$src"
  (cd "$src";patch --batch -p1 < "$ROOT/patches/epb-core-lab.patch";patch --batch -p1 < "$ROOT/patches/epb-core-cp21-overlay.patch")
else
  (cd "$src";patch --batch --dry-run -R -p1 < "$ROOT/patches/epb-core-cp21-overlay.patch")
fi
toolchain=$(find "$ROOT/upstream/bitcoin-core/depends" -mindepth 2 -maxdepth 2 -name toolchain.cmake -print -quit)
[[ -f "$toolchain" ]] || { echo "Missing existing pinned depends toolchain"; exit 1; }
cmake -S "$src" -B "$ROOT/.build/epb-core-cp21" -G Ninja --toolchain "$toolchain" -DCMAKE_BUILD_TYPE=Release -DBUILD_GUI=OFF -DENABLE_IPC=ON -DWITH_ZMQ=ON -DBUILD_TESTS=OFF
cmake --build "$ROOT/.build/epb-core-cp21" -j "${EPB_BUILD_JOBS:-3}" --target bitcoind bitcoin-cli
export CARGO_TARGET_DIR="$ROOT/.build/phase4b3b-rust"
(cd epb-sidecar;cargo build --release --locked --offline --features epb4-regtest --bin epb-policy-verify-lab --bin epb-succession-verify-lab --bin epb-4b3b-fixture)
mkdir -p "$ROOT/.build/phase4b3b/bin"
cp "$ROOT/.build/epb-core-cp21/bin/"{bitcoind,bitcoin-cli} "$ROOT/.build/phase4b3b/bin/"
cp "$CARGO_TARGET_DIR/release/"{epb-policy-verify-lab,epb-succession-verify-lab,epb-4b3b-fixture} "$ROOT/.build/phase4b3b/bin/"
for n in epb-policy-verify-lab epb-succession-verify-lab;do sha256sum "$ROOT/.build/phase4b3b/bin/$n" | cut -d' ' -f1 > "$ROOT/.build/phase4b3b/bin/$n.sha256";chmod 600 "$ROOT/.build/phase4b3b/bin/$n.sha256";done
