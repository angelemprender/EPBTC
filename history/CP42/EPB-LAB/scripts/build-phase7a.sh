#!/usr/bin/env bash
# Rebuild CP34 public-capable rehearsal binaries; never overwrite CP28/CP32.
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
 TMP="$(mktemp -d)";trap 'rm -rf "$TMP"' EXIT
 unzip -q sources/bpqa-project-v0.2.0.zip -d "$TMP"
 mv "$TMP/bpqa-project" upstream/bpqa
fi
export CARGO_TARGET_DIR="${CARGO_TARGET_DIR:-$ROOT/.build/phase7a-rust}"
cd epb-sidecar
args=(--release --locked --offline --features epb5-rehearsal --bin epb-peer-public-rehearsal --bin epb-discovery-public-rehearsal)
cargo build "${args[@]}"
cargo test "${args[@]}"
cargo clippy "${args[@]}" -- -D warnings
echo "Candidate: $CARGO_TARGET_DIR/release, no overwrite of distributed binaries."
