#!/usr/bin/env bash
# Resume ONLY the socket-dependent cases that could not be validated in checkpoint 03.
# Ordinary local Linux permissions required. No public node or external endpoint.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
BUILD="$ROOT/.build/bitcoin-baseline"
LOG="$ROOT/evidence"
if [[ -x "$ROOT/.toolchain/build-venv/bin/ctest" ]]; then export PATH="$ROOT/.toolchain/build-venv/bin:$PATH"; fi
PYTHON="${EPB_PYTHON:-python3}"
[[ -x "$BUILD/bin/bitcoind" && -x "$BUILD/bin/test_bitcoin" ]] || { echo 'Build exact original Bitcoin Core first.' >&2; exit 2; }
"$PYTHON" - <<'PYTEST'
import socket, tempfile
from pathlib import Path
import capnp, zmq
with tempfile.TemporaryDirectory(prefix='epb-local-') as tmp:
    with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as s:
        s.bind(str(Path(tmp)/'test.sock')); s.listen(1)
with socket.socket(socket.AF_NETLINK,socket.SOCK_RAW,socket.NETLINK_ROUTE):
    pass
print('Local socket preflight: PASS')
PYTEST
set +e
ctest --test-dir "$BUILD" -R '^(mptest|ipc_tests)$' --output-on-failure -j 2 2>&1 | tee "$LOG/bitcoin-pending-unit-tests.log"
rc=${PIPESTATUS[0]}
set -e
printf '%d\n' "$rc" > "$LOG/bitcoin-pending-unit-tests.exit"
(( rc == 0 )) || exit "$rc"
if ! grep -q '100% tests passed, 0 tests failed out of 2' "$LOG/bitcoin-pending-unit-tests.log"; then echo 'Expected two passed cases; gate remains open.' >&2; exit 3; fi
mkdir -p "$ROOT/.build/bitcoin-regtest-pending"
set +e
"$PYTHON" "$BUILD/test/functional/test_runner.py" --jobs=2 --tmpdirprefix="$ROOT/.build/bitcoin-regtest-pending" --combinedlogslen=100 --resultsfile="$LOG/bitcoin-pending-functional.csv" interface_ipc.py interface_ipc_cli.py interface_ipc_mining.py interface_zmq.py 2>&1 | tee "$LOG/bitcoin-pending-functional.log"
rc=${PIPESTATUS[0]}
set -e
printf '%d\n' "$rc" > "$LOG/bitcoin-pending-functional.exit"
(( rc == 0 )) || exit "$rc"
"$PYTHON" - "$LOG/bitcoin-pending-functional.csv" <<'PYTEST'
import csv, sys
with open(sys.argv[1], newline='') as f:
    rows=list(csv.DictReader(f))
required={'interface_ipc.py','interface_ipc_cli.py','interface_ipc_mining.py','interface_zmq.py'}
actual={r['test'].split()[0] for r in rows if r['test']!='ALL'}
if required-actual or any(r['status']!='Passed' for r in rows):
    raise SystemExit('Pending baseline not closed: absent, skipped or failed case')
print('Pending functional baseline passed; review all prior evidence before closing stage 03.')
PYTEST
