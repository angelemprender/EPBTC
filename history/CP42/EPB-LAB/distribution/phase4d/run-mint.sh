#!/usr/bin/env bash
set -uo pipefail
cd "$(dirname "$0")"
stamp="$(date -u +%Y%m%dT%H%M%SZ)-$$"
result="EPBTC_RESULTADOS_4D_$stamp"
mkdir -m 700 "$result"
{ uname -sm;python3 --version;ldd --version|head -1;(cd bin;sha256sum -c SHA256SUMS); } >"$result/preflight.log" 2>&1
if ! (cd bin;sha256sum -c SHA256SUMS);then echo "Integrity failure; no executable run";exit 1;fi
chmod 755 bin/bitcoind bin/bitcoin-cli bin/epb-peer-lab bin/epb-tunnel-lab bin/epb-policy-verify-lab bin/epb-succession-verify-lab
chmod 600 bin/*.sha256
for b in bin/bitcoind bin/bitcoin-cli bin/epb-peer-lab;do ldd "$b" >>"$result/preflight.log" 2>&1;done
python3 test-installed.py --results "$result/network" >"$result/test-run.log" 2>&1
rc=$?
printf '%s\n' "$rc" >"$result/exit-code.txt"
python3 - "$result" <<'PY'
import pathlib,sys,hashlib,zipfile
p=pathlib.Path(sys.argv[1]);files=sorted(x for x in p.rglob('*') if x.is_file())
(p/'SHA256SUMS').write_text(''.join(hashlib.sha256(x.read_bytes()).hexdigest()+'  '+str(x.relative_to(p))+'\n' for x in files))
with zipfile.ZipFile(str(p)+'.zip','w',zipfile.ZIP_DEFLATED) as z:
 for x in sorted(p.rglob('*')):
  if x.is_file():z.write(x,str(x))
print('Results:',str(p)+'.zip')
PY
tail -n 8 "$result/test-run.log"
echo "Exit code: $rc. Send the ZIP of results only; no private keys or wallet data."
exit "$rc"
