#!/usr/bin/env python3
"""Ejecutor privado de cuatro pruebas originales pendientes, sin alterar sus fuentes."""
import argparse
import configparser
import datetime
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import shutil
import signal
import socket
import stat
import subprocess
import sys
import tarfile
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parent
LAB = ROOT / "EPB-LAB"
SOURCE = LAB / "upstream" / "bitcoin-core"
BASE = LAB / ".build" / "bitcoin-baseline"
BINARIES = [
    ".build/bitcoin-baseline/bin/bitcoin",
    ".build/bitcoin-baseline/bin/bitcoin-node",
    ".build/bitcoin-baseline/bin/bitcoind",
    ".build/bitcoin-baseline/bin/bitcoin-cli",
    ".build/epb-core-lab/bin/bitcoind",
    ".build/epb-core-lab/bin/bitcoin-cli",
    ".build/epb-sidecar-target/release/epb-sidecar",
]
CASES = ["interface_ipc.py", "interface_ipc_mining.py", "interface_zmq.py"]
ENV = {k:v for k,v in os.environ.items() if not k.startswith("BITCOIN") and k not in {"PYTHONPATH", "PYTHONHOME", "LD_PRELOAD", "LD_LIBRARY_PATH"}}
def digest(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()
def verify():
    for line in (ROOT/"SHA256SUMS").read_text().splitlines():
        sha, name = line.split("  ", 1)
        p = ROOT / name
        if not p.is_file() or p.is_symlink() or digest(p) != sha:
            raise ValueError(f"Integridad incorrecta: {name}")
    for rel in BINARIES:
        p=LAB/rel
        p.chmod(p.stat().st_mode | stat.S_IXUSR)
def preflight():
    rows=[]
    def check(name, fn):
        try:
            result=fn()
            rows.append({"check":name,"status":"PASS","detail":str(result or "OK")})
        except Exception as e:
            rows.append({"check":name,"status":"BLOCKED","detail":str(e)})
    def require(ok, why):
        if not ok: raise RuntimeError(why)
    def test_socket(kind):
        with tempfile.TemporaryDirectory(prefix="epb-sock-") as d:
            if kind=="UNIX":
                with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as s:
                    s.bind(str(Path(d)/"s")); s.listen(1)
            elif kind=="NETLINK":
                with socket.socket(socket.AF_NETLINK,socket.SOCK_RAW,socket.NETLINK_ROUTE): pass
            else:
                family=socket.AF_INET6 if kind=="TCPv6" else socket.AF_INET
                with socket.socket(family,socket.SOCK_STREAM) as s:
                    s.bind(("::1" if kind=="TCPv6" else "127.0.0.1",0)); s.listen(1)
    def imports():
        import capnp, zmq
        versions={p:importlib.metadata.version(p) for p in ("pycapnp","pyzmq")}
        require(versions=={"pycapnp":"2.2.1","pyzmq":"27.1.0"},f"Versiones distintas: {versions}")
        return versions
    def linked():
        for rel in BINARIES:
            p=LAB/rel
            r=subprocess.run(["ldd",str(p)],capture_output=True,text=True,env=ENV,timeout=20)
            if r.returncode or "not found" in (r.stdout+r.stderr): raise RuntimeError(f"{rel}: {r.stdout+r.stderr}")
        return "Dependencias del cargador presentes"
    check("integridad_paquete",verify)
    if rows[-1]["status"]!="PASS": return rows
    check("plataforma", lambda:require(platform.system()=="Linux" and platform.machine()=="x86_64" and sys.version_info >= (3,12), "Requiere Linux x86_64 y Python >=3.12"))
    check("espacio_disponible",lambda:require(shutil.disk_usage(ROOT).free>=2*1024**3 and shutil.disk_usage("/tmp").free>=2*1024**3,"Al menos 2 GiB libres en carpeta y /tmp"))
    check("dependencias_binarias",linked)
    check("dependencias_python",imports)
    for kind in ("UNIX","NETLINK","TCPv4","TCPv6"): check(kind,lambda k=kind:test_socket(k))
    return rows
def no_default_route():
    # No cambia configuraciones: la desconexión física queda bajo control del usuario.
    for flag in ("-4","-6"):
        r=subprocess.run(["ip",flag,"route","show","default"],capture_output=True,text=True,env=ENV,timeout=10)
        if r.returncode or r.stdout.strip(): raise RuntimeError("No se verifica desconexión de red; desconecte Wi-Fi/Ethernet/VPN y vuelva a intentar.")
def restore_source():
    bundle=LAB/"sources/bitcoin-core-v32.1.tar.gz"
    with tarfile.open(bundle) as t:
        if not SOURCE.exists():
            SOURCE.parent.mkdir(exist_ok=True)
            with tempfile.TemporaryDirectory(prefix=".source-",dir=SOURCE.parent) as d:
                t.extractall(d,filter="data"); (Path(d)/"bitcoin-core").rename(SOURCE)
        # Cada archivo de origen se compara con el bundle fijado, incluidos tests y esquemas.
        for m in t:
            if not m.isfile(): continue
            p=SOURCE.parent/m.name
            if p.is_symlink() or not p.is_file(): raise ValueError(f"Fuente ausente o sustituida: {m.name}")
            with t.extractfile(m) as f:
                if hashlib.file_digest(f,"sha256").hexdigest()!=digest(p):
                    raise ValueError(f"Fuente modificada: {m.name}")
def launch(cmd, log, timeout=1800):
    print("Ejecutando:",log.stem,flush=True)
    with log.open("w",encoding="utf-8") as out:
        with subprocess.Popen(cmd,stdout=out,stderr=subprocess.STDOUT,env=ENV,cwd=LAB,start_new_session=True) as child:
            try: rc=child.wait(timeout=timeout)
            except (subprocess.TimeoutExpired,KeyboardInterrupt):
                os.killpg(child.pid,signal.SIGTERM)
                try: child.wait(timeout=15)
                except subprocess.TimeoutExpired:
                    os.killpg(child.pid,signal.SIGKILL);child.wait()
                raise
    print(f"  Código de salida: {rc}",flush=True)
    return rc
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run",action="store_true",help="Ejecutar sólo los cuatro casos privados; desconectar red antes")
    args=parser.parse_args()
    os.umask(0o077)
    stamp=datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    output=ROOT/f"EPBTC_RESULTADOS_MINT_{stamp}"
    output.mkdir()
    report={"mode":"run" if args.run else "preflight","platform":platform.system(),"arch":platform.machine(),"python":platform.python_version(),"libc":platform.libc_ver(),"preflight":[],"tests":[],"status":"BLOCKED"}
    rc=2
    try:
        report["preflight"]=preflight()
        for row in report["preflight"]:
            print(f'{row["check"]}: {row["status"]} — {row["detail"]}',flush=True)
        if any(r["status"]!="PASS" for r in report["preflight"]):
            raise RuntimeError("Preflight no aprobado. No se ejecutaron pruebas.")
        if not args.run:
            report["status"]="PREFLIGHT_PASS";rc=0
            return rc
        no_default_route()
        restore_source()
        cfg=configparser.ConfigParser()
        cfg.read(ROOT/"config-original.ini")
        cfg["environment"]["SRCDIR"]=str(SOURCE)
        cfg["environment"]["BUILDDIR"]=str(BASE)
        cfg["environment"]["RPCAUTH"]=str(SOURCE/"share/rpcauth/rpcauth.py")
        with tempfile.TemporaryDirectory(prefix="epb-pending-") as tmp:
            work=Path(tmp)
            config=work/"config.ini"
            with config.open("w") as f:cfg.write(f)
            for case in CASES:
                label=case.removesuffix(".py")
                datadir=work/label
                code=launch([sys.executable,str(SOURCE/"test/functional"/case),f"--configfile={config}",f"--cachedir={work/'cache'}",f"--tmpdir={datadir}"],output/f"{label}.log")
                framework=datadir/"test_framework.log"
                if framework.is_file(): shutil.copyfile(framework,output/f"{label}.framework.log")
                status="PASS" if code==0 else "SKIPPED" if code==77 else "FAIL"
                # No contabilizar como completa una ejecución ZMQ que omitió UNIX o IPv6.
                log_text=(output/f"{label}.log").read_text(errors="replace").lower()
                if status=="PASS" and case=="interface_zmq.py" and ("skipping ipc test" in log_text or "skipping ipv6 test" in log_text):
                    status="PARTIAL"
                report["tests"].append({"name":case,"exit":code,"status":status})
            label="epb-regtest-full"
            code=launch([sys.executable,str(LAB/"scripts/test-epb-regtest.py"),"--full","--output",str(output/f"{label}.json")],output/f"{label}.log")
            result_file=output/f"{label}.json"
            result=json.loads(result_file.read_text()) if result_file.is_file() else {}
            all_pass=(code==0 and result.get("status")=="PASS" and result.get("details",{}).get("full_local_interfaces") is True and len(result.get("tests",[]))==13 and all(r.get("status")=="PASS" for r in result["tests"]))
            report["tests"].append({"name":"test-epb-regtest.py --full","exit":code,"status":"PASS" if all_pass else "FAIL","checks":len(result.get("tests",[]))})
        if len(report["tests"])==4 and all(t["status"]=="PASS" for t in report["tests"]):
            report["status"]="PASS";rc=0
        else:
            report["status"]="FAIL";rc=1
        return rc
    except (Exception,KeyboardInterrupt) as exc:
        report["error"]=f"{type(exc).__name__}: {exc}"
        print(report["error"],file=sys.stderr)
        return 2
    finally:
        (output/"RESUMEN.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n")
        entries=sorted(p for p in output.iterdir() if p.is_file())
        (output/"SHA256SUMS").write_text("".join(f"{digest(p)}  {p.name}\n" for p in entries))
        archive=output.with_suffix(".zip")
        with zipfile.ZipFile(archive,"w",compression=zipfile.ZIP_DEFLATED) as z:
            for p in sorted(output.iterdir()):
                if p.is_file(): z.write(p,p.name)
        print("ESTADO:",report["status"],"\nRESULTADOS:",archive,flush=True)
if __name__=="__main__":
    sys.exit(main())
