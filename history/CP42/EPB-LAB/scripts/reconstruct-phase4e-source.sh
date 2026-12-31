#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OUT="${1:?Indique un nuevo directorio absoluto de salida}"
[[ "$OUT" = /* && ! -e "$OUT" ]] || { echo "Use una ruta absoluta que no exista." >&2; exit 1; }
mkdir -m 700 "$OUT"
(cd "$ROOT";sha256sum -c evidence/source-bundles-sha256.txt)
TMP="$(mktemp -d)"
trap 'rm -rf -- "$TMP"' EXIT
tar -xzf "$ROOT/sources/bitcoin-core-v32.1.tar.gz" --strip-components=1 -C "$TMP"
cd "$TMP"
for p in epb-core-lab.patch epb-core-cp21-overlay.patch epb-core-cp22-overlay.patch; do
  patch --batch --fuzz=0 -p1 < "$ROOT/patches/$p"
done > "$OUT/cp22-patches-replay.log"
find src -type f -print0 | sort -z | xargs -0 sha256sum > "$OUT/cp22-source.sha256"
patch --batch --fuzz=0 -p1 < "$ROOT/patches/epb-core-cp23-overlay.patch" > "$OUT/cp23-overlay-replay.log"
find src -type f -print0 | sort -z | xargs -0 sha256sum > "$OUT/cp23-source.sha256"
diff -u "$OUT/cp22-source.sha256" "$OUT/cp23-source.sha256" > "$OUT/cp22-cp23-source-diff.txt" || test "$?" = 1
python3 - "$OUT" <<'PY'
import pathlib,sys
p=pathlib.Path(sys.argv[1])
def read(n):return {f:h for h,f in (x.split(maxsplit=1) for x in (p/n).read_text().splitlines())}
a,b=read('cp22-source.sha256'),read('cp23-source.sha256')
assert sorted(k for k in a.keys()|b.keys() if a.get(k)!=b.get(k))==['src/init.cpp','src/net.cpp']
print('PASS: únicamente init.cpp y net.cpp difieren; no es una recompilación.')
PY
