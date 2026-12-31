#!/usr/bin/env python3
"""Offline harness validation only. Never counts as live network checks."""
import argparse, copy, hashlib, importlib.util, json, pathlib, sys, tempfile
R=pathlib.Path(__file__).resolve().parent
def module(name,path):
    s=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
n=module("native_test",R/"test-network.py")
a=argparse.ArgumentParser();a.add_argument("--package",type=pathlib.Path,required=True);a.add_argument("--reference",type=pathlib.Path,required=True);a.add_argument("--results",type=pathlib.Path,required=True);args=a.parse_args()
w=module("reference_wire",args.reference)
checks=[];err=None
def ck(c,label):
    if not c:raise RuntimeError(label)
    checks.append({"check":label,"status":"PASS"});print("PASS",label,flush=True)
def main():
    m,p,g,roles=n.package(args.package)
    ck(m.GEN==g["genesis"] and hashlib.sha256(n.canon(p)).hexdigest()==m.PROFILE,"01_carga_y_validacion_integridad_CP28_exacto")
    ck(n.reward(p["economics"],1)==(4895100000,1050049950000,49950000) and n.reward(p["economics"],2,100000)==(4895200000,49950000,49950000),"02_calculo_coinbase_h1_y_comision")
    fixture=n.fixture(args.package)
    script=bytes.fromhex(fixture["scripts"][0]);dest=b"\x00\x20"+hashlib.sha256(b"\x51").digest()
    coin={"txid":bytes(range(32)).hex(),"vout":0,"amount":1000000,"height":101,"script":script}
    req=n.request(m.GEN,coin,102,dest,100000,[b""]*4)
    ck(n.pack(req)==w.pack(req) and n.tx(req)==w.bitcoin_tx(req),"03_serializacion_independiente_Wire_y_BTC")
    sig=n.fixture(args.package,"spend "+n.pack(req).hex())["witness"];req["witness"]=[bytes.fromhex(i) for i in sig]
    verdict=n.command([args.package/"bin/epb-policy-verify-lab"],n.pack(req))
    ck(verdict.returncode==0 and verdict.stdout==b"VALID\n" and n.tx(req)==w.bitcoin_tx(req),"04_firmador_de_ensayo_y_serializacion_con_worker_real")
    mutated=copy.deepcopy(req);s=bytearray(mutated["witness"][3]);s[0]^=1;mutated["witness"][3]=bytes(s)
    verdict=n.command([args.package/"bin/epb-policy-verify-lab"],n.pack(mutated))
    ck(verdict.returncode==2 and verdict.stdout==b"INVALID\n","05_alteracion_de_firma_detectada")
    with tempfile.TemporaryDirectory() as d:
        path=pathlib.Path(d);(path/"x").write_bytes(b"hello");(path/"SHA256SUMS").write_text(hashlib.sha256(b"hello").hexdigest()+"  x\n")
        n.verify_manifest(path);(path/"x").write_bytes(b"altered")
        try:n.verify_manifest(path)
        except RuntimeError:ck(True,"06_integridad_rechaza_archivo_alterado")
        else:raise RuntimeError("tamper not detected")
    with tempfile.TemporaryDirectory() as d:
        path=pathlib.Path(d)
        cmd=m.core_args(path,{"rpc_port":40001,"peers":[{"label":"epb-b.invalid"}]})
        ck("-chain="+m.SELECTOR in cmd and "-connect=epb-b.invalid:"+str(m.P2P_PORT) in cmd and "-listen=0" in cmd and "-proxy=unix:"+str(path/"p.sock") in cmd and "-dnsseed=0" in cmd,"07_parametros_privados_del_lanzador_CP28")
    # CP30 regressions: no timed inventory test with the clock frozen, then
    # reset all clocks and check every peer's mempool without short-circuit.
    t=n.Test(args.package,args.results);t.nodes=[pathlib.Path(x) for x in "abc"]
    calls=[]
    def rpc(node,method,*params):
        calls.append((node.name,method,params))
        if method=="getblockcount":return 100
        if method=="getblockchaininfo":return {"initialblockdownload":False}
        if method=="getrawmempool":return ["tx"] if node.name!="b" else []
        if method=="getmempoolinfo":return {"size":1}
        if method=="getpeerinfo":return []
    t.call=rpc
    try:t.mempool("tx")
    except RuntimeError:ck(not calls,"08_relay_requiere_verificar_reloj_real")
    else:raise RuntimeError("relay attempted without clock check")
    t.resume_realtime()
    ck(t.live_clock and calls[:3]==[(x,"setmocktime",(0,)) for x in "abc"] and t.meta["relay_clock"]["height"]==100,"09_reloj_real_restaurado_en_tres_nodos")
    def wait(pred,cap):
        assert not pred()
        raise RuntimeError("simulated relay timeout")
    t.wait=wait
    try:t.mempool("tx")
    except RuntimeError:
        ck(t.meta["relay_observations"][-1]["present"]=={"a":True,"b":False,"c":True},"10_diagnostico_de_relay_sin_ocultar_nodo_pendiente")
    else:raise RuntimeError("missing peer erroneously passed")
try:main();status="PASS"
except Exception as e:status="FAIL";err=type(e).__name__+": "+str(e);print(err,flush=True)
args.results.mkdir(mode=0o700,parents=True,exist_ok=False)
(args.results/"results.json").write_text(json.dumps({"status":status,"scope":"OFFLINE harness; not native network","expected_checks":10,"checks":checks,"error":err},indent=2)+"\n")
(args.results/"exit-code.txt").write_text("0\n" if status=="PASS" else "1\n")
print("HARNESS",status,len(checks),"/10; no live network",flush=True)
sys.exit(0 if status=="PASS" else 1)
