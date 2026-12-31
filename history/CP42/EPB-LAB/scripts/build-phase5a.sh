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
export CARGO_TARGET_DIR="${CARGO_TARGET_DIR:-$ROOT/.build/phase5a-rust}"
(cd epb-sidecar;cargo build --release --locked --offline --features epb4-testnet --bin epb-role-ceremony)
mkdir -p .build/phase5a/bin
cp "$CARGO_TARGET_DIR/release/epb-role-ceremony" .build/phase5a/bin/
(cd .build/phase5a/bin;sha256sum epb-role-ceremony > SHA256SUMS)
cp distribution/phase5a/ceremony.py .build/phase5a/
echo "Rebuild: .build/phase5a (no sobrescribe el binario distribuido)"
