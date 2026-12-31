#!/usr/bin/env python3
"""Executes only the private EPBTC 3C lab on Linux x86-64. No install or public network."""
import argparse
import datetime as dt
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

ROOT=Path(__file__).resolve().parent
LAB=ROOT/"EPB-LAB"
SOURCE=LAB/"upstream/bitcoin-core"
BINARIES=[
    ".build/epb-core-lab/bin/bitcoind",
    ".build/epb-core-lab/bin/bitcoin-cli",
    ".build/bitcoin-baseline/bin/bitcoind",
    ".build/bitcoin-baseline/bin/bitcoin-cli",
    ".build/epb-sidecar-target/release/epb-sidecar",
    ".build/epb-sidecar-target/release/epb-policy-verify-lab",
    ".build/epb-sidecar-target/release/epb-policy-test-signer",
    ".build/epb-sidecar-target/release/epb-tunnel-lab",
]
EXPECTED={
    "three_independent_nodes_two_authenticated_links_three_read_only_observers",
    "native_unix_0600_and_both_zmq_transports_configured_on_each_node",
    "three_observers_reconcile_without_adapter_and_mature_history",
    "natural_three_node_reorg_crosses_suite3_activation_observers_agree",
    "original_migration_parent_child_reconfirmed_after_height_change",
    "native_tcp_and_unix_zmq_order_across_both_reorgs",
    "natural_reorg_crosses_retirement_evicts_old_creation_and_descendant_all_nodes",
    "real_zmq_adapter_triggers_unix_refresh_before_poll_fallback",
    "three_suite_mixed_payment_miner_C_no_observer_dependency_then_observer_catches_up",
    "canonical_full_chain_monetary_audit_every_reward_fee_and_utxo_amount",
    "original_bitcoin_private_regtest_distinct_genesis_and_bidirectional_block_rejection",
    "independent_final_proofs_journals_and_verifychain_all_three_nodes",
    "clean_shutdown_all_nodes_observers_and_no_external_peers",
}
ENV={k:v for k,v in os.environ.items() if not k.startswith(("BITCOIN","PYTHON","LD_"))}
ENV["PYTHONDONTWRITEBYTECODE"]="1"

def digest(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()

def require(ok,msg):
    if not ok:raise RuntimeError(msg)

def verify():
    manifest=ROOT/"SHA256SUMS"
    seen=set()
    for line in manifest.read_text().splitlines():
        sha,name=line.split("  ",1)
        rel=Path(name)
        require(not rel.is_absolute() and ".." not in rel.parts and name not in seen,"Ruta de manifiesto inválida")
        p=ROOT/rel
        require(p.is_file() and not p.is_symlink() and p.resolve().is_relative_to(ROOT) and digest(p)==sha,f"Integridad incorrecta: {name}")
        seen.add(name)
    require(all("EPB-LAB/"+name in seen for name in BINARIES),"Faltan binarios en el manifiesto")
    for name in BINARIES:
        p=LAB/name;p.chmod(p.stat().st_mode|stat.S_IXUSR)
    return f"{len(seen)} archivos verificados"

def preflight():
    rows=[]
    def check(name,fn):
        try:rows.append({"check":name,"status":"PASS","detail":str(fn() or "OK")})
        except Exception as exc:rows.append({"check":name,"status":"BLOCKED","detail":str(exc)})
    def test_socket(kind):
        with tempfile.TemporaryDirectory(prefix="epb-3c-pre-",dir="/tmp") as d:
            if kind=="UNIX":
                with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as s:
                    s.bind(str(Path(d)/"s"));s.listen(1)
            elif kind=="NETLINK":
                with socket.socket(socket.AF_NETLINK,socket.SOCK_RAW,socket.NETLINK_ROUTE):pass
            else:
                family=socket.AF_INET6 if kind=="TCPv6" else socket.AF_INET
                with socket.socket(family,socket.SOCK_STREAM) as s:
                    s.bind(("::1" if kind=="TCPv6" else "127.0.0.1",0));s.listen(1)
    def dependencies():
        versions={}
        for name in BINARIES:
            r=subprocess.run(["ldd",str(LAB/name)],capture_output=True,text=True,env=ENV,timeout=20)
            require(r.returncode==0 and "not found" not in r.stdout+r.stderr,f"{name}: {r.stdout+r.stderr}")
        for name in (BINARIES[0],BINARIES[2]):
            r=subprocess.run([str(LAB/name),"--version"],capture_output=True,text=True,env=ENV,timeout=20)
            require(r.returncode==0 and "v32.1" in r.stdout,f"{name}: versión inesperada")
            versions[name]=r.stdout.splitlines()[0]
        return versions
    def pyzmq():
        import zmq
        version=importlib.metadata.version("pyzmq")
        require(version=="27.1.0" and zmq.has("ipc"),f"pyzmq/IPC incompatible: {version}")
        return f"pyzmq {version}, libzmq {zmq.zmq_version()}, IPC anunciado"
    check("integridad_paquete",verify)
    if rows[-1]["status"]!="PASS":return rows
    check("plataforma",lambda:require(platform.system()=="Linux" and platform.machine()=="x86_64" and sys.version_info>=(3,12) and __debug__,"Se requiere Linux x86_64, Python >=3.12 y aserciones activas"))
    check("espacio_disponible",lambda:require(all(shutil.disk_usage(p).free>=2*1024**3 for p in (ROOT,"/tmp")),"Al menos 2 GiB libres en /tmp y en el paquete"))
    check("compatibilidad_binaria",dependencies)
    check("pyzmq",pyzmq)
    for kind in ("UNIX","NETLINK","TCPv4","TCPv6"):check(kind,lambda k=kind:test_socket(k))
    return rows

def no_default_route():
    # No cambia rutas, firewall, interfaces ni configuración del usuario.
    for f in ("-4","-6"):
        r=subprocess.run(["ip",f,"route","show","default"],capture_output=True,text=True,timeout=10,env=ENV)
        require(r.returncode==0 and not r.stdout.strip(),"Desconecte Wi-Fi/Ethernet/VPN antes de --run; no se verifica ausencia de ruta por defecto.")
    return True

def restore_source():
    with tarfile.open(LAB/"sources/bitcoin-core-v32.1.tar.gz") as t:
        if not SOURCE.exists():
            SOURCE.parent.mkdir(exist_ok=True)
            with tempfile.TemporaryDirectory(prefix=".source-",dir=SOURCE.parent) as d:
                t.extractall(d,filter="data")
                (Path(d)/"bitcoin-core").rename(SOURCE)
        for m in t:
            if not m.isfile():continue
            p=SOURCE.parent/m.name
            require(p.is_file() and not p.is_symlink() and p.resolve().is_relative_to(SOURCE),"Fuente ausente o ajena al árbol original")
            with t.extractfile(m) as f:
                require(hashlib.file_digest(f,"sha256").hexdigest()==digest(p),f"Fuente modificada: {m.name}")

def launch(cmd,log,timeout=1800):
    print("Ejecutando:",log.stem,flush=True)
    with log.open("w",encoding="utf-8") as out:
        child=subprocess.Popen(cmd,stdout=out,stderr=subprocess.STDOUT,env=ENV,cwd=LAB,start_new_session=True)
        try:
            code=child.wait(timeout=timeout)
        except (subprocess.TimeoutExpired,KeyboardInterrupt):
            try:os.killpg(child.pid,signal.SIGTERM)
            except ProcessLookupError:pass
            try:child.wait(timeout=15)
            except subprocess.TimeoutExpired:
                os.killpg(child.pid,signal.SIGKILL);child.wait()
            raise
        finally:
            # Clean up any child still present even if the harness exited early.
            try:os.killpg(child.pid,signal.SIGTERM)
            except ProcessLookupError:pass
            else:
                import time
                time.sleep(1)
                try:os.killpg(child.pid,signal.SIGKILL)
                except ProcessLookupError:pass
                require(code!=0 if "code" in locals() else True,"Quedaban procesos del laboratorio tras salir del ejecutor")
    print("Código de salida:",code,flush=True)
    return code

def accept(path):
    r=json.loads((path/"result.json").read_text())
    checks=r["checks"];d=r["details"]
    require(r["status"]=="PASS" and len(checks)==len(EXPECTED) and {x["name"] for x in checks}==EXPECTED and all(x["status"]=="PASS" for x in checks),"Faltan comprobaciones o hay fallos")
    require(r.get("not_production") is True and d.get("final_height")==272 and d.get("utxos")==834 and d.get("utxo_amount_polym")==2408640000000,"Estado final inesperado")
    require(d["proof_count_final"]==24 and d["live_nodes"]==3 and d["authenticated_link_pairs"]==2 and d["no_public_peers"] is True and d["node_and_bridge_pids_unchanged"] is True,"Coherencia o topología inesperada")
    require(d["activation_reorg"]["ancestor"]==249 and d["retirement_reorg"]["ancestor"]==268,"Ancestros inesperados")
    require(d["monetary_totals_polym"]["fees"]==100000 and d["monetary_totals_polym"]["issuance"]==2408640000000,"Contabilidad inesperada")
    require(d["observer_transport"]=="native UNIX IPC, ZMQ TCP and UNIX, real notification adapter","No se admiten pipes como alternativa nativa")
    hashes=d["binaries"]
    for field,rel in {"node":BINARIES[0],"worker":BINARIES[5],"tunnel":BINARIES[7],"observer_native":BINARIES[4],"signer":BINARIES[6],"original_bitcoin":BINARIES[2]}.items():
        require(hashes[field]==digest(LAB/rel),"Binario no coincide: "+field)
    # Independently re-check the saved event recording against every claimed transition.
    sys.path.insert(0,str(LAB/"scripts"))
    from phase3c_native import has_transition
    records={}
    for line in (path/"zmq-events.jsonl").read_text().splitlines():
        e=json.loads(line);records.setdefault((e["node"],e["transport"]),[]).append(e)
    labels={"initial_history":6,"activation_reorg":4,"retirement_reorg":4,"last_block":6}
    require(set(d["native_event_verification"])==set(labels),"Faltan etapas de ZMQ")
    for label,count in labels.items():
        rows=d["native_event_verification"][label]
        expected_pairs={(n,t) for n in ("A","B","C")[:count//2] for t in ("tcp","unix")}
        require(len(rows)==count and {(x["node"],x["transport"]) for x in rows}==expected_pairs,"Faltan protocolos")
        for x in rows:
            e=records[(x["node"],x["transport"])]
            want=[tuple(p) for p in x["expected"]]
            require(has_transition(e,want,x["tip"]),f"Evento ausente: {label}")
            require(len(want)==(5 if label.endswith("_reorg") else 1),"Número de eventos inesperado")
    a=d["native_adapter"]
    require(a["elapsed_since_before_payment_seconds"]<100 and a["fallback_seconds"]==120 and a["result"]["changed"] is True and a["result"]["known_ancestor"]==271,"Adaptador no acreditado")
    return {"checks":len(checks),"final_height":d["final_height"],"utxos":d["utxos"],"proofs":24,"native_event_paths":sum(labels.values()),"native_transport":d["observer_transport"],"binaries":hashes}

def write_report(output,report):
    # Only logs and JSON evidence are produced; no datadirs, RPC cookies, signers or keys.
    (output/"RESUMEN.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n")
    entries=sorted(p for p in output.rglob("*") if p.is_file() and not p.is_symlink())
    require(all(p.suffix in {".json",".jsonl",".log",".txt"} for p in entries),"Archivo no esperado en evidencias")
    # Remove user's path from diagnostic logs only. Never modify cryptographic values.
    for p in entries:
        if p.suffix==".log":
            s=p.read_text(errors="replace").replace(str(ROOT),"<PAQUETE>").replace(str(Path.home()),"<HOME>")
            p.write_text(s)
    (output/"SHA256SUMS").write_text("".join(f"{digest(p)}  {p.relative_to(output)}\n" for p in entries))
    archive=output.with_suffix(".zip")
    with zipfile.ZipFile(archive,"w",compression=zipfile.ZIP_DEFLATED) as z:
        for p in [*entries,output/"SHA256SUMS"]:z.write(p,str(p.relative_to(output)))
    with zipfile.ZipFile(archive) as z:
        require(z.testzip() is None,"ZIP de resultados incorrecto")
    print("ESTADO:",report["status"],"\nRESULTADOS:",archive,flush=True)

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--run",action="store_true",help="Ejecutar en laboratorio sin ruta por defecto. Por defecto solo preflight.")
    args=ap.parse_args()
    os.umask(0o077)
    output=ROOT/f"EPBTC_RESULTADOS_3C_{dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')}"
    output.mkdir()
    report={"phase":"3C","source_checkpoint":15,"mode":"run" if args.run else "preflight","status":"BLOCKED","platform":platform.system(),"arch":platform.machine(),"python":platform.python_version(),"libc":platform.libc_ver(),"preflight":[],"tests":[]}
    try:
        report["preflight"]=preflight()
        for r in report["preflight"]:print(f'{r["check"]}: {r["status"]} — {r["detail"]}',flush=True)
        require(len(report["preflight"])==9 and all(r["status"]=="PASS" for r in report["preflight"]),"Preflight no aprobado. No se ejecutó la red.")
        if not args.run:
            report["status"]="PREFLIGHT_PASS";return 0
        report["offline_default_route_check"]=no_default_route()
        restore_source()
        code=launch([sys.executable,str(LAB/"scripts/test-phase3c-helpers.py")],output/"helper-tests.log",60)
        report["tests"].append({"name":"helper-tests","exit":code})
        require(code==0,"Fallaron pruebas auxiliares")
        report["status"]="FAIL"
        code=launch([sys.executable,str(LAB/"scripts/test-phase3c-native.py"),"--out",str(output/"native")],output/"native.log",1800)
        report["tests"].append({"name":"native","exit":code})
        require(code==0,"Fallo de prueba nativa; se conservaron resultados")
        report["acceptance"]=accept(output/"native")
        report["status"]="PASS"
        return 0
    except (Exception,KeyboardInterrupt) as e:
        report["error"]=f"{type(e).__name__}: {e}"
        print(report["error"],file=sys.stderr)
        return 1 if report["status"]=="FAIL" else 2
    finally:
        write_report(output,report)
if __name__=="__main__":
    sys.exit(main())
