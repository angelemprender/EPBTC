#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
if [[ -x .toolchain/cargo/bin/cargo ]]; then
  export RUSTUP_HOME="$ROOT/.toolchain/rustup" CARGO_HOME="$ROOT/.toolchain/cargo"
  export PATH="$CARGO_HOME/bin:$PATH"
fi
sha256sum -c evidence/source-bundles-sha256.txt
if [[ ! -d upstream/bpqa ]]; then
  mkdir -p upstream
  TMP="$(mktemp -d)"
  trap 'rm -rf -- "$TMP"' EXIT
  unzip -q sources/bpqa-project-v0.2.0.zip -d "$TMP"
  mv "$TMP/bpqa-project" upstream/bpqa
fi
export CARGO_TARGET_DIR="${CARGO_TARGET_DIR:-$ROOT/.build/phase5b-rust}"
(cd epb-sidecar;cargo build --release --locked --offline --features epb4-testnet --bin epb-role-ceremony --bin epb-genesis-ceremony --bin epb-genesis-mine)
mkdir -p .build/phase5b/bin
cp "$CARGO_TARGET_DIR/release/"{epb-role-ceremony,epb-genesis-ceremony,epb-genesis-mine} .build/phase5b/bin/
(cd .build/phase5b/bin;sha256sum epb-role-ceremony epb-genesis-ceremony epb-genesis-mine > SHA256SUMS)
cp distribution/phase5b/*.{py,json,md,txt} .build/phase5b/
echo "Rebuild: .build/phase5b (no sobrescribe el binario distribuido)"
