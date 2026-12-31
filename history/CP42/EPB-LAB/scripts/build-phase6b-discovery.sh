#!/usr/bin/env bash
# Rebuild the new private discovery executable only; never overwrite distributed binaries.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
sha256sum -c evidence/source-bundles-sha256.txt
if [[ -x .toolchain/cargo/bin/cargo ]]; then
  export CARGO_HOME="$ROOT/.toolchain/cargo" RUSTUP_HOME="$ROOT/.toolchain/rustup"
  export PATH="$CARGO_HOME/bin:$PATH"
fi
if [[ ! -d upstream/bpqa ]]; then
  mkdir -p upstream
  TMP="$(mktemp -d)"
  trap 'rm -rf "$TMP"' EXIT
  unzip -q sources/bpqa-project-v0.2.0.zip -d "$TMP"
  mv "$TMP/bpqa-project" upstream/bpqa
fi
export CARGO_TARGET_DIR="${CARGO_TARGET_DIR:-$ROOT/.build/phase6b-discovery}"
cd epb-sidecar
cargo build --release --locked --offline --features epb5-rehearsal --bin epb-discovery-lab
cargo test --release --locked --offline --features epb5-rehearsal --bin epb-discovery-lab
cargo clippy --release --locked --offline --features epb5-rehearsal --bin epb-discovery-lab -- -D warnings
echo "Candidate output: $CARGO_TARGET_DIR/release/epb-discovery-lab"
