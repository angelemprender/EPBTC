#!/usr/bin/env python3
"""5C compile and offline integration checks. No listening socket or live chain."""
import argparse,copy,hashlib,importlib.util,json,os,pathlib,struct,subprocess,sys,tempfile
R=pathlib.Path(__file__).resolve().parents[1];D=R/"distribution/phase5c";B=D/"bin"
sys.path.insert(0,str(R/"distribution/phase5b"))
import genesis as G
A=argparse.ArgumentParser();A.add_argument("--package",type=pathlib.Path,default=D);A.add_argument("--output",type=pathlib.Path,default=R/"evidence/phase5c/offline-results.json");args=A.parse_args();D=args.package.resolve();B=D/"bin"
rows=[]
def ck(condition,name):
    if not condition:raise AssertionError(name)
    rows.append({"check":name,"status":"PASS"});print("PASS",name,flush=True)
def run(cmd,data=None,timeout=20):
    return subprocess.run([str(x) for x in cmd],input=data,capture_output=True,timeout=timeout)
def ok(cmd,data=None):
    c=run(cmd,data)
    if c.returncode:raise RuntimeError(c.stderr.decode(errors="replace"))
    return c.stdout
def verify_worker(name,data,code,old=False):
    b=R/"distribution/phase4d/bin" if old else B
    q=run([b/name],data)
    return q.returncode==code and q.stdout=={0:b"VALID\n",1:b"UNAVAILABLE\n",2:b"INVALID\n"}[code]
def hexh(x):return bytes.fromhex(x)
def prefix(b):return struct.pack(">I",len(b))+b
def main():
    G.check_hashes()
    p,g=G.verify_directory(R/"reference/phase5/rehearsal-public")
    ck(p["purpose"]=="rehearsal" and not p["public_launch"] and not p["value"],"Ceremonia CP27, tres pruebas híbridas y alcance sin valor")
    for t in ("bin","public","test-tools"):
        lines=(D/t/"SHA256SUMS").read_text().splitlines()
        files={x.name for x in (D/t).iterdir() if x.name!="SHA256SUMS"}
        vals={n:h for h,n in (l.split(maxsplit=1) for l in lines)}
        assert len(lines)==len(vals) and files==set(vals)
        assert all(hashlib.sha256((D/t/n).read_bytes()).hexdigest()==h for n,h in vals.items())
    ck(True,"Manifiestos de binarios y documentos públicos")
    ck(ok(["python3",D/"epb-node.py","verify"]).strip()==b"Binary integrity OK","Wrapper verifica el perfil compilado y ejecutables")
    v=dict(x.split("=",1) for x in ok([B/"epb-profile-probe"]).decode().splitlines())
    ck(v["hash"]==g["genesis"] and v["merkle"]==g["merkle"] and v["block"]==g["block_hex"] and v["profile"]==g["profile"],"C++ enlazado: génesis exacto, bytes, raíz Merkle y hash del perfil")
    ck(v["pow_valid"]=="1" and v["bits"]==g["bits"] and v["time"]==str(g["time"]) and v["nonce"]==str(g["nonce"]) and v["reward"]=="0","PoW de ensayo, timestamp, nonce y emisión cero")
    n=p["network_parameters"];c=p["consensus"]
    ck(all(v[k]==str(n[k]) for k in ("magic","rpc_port","p2p_port","datadir","base58_pubkey","base58_script","base58_secret","ext_pub","ext_secret")) and v["hrp"]==n["bech32_hrp"] and v["selector"]==p["core_chain_selector"] and v["selector_parses"]=="1","Identidad de red y selector nativos coinciden con perfil firmado")
    ck(all(v[k]=="0" for k in ("dns_seeds","fixed_seeds","snapshots")) and v["epb_lab"]=="1","Sin semillas públicas, snapshots ni red de producción")
    ck(v["pow_limit"]==c["pow_limit"] and v["spacing"]==str(c["target_spacing_seconds"]) and v["timespan"]==str(c["target_timespan_seconds"]) and v["interval"]==str(c["retarget_interval"]) and v["no_retarget"]==v["minimum_exception"]=="0","PoW retarget y límite de laboratorio coinciden con perfil")
    e=p["economics"]
    for s in [x for x in v if x.startswith("reward_")]:
        h=int(s[7:]);r=0 if h==0 else (e["initial_nominal_subsidy_polym"]>>(h//e["halving_interval"]))
        if 1<=h<=e["reserve_recovery_end_height_inclusive"]:r-=e["reserve_recovery_per_block_polym"]
        creator=r*e["creator_bps"]//10000 if 0<h<e["creator_end_height_exclusive"] else 0
        cust=r*e["custodian_bps"]//10000 if 0<h<e["custodian_end_height_exclusive"] else 0
        initial=e["creator_initial_allocation_polym"] if h==e["creator_initial_allocation_height"] else 0
        assert v[s]==f"{r-creator-cust},{creator},{cust},{initial}",s
    ck(v["halving"]==str(e["halving_interval"]),"11 alturas monetarias de frontera cotejadas con la ratificación")
    ck(all(b"32.1.0" in ok([B/x,"-version"]) for x in ("bitcoind","bitcoin-cli")),"Daemon C++ y cliente RPC arrancan en modo versión")
    with tempfile.TemporaryDirectory(prefix="epb28-offline-") as tmp:
        t=pathlib.Path(tmp)
        def deny(opts,msg):
            q=run([B/"bitcoind","-datadir="+tmp,*opts])
            assert q.returncode!=0 and msg.encode() in q.stderr,(opts,q.returncode,q.stderr)
        deny(["-chain=main"],"does not support public Bitcoin chains")
        deny(["-chain=test"],"does not support public Bitcoin chains")
        ck(True,"C++ rechaza cadenas Bitcoin públicas")
        deny(["-chain=epbtc-candidate","-proxy=0"],"one absolute Unix socket")
        deny(["-chain=epbtc-candidate","-proxy=127.0.0.1:1"],"one absolute Unix socket")
        ck(True,"C++ rechaza ausencia de proxy y proxy TCP")
        deny(["-chain=epbtc-candidate","-testactivationheight=bip34@100"],"candidate consensus profile cannot be overridden")
        ck(True,"No se permite sobreescribir activación de consenso")
        tunnel=B/"epb-tunnel-lab"
        for tag in ("A","B"):
            (t/(tag+".pub")).write_bytes(ok([tunnel,"keygen",t/(tag+".key")]))
        # Invalid port is intentional: no listening socket is attempted even with correct scope.
        def scoped(gen,ph,epoch):
            return run([tunnel,"accept-loop",t/"A.key",t/"B.pub",gen,ph,epoch,"0","0"])
        old=G.load(D.parent/"phase5b/cp22-genesis-fixture.json")
        for gg,pp,ep in [(old["genesis"],g["profile"],"1"),(g["genesis"],old["profile"],"1"),(g["genesis"],g["profile"],"2")]:
            q=scoped(gg,pp,ep);assert q.returncode!=0 and b"incompatible protocol version, network or policy" in q.stderr
        q=scoped(g["genesis"],g["profile"],"1");assert q.returncode!=0 and b"invalid input: port" in q.stderr,q.stderr
        ck(True,"Túnel Rust selecciona nuevo alcance; rechaza génesis, perfil y época ajenos antes de escuchar")
        # A no-peer configuration fails intentionally on non-absolute socket path (before any listener).
        cfg=t/"proxy.json";cfg.write_text(json.dumps({"socket":"relative.sock","local_key":str(t/"A.key"),"private_lan":False,"peers":[]}))
        q=run([B/"epb-peer-lab",cfg]);ck(q.returncode!=0 and b"absolute paths required" in q.stderr,"Proxy Rust ejecutable y configuración privada requerida")
    # Synthetic deterministic fixture, expressly NOT the random genesis state's beneficiaries.
    f=D/"test-tools/epb-4b3b-fixture";seed=json.loads(ok([f],b"").splitlines()[0])
    ctx=hexh(g["genesis"])+hexh(g["profile"])+hexh(g["genesis"])+struct.pack(">I",0)
    action=json.loads(ok([f],f"action {g['genesis']} 0 {seed['state']} designate 3 4\n".encode()).splitlines()[1])
    frame=b"EPBW\x01"+ctx+hexh(seed["state"])+hexh(action["state"])+prefix(hexh(action["action"]))
    ck(verify_worker("epb-succession-verify-lab",frame,0),"Worker de sucesión: acción híbrida sintética válida en perfil nuevo")
    ck(verify_worker("epb-succession-verify-lab",frame,1,old=True),"Worker CP23 no acepta frame del nuevo perfil")
    bad=bytearray(frame);bad[5+32]^=1
    ck(verify_worker("epb-succession-verify-lab",bytes(bad),1),"Worker de sucesión rechaza perfil ajeno")
    # Independent wire packer from historical reference; sign synthetic payment in candidate scope.
    spec=importlib.util.spec_from_file_location("wire",R/"scripts/test-phase3-policy.py");wire=importlib.util.module_from_spec(spec);spec.loader.exec_module(wire)
    r={"genesis":hexh(g["genesis"]),"height":101,"version":2,"lock":0,"selected":0,"inputs":[(bytes([0x42])*32,0,0xffffffff,100000,1,hexh(seed["scripts"][0]))],"outputs":[(90000,hexh(seed["scripts"][1]))],"witness":[b""]*4}
    signed=json.loads(ok([f],("spend "+wire.pack(r).hex()+"\n").encode()).splitlines()[1])
    r["witness"]=list(map(hexh,signed["witness"]));w=wire.pack(r)
    ck(verify_worker("epb-policy-verify-lab",w,0),"Worker de autorización: gasto híbrido sintético, alcance nuevo")
    ck(verify_worker("epb-policy-verify-lab",w,2,old=True),"Worker CP23 no acepta gasto del nuevo alcance")
    bad=copy.deepcopy(r);bad["genesis"]=hexh(old["genesis"])
    ck(verify_worker("epb-policy-verify-lab",wire.pack(bad),2),"Worker nuevo rechaza génesis anterior")
    bad=copy.deepcopy(r);a=bytearray(bad["witness"][3]);a[0]^=1;bad["witness"][3]=bytes(a)
    ck(verify_worker("epb-policy-verify-lab",wire.pack(bad),2),"Worker nuevo rechaza firma PQ modificada")
    return 0
err=None
try:rc=main()
except Exception as x:rc=1;err=str(x);print("FAIL",repr(x),flush=True)
args.output.parent.mkdir(parents=True,exist_ok=True);args.output.write_text(json.dumps({"status":"PASS" if rc==0 else "FAIL","scope":"offline 5C; no active node or sockets; synthetic workers","checks":rows,"error":err},indent=2)+"\n")
print(len(rows),"checks passed")
sys.exit(rc)
