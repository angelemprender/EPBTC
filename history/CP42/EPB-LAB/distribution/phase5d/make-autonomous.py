#!/usr/bin/env python3
"""Embed precisely the CP28 rehearsal package, test runner and reference."""
import argparse,base64,hashlib,io,pathlib,zipfile
R=pathlib.Path(__file__).resolve().parents[2]
p=argparse.ArgumentParser();p.add_argument("--output",type=pathlib.Path,required=True);a=p.parse_args()
root=R/"distribution/phase5c";d=R/"distribution/phase5d"
files={}
for f in sorted(root.rglob("*")):
    if f.is_file():files["node/"+f.relative_to(root).as_posix()]=f
for n in ("test-network.py","selftest-harness.py"):files[n]=d/n
files["reference-wire.py"]=R/"scripts/test-phase3-policy.py"
buf=io.BytesIO()
with zipfile.ZipFile(buf,"w",zipfile.ZIP_DEFLATED,compresslevel=6) as z:
    for n,f in files.items():z.write(f,n)
raw=buf.getvalue();digest=hashlib.sha256(raw).hexdigest()
runner='''#!/bin/bash
# EPBTC CP30 - native 5D corrected relay clock; offline payload, no sudo, no Docker, no external downloads.
set -euo pipefail
command -v python3 >/dev/null || { echo "Se requiere Python 3."; exit 1; }
D="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
exec python3 - "$D" "${BASH_SOURCE[0]}" "$@" <<'PYEND'
import argparse,base64,datetime,hashlib,io,json,os,pathlib,platform,secrets,signal,subprocess,sys,tempfile,zipfile
os.umask(0o077)
root=pathlib.Path(sys.argv[1]);self=pathlib.Path(sys.argv[2]).resolve()
a=argparse.ArgumentParser(description="EPBTC 5D - prueba privada, sin valor; sin minado definitivo")
a.add_argument("--self-test",action="store_true",help="solo validacion offline del guion, no cuenta como prueba de red")
args=a.parse_args(sys.argv[3:])
if sys.platform!="linux" or platform.machine()!="x86_64":raise SystemExit("Se requiere Linux x86_64 (Mint recomendado)")
with self.open("rb") as f:
 for line in f:
  if line.rstrip(b"\\r\\n")==b"# EPB5D_PAYLOAD":break
 else:raise SystemExit("Payload ausente")
 b=bytearray()
 for line in f:
  if line.rstrip(b"\\r\\n")==b"EPB5D_END":break
  b.extend(line.strip())
 else:raise SystemExit("Payload incompleto")
raw=base64.b64decode(b,validate=True)
if hashlib.sha256(raw).hexdigest()!=PAYLOAD_HASH:raise SystemExit("Payload alterado")
runid=datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")+"-"+secrets.token_hex(3)
name=("EPBTC_AUTOPRUEBA_5D_" if args.self_test else "EPBTC_RESULTADOS_5D_")+runid
with tempfile.TemporaryDirectory(prefix="epb5d-pkg-") as tmp:
 p=pathlib.Path(tmp)
 with zipfile.ZipFile(io.BytesIO(raw)) as z:
  if sorted(z.namelist())!=NAMES:raise SystemExit("Lista inesperada de archivos")
  for n in z.namelist():
   q=p/n; q.parent.mkdir(parents=True,exist_ok=True);q.write_bytes(z.read(n))
 for n in NAMES:
  if n.startswith("node/bin/") or n.startswith("node/test-tools/"):
   if pathlib.Path(n).name!="SHA256SUMS" and not n.endswith(".sha256"):(p/n).chmod(0o700)
 out=root/name
 cmd=[sys.executable,"-B",str(p/("selftest-harness.py" if args.self_test else "test-network.py")),"--package",str(p/"node"),"--results",str(out)]
 if args.self_test:cmd+=["--reference",str(p/"reference-wire.py")]
 proc=subprocess.Popen(cmd)
 try:rc=proc.wait()
 except KeyboardInterrupt:
  print("Interrupcion solicitada: esperando limpieza de los procesos de ensayo...",flush=True)
  if proc.poll() is None:proc.send_signal(signal.SIGINT)
  rc=proc.wait()
 if not out.is_dir():raise SystemExit("No se pudo iniciar la prueba; copia el error de terminal")
 allowed={"results.json","exit-code.txt","error.log"}|{f"{n}{i}-supervisor.log" for n in "abc" for i in (1,2)}|{f"{n}-{l}.log" for n in "abc" for l in ("core","proxy")}
 files=sorted(out.iterdir())
 if any(q.name not in allowed or not q.is_file() or q.is_symlink() for q in files):raise SystemExit("Contenido inesperado; no se empaqueta")
 result=json.loads((out/"results.json").read_text())
 if not args.self_test:
  if result["status"]=="PASS" and (len(result["checks"])!=20 or rc!=0):raise SystemExit("Estado inconsistente")
 manifest="".join(hashlib.sha256(q.read_bytes()).hexdigest()+"  "+q.name+"\\n" for q in files)
 (out/"SHA256SUMS").write_text(manifest)
 dest=root/(name+".zip")
 with zipfile.ZipFile(dest,"x",zipfile.ZIP_DEFLATED) as z:
  for f in files+[out/"SHA256SUMS"]:z.write(f,name+"/"+f.name)
 with zipfile.ZipFile(dest) as z:
  if z.testzip() is not None:raise SystemExit("ZIP invalid")
 print("ENVIA SOLO:",dest,flush=True)
 sys.exit(rc)
PYEND
: <<'EPB5D_END'
# EPB5D_PAYLOAD
'''
# JS and shell quoting cannot alter these exact source constants.
runner=runner.replace("PAYLOAD_HASH",repr(digest)).replace("NAMES",repr(sorted(files)))
# Restrict substitutions to the literal name list; references are repeated harmlessly.
a.output.parent.mkdir(parents=True,exist_ok=True)
a.output.write_text(runner+base64.encodebytes(raw).decode()+"EPB5D_END\n");a.output.chmod(0o755)
print("Payload",len(raw),"bytes",digest,"files",len(files),"script",a.output.stat().st_size,"bytes")
