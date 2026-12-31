#!/usr/bin/env sh
set -eu
cargo fmt --all -- --check
cargo clippy --workspace --all-targets --locked -- -D warnings
cargo test --workspace --all-targets --locked
cargo build -p bpqa-cli --locked
cargo run -p bpqa-cli --example documents --locked
cargo run -p bpqa-cli --example updates --locked
python3 scripts/interop_check.py --binary target/debug/bpqa
