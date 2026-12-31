#!/usr/bin/env bash
# Official upstream checks, using only isolated regtest fixtures.
# Run AFTER original Bitcoin Core has built successfully; no public nodes.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
BUILD="$ROOT/.build/bitcoin-baseline"
LOG="$ROOT/evidence"
mkdir -p "$LOG" "$ROOT/.build/bitcoin-regtest"
if [[ -x "$ROOT/.toolchain/build-venv/bin/ctest" ]]; then
  export PATH="$ROOT/.toolchain/build-venv/bin:$PATH"
fi
PYTHON="${EPB_PYTHON:-python3}"
# Pin external upstream script vectors to the same commit as the lab evidence.
"$ROOT/scripts/fetch-qa-assets.sh"
export DIR_UNIT_TEST_DATA="$ROOT/.build/qa-assets"
for exe in bitcoind bitcoin-cli test_bitcoin; do
  [[ -x "$BUILD/bin/$exe" ]] || { echo "Missing build product: $exe" >&2; exit 2; }
done
"$PYTHON" -c 'import capnp, zmq; print("pycapnp:", capnp.__version__, "pyzmq:", zmq.__version__)' | tee "$LOG/bitcoin-functional-python.log"
"$BUILD/bin/bitcoind" --version > "$LOG/bitcoin-node-version.log"
sha256sum "$BUILD/bin/bitcoind" "$BUILD/bin/bitcoin-cli" "$BUILD/bin/test_bitcoin" > "$LOG/bitcoin-bin-sha256.txt"
set +e
ctest --test-dir "$BUILD" --output-on-failure -j 2 2>&1 | tee "$LOG/bitcoin-unit-tests.log"
unit_status=${PIPESTATUS[0]}
set -e
printf '%d\n' "$unit_status" > "$LOG/bitcoin-unit-tests.exit"
(( unit_status == 0 )) || exit "$unit_status"
if grep -Eq '^[[:space:]]*[0-9]+/[0-9]+.*(Skipped|Not Run)' "$LOG/bitcoin-unit-tests.log"; then
  echo 'A CTest case was not executed; baseline gate remains open.' >&2
  exit 3
fi
# Targeted upstream functional tests match the project interfaces; functional
# tests are additional to CTest, not a repeated run of an equivalent suite.
set +e
"$PYTHON" "$BUILD/test/functional/test_runner.py" --jobs=2 --tmpdirprefix="$ROOT/.build/bitcoin-regtest" --combinedlogslen=100 --resultsfile="$LOG/bitcoin-functional-results.csv" \
  interface_ipc.py interface_ipc_cli.py interface_ipc_mining.py interface_zmq.py \
  feature_block.py feature_segwit.py feature_taproot.py interface_rpc.py \
  2>&1 | tee "$LOG/bitcoin-functional-tests.log"
func_status=${PIPESTATUS[0]}
set -e
printf '%d\n' "$func_status" > "$LOG/bitcoin-functional-tests.exit"
(( func_status == 0 )) || exit "$func_status"
# Upstream runner regards skips as non-failures; this baseline gate does not.
"$PYTHON" - "$LOG/bitcoin-functional-results.csv" <<'PYTEST'
import csv, sys
with open(sys.argv[1], newline='') as f:
    results = list(csv.DictReader(f))
required = {"interface_ipc.py", "interface_ipc_cli.py", "interface_ipc_mining.py", "interface_zmq.py", "feature_block.py", "feature_segwit.py", "feature_taproot.py", "interface_rpc.py"}
actual = {r['test'].split()[0] for r in results if r['test'] != 'ALL'}
if required - actual or any(r['status'] != 'Passed' for r in results):
    print(f"Gate not closed: absent={sorted(required - actual)}, non-passed={[r['test'] for r in results if r['status'] != 'Passed']}", file=sys.stderr)
    sys.exit(3)
print(f"Functional baseline passed: {len(results)-1} upstream variants")
PYTEST
