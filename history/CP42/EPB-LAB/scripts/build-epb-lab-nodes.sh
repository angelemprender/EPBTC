#!/usr/bin/env bash
# Build two binaries from exact originals and the lab patch; no node is started.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
if [[ -n "${EPB_BUILD_VENV:-}" ]]; then export PATH="$EPB_BUILD_VENV/bin:$PATH"; fi
if [[ -x .toolchain/build-venv/bin/cmake ]]; then export PATH="$ROOT/.toolchain/build-venv/bin:$PATH"; fi
jobs="${EPB_BUILD_JOBS:-3}"
[[ "$jobs" =~ ^[1-9][0-9]*$ ]] || exit 2
"$ROOT/scripts/restore-epb-lab-sources.sh"
make -C upstream/bitcoin-core/depends -j "$jobs" NO_QT=1 NO_USDT=1 LOG=1
TOOLCHAIN=$(find "$ROOT/upstream/bitcoin-core/depends" -mindepth 2 -maxdepth 2 -name toolchain.cmake -print -quit)
[[ -f "$TOOLCHAIN" ]]
for variant in bitcoin-baseline epb-core-lab; do
    if [[ "$variant" == bitcoin-baseline ]]; then src=bitcoin-core; tests=ON; else src=epb-core-lab; tests=OFF; fi
    cmake -S "$ROOT/upstream/$src" -B "$ROOT/.build/$variant" -G Ninja --toolchain "$TOOLCHAIN" -DCMAKE_BUILD_TYPE=Release -DBUILD_GUI=OFF -DENABLE_IPC=ON -DWITH_ZMQ=ON -DBUILD_TESTS="$tests"
    cmake --build "$ROOT/.build/$variant" -j "$jobs"
done
mkdir -p .build/differential
"${CXX:-g++}" -std=c++20 -I upstream/epb-core-lab/src -I .build/epb-core-lab/src scripts/epb-rewards-differential.cpp -o .build/differential/rewards
