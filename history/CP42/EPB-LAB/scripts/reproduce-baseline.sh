#!/usr/bin/env bash
# Local laboratory only. No network deployment. Set up pinned toolchains first.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
python3 -m unittest discover -s tests -v
if [[ ! -d upstream/bitcoin-core || ! -d upstream/bpqa ]]; then
  echo 'Unpack the source archives under upstream/bitcoin-core and upstream/bpqa first.' >&2
  exit 2
fi
if [[ -x .toolchain/cargo/bin/cargo ]]; then
  export RUSTUP_HOME="$ROOT/.toolchain/rustup" CARGO_HOME="$ROOT/.toolchain/cargo"
  export PATH="$ROOT/.toolchain/cargo/bin:$PATH"
fi
if [[ -x .toolchain/build-venv/bin/cmake ]]; then export PATH="$ROOT/.toolchain/build-venv/bin:$PATH"; fi
export CARGO_BUILD_JOBS="${CARGO_BUILD_JOBS:-4}" CARGO_TARGET_DIR="$ROOT/.build/bpqa-target"
command -v cargo >/dev/null && command -v cmake >/dev/null && command -v ninja >/dev/null
(cd upstream/bpqa; sha256sum -c SOURCE_MANIFEST.sha256; cargo fmt --all -- --check; cargo clippy --workspace --all-targets --locked -- -D warnings; cargo test --workspace --all-targets --locked; cargo build -p bpqa-cli --release --locked; cargo run -p bpqa-cli --example documents --locked; cargo run -p bpqa-cli --example updates --locked; python3 scripts/interop_check.py --binary "$CARGO_TARGET_DIR/release/bpqa")
(cd upstream/bitcoin-core; make -C depends -j 3 NO_QT=1 NO_USDT=1 LOG=1)
TOOLCHAIN=$(find "$ROOT/upstream/bitcoin-core/depends" -mindepth 2 -maxdepth 2 -name toolchain.cmake -print -quit)
[[ -n "$TOOLCHAIN" ]]
cmake -S "$ROOT/upstream/bitcoin-core" -B "$ROOT/.build/bitcoin-baseline" -G Ninja --toolchain "$TOOLCHAIN" -DCMAKE_BUILD_TYPE=Release -DBUILD_GUI=OFF -DENABLE_IPC=ON -DWITH_ZMQ=ON -DBUILD_TESTS=ON
cmake --build "$ROOT/.build/bitcoin-baseline" -j "${EPB_BUILD_JOBS:-4}"
"$ROOT/scripts/test-bitcoin-baseline.sh"
