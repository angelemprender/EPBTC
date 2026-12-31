#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
if [[ -x "$ROOT/.toolchain/cargo/bin/cargo" ]]; then export RUSTUP_HOME="$ROOT/.toolchain/rustup" CARGO_HOME="$ROOT/.toolchain/cargo"; export PATH="$CARGO_HOME/bin:$PATH"; fi
export CARGO_TARGET_DIR="$ROOT/.build/epb-sidecar-target"
cd "$ROOT/epb-sidecar"
cargo fmt --all -- --check
cargo test --locked --all-targets
cargo clippy --locked --all-targets -- -D warnings
cargo build --locked --release
