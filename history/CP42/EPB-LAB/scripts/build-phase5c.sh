#!/usr/bin/env bash
# Reproduce the private rehearsal, never a production genesis.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
if [[ -x .toolchain/build-venv/bin/cmake ]]; then export PATH="$ROOT/.toolchain/build-venv/bin:$PATH"; fi
if [[ -x .toolchain/cargo/bin/cargo ]]; then
  export RUSTUP_HOME="$ROOT/.toolchain/rustup" CARGO_HOME="$ROOT/.toolchain/cargo"
  export PATH="$CARGO_HOME/bin:$PATH"
fi
sha256sum -c evidence/source-bundles-sha256.txt
toolchain="${EPB_DEPENDS_TOOLCHAIN:-$(find "$ROOT/upstream/bitcoin-core/depends" -mindepth 2 -maxdepth 2 -name toolchain.cmake -print -quit 2>/dev/null || true)}"
[[ -f "$toolchain" ]] || { echo "Provide the existing pinned depends toolchain via EPB_DEPENDS_TOOLCHAIN"; exit 1; }
mkdir -p upstream .build
if [[ ! -d upstream/bpqa ]]; then
  TMP="$(mktemp -d)"
  trap 'rm -rf "$TMP"' EXIT
  unzip -q sources/bpqa-project-v0.2.0.zip -d "$TMP"
  mv "$TMP/bpqa-project" upstream/bpqa
fi
src="$ROOT/upstream/epb-core-cp28"; build="$ROOT/.build/epb-core-cp28"; out="$ROOT/.build/phase5c-package"
if [[ -e "$src" || -e "$out" ]]; then
  echo "CP28 source or package already exists; use a fresh reconstruction directory."
  exit 1
fi
mkdir -p "$src"
tar -xzf sources/bitcoin-core-v32.1.tar.gz --strip-components=1 -C "$src"
for p in epb-core-lab epb-core-cp21-overlay epb-core-cp22-overlay epb-core-cp23-overlay epb-core-cp28-overlay; do
 (cd "$src"; patch --batch --forward -p1 < "$ROOT/patches/$p.patch")
done
python3 -B scripts/prepare-phase5c-rehearsal.py --public reference/phase5/rehearsal-public --cpp "$src/src/epb/regtest_identity.hpp" --rust "$build/generated-rust"
for n in genesis_string.in genesis_array.in profile_string.in p2p_port.in; do
 cmp "$build/generated-rust/$n" "$ROOT/reference/phase5/$n"
done
cmp "$src/src/epb/regtest_identity.hpp" "$ROOT/reference/phase5/generated-regtest-identity.hpp"
cmake -S "$src" -B "$build" -G Ninja --toolchain "$toolchain" -DCMAKE_BUILD_TYPE=Release -DBUILD_GUI=OFF -DENABLE_IPC=ON -DWITH_ZMQ=ON -DBUILD_TESTS=OFF
cmake --build "$build" -j "${EPB_BUILD_JOBS:-3}" --target bitcoind bitcoin-cli
export CARGO_TARGET_DIR="${CARGO_TARGET_DIR:-$ROOT/.build/phase5c-rust}"
(cd epb-sidecar;cargo build --release --locked --offline --features epb5-rehearsal --bin epb-policy-verify-lab --bin epb-succession-verify-lab --bin epb-peer-lab --bin epb-tunnel-lab --bin epb-4b3b-fixture)
mkdir -p "$out/bin" "$out/test-tools"
cp "$build/bin/"{bitcoind,bitcoin-cli} "$out/bin/"
cp "$CARGO_TARGET_DIR/release/"{epb-policy-verify-lab,epb-succession-verify-lab,epb-peer-lab,epb-tunnel-lab} "$out/bin/"
cp "$CARGO_TARGET_DIR/release/epb-4b3b-fixture" "$out/test-tools/"
"${CXX:-c++}" -std=c++20 -O2 -ffunction-sections -fdata-sections -isystem "$src/src" -isystem "$build/src" reference/phase5/native_profile_probe.cpp -Wl,--gc-sections -Wl,--start-group "$build/lib/libbitcoin_common.a" "$build/lib/libbitcoin_consensus.a" "$build/lib/libbitcoin_crypto.a" "$build/lib/libbitcoin_util.a" "$build/lib/libbitcoin_clientversion.a" "$build/src/univalue/libunivalue.a" -Wl,--end-group -pthread -o "$out/bin/epb-profile-probe"
for n in epb-policy-verify-lab epb-succession-verify-lab; do
 sha256sum "$out/bin/$n" | cut -d' ' -f1 > "$out/bin/$n.sha256"
 chmod 600 "$out/bin/$n.sha256"
done
cp -r reference/phase5/rehearsal-public "$out/public"
cp -r distribution/phase5c/licenses "$out/"
cp distribution/phase5c/LEEME.md "$out/"
python3 -B scripts/prepare-phase5c-wrapper.py --output "$out/epb-node.py"
(cd "$out/bin";sha256sum * > SHA256SUMS)
(cd "$out/public";sha256sum * > SHA256SUMS)
(cd "$out/test-tools";sha256sum * > SHA256SUMS)
python3 -B scripts/test-phase5c-offline.py --package "$out" --output "$ROOT/.build/phase5c-rebuild-results.json"
echo "Reproducido en $out, no sobrescribe el candidato de CP28."
