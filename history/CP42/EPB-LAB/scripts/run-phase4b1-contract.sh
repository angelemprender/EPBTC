#!/usr/bin/env bash
# Offline test contract (requires original CP16 sources and libs from the build).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
CXX="${CXX:-c++}"
mkdir -p .build/phase4b1 evidence/phase4b1
"$CXX" -std=c++20 -O2 -Wall -Wextra -Wpedantic -Werror \
 -isystem upstream/epb-core-lab/src -isystem .build/epb-core-lab/src \
 reference/phase4/coinbase_contract_demo.cpp \
 -Wl,--start-group .build/epb-core-lab/lib/libbitcoin_consensus.a .build/epb-core-lab/lib/libbitcoin_crypto.a .build/epb-core-lab/lib/libbitcoin_util.a .build/epb-core-lab/src/secp256k1/lib/libsecp256k1.a -Wl,--end-group -pthread -o .build/phase4b1/coinbase-contract
python3 -B scripts/test-phase4b1-contract.py
