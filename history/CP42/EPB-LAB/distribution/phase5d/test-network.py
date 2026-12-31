#!/usr/bin/env python3
"""CP30: finite native UNIX private-chain integration, corrected relay clock; all assets valueless.
Does not access existing nodes/wallets, Internet, production or final genesis.
"""
import argparse, copy, hashlib, importlib.util, json, os, pathlib
import platform, secrets, signal, socket, stat, struct, subprocess, sys, tempfile, time, traceback
from decimal import Decimal

R=pathlib.Path(__file__).resolve().parent
def require(cond,msg):
    if not cond:raise RuntimeError(msg)
def load(path):return json.loads(path.read_text())
def sha(x):return hashlib.sha256(x).digest()
def canon(v):return json.dumps(v,sort_keys=True,separators=(",",":"),ensure_ascii=True).encode()
def ui(name,**data):print(json.dumps({"check":name,**data},ensure_ascii=False),flush=True)
def u32(n):return struct.pack(">I",n)
def u64(n):return struct.pack(">q",n)
def blob(x):return u32(len(x))+x
def compact(n):
    if n<253:return bytes([n])
    if n<=65535:return b"\xfd"+struct.pack("<H",n)
    if n<=0xffffffff:return b"\xfe"+struct.pack("<I",n)
    return b"\xff"+struct.pack("<Q",n)
def vb(x):return compact(len(x))+x
def pack(req):
    return (b"EPB3\x01"+req["genesis"]+u32(req["height"])+struct.pack(">i",req["version"])+u32(req["lock"])+u32(req["selected"])+u32(len(req["inputs"]))+
        b"".join(t+u32(v)+u32(s)+u64(a)+u32(h)+blob(p) for t,v,s,a,h,p in req["inputs"])+u32(len(req["outputs"]))+
        b"".join(u64(a)+blob(p) for a,p in req["outputs"])+b"".join(blob(w) for w in req["witness"]))
def tx(req):
    return (struct.pack("<i",req["version"])+b"\x00\x01"+compact(len(req["inputs"]))+
        b"".join(t[::-1]+struct.pack("<I",v)+b"\x00"+struct.pack("<I",s) for t,v,s,*_ in req["inputs"])+
        compact(len(req["outputs"]))+b"".join(struct.pack("<q",a)+vb(p) for a,p in req["outputs"])+
        b"".join(compact(len(req["witness"]))+b"".join(vb(w) for w in req["witness"]) if i==req["selected"] else b"\x00" for i in range(len(req["inputs"])))+
        struct.pack("<I",req["lock"]))
def request(gen,coin,height,dest,fee,witness):
    return {"genesis":bytes.fromhex(gen),"height":height,"version":2,"lock":0,"selected":0,
        "inputs":[(bytes.fromhex(coin["txid"]),coin["vout"],0xffffffff,coin["amount"],coin["height"],coin["script"])],
        "outputs":[(coin["amount"]-fee,dest)],"witness":witness}
def reward(e,h,fee=0):
    if h==0:return (0,0,0)
    normal=(e["initial_nominal_subsidy_polym"]>>(h//e["halving_interval"]))
    if e["reserve_recovery_start_height"]<=h<=e["reserve_recovery_end_height_inclusive"]:normal-=e["reserve_recovery_per_block_polym"]
    p=normal*e["creator_bps"]//10000 if h<e["creator_end_height_exclusive"] else 0
    c=normal*e["custodian_bps"]//10000 if h<e["custodian_end_height_exclusive"] else 0
    return normal-p-c+fee,p+(e["creator_initial_allocation_polym"] if h==e["creator_initial_allocation_height"] else 0),c
def polym(n):
    x=Decimal(str(n))*100_000_000
    require(x==x.to_integral_value(),"non-integer amount");return int(x)
def verify_manifest(root):
    fields={}
    for l in (root/"SHA256SUMS").read_text().splitlines():
        h,n=l.split(maxsplit=1)
        require(len(h)==64 and all(c in "0123456789abcdef" for c in h) and pathlib.Path(n).name==n and n not in fields,"invalid manifest")
        q=root/n;require(q.is_file() and not q.is_symlink() and sha(q.read_bytes()).hex()==h,"integrity "+n)
        fields[n]=h
    require(set(fields)=={x.name for x in root.iterdir() if x.name!="SHA256SUMS"},"unexpected manifest files")
    return fields
def package(path):
    for name in ("bin","public","test-tools"):verify_manifest(path/name)
    spec=importlib.util.spec_from_file_location("epb_launcher",path/"epb-node.py")
    m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);m.verify()
    profile=load(path/"public/profile.json");g=load(path/"public/genesis.json")
    a=load(path/"public/reward-addresses.json")
    require(profile["purpose"]=="rehearsal" and profile["value"] is False and profile["public_launch"] is False,"not rehearsal")
    require(profile["network_parameters"]["dns_seeds"]==[] and profile["network_parameters"]["fixed_seeds"]==[],"unexpected seeds")
    require(sha(canon(profile)).hex()==m.PROFILE==g["profile"] and g["genesis"]==m.GEN and g["bits"]=="207fffff","rehearsal identity mismatch")
    require(set(a["reward_addresses"])=={"01","02"} and a["purpose"]=="rehearsal","wrong roles")
    return m,profile,g,a
def command(args,data=None,timeout=25):
    return subprocess.run([str(a) for a in args],input=data,capture_output=True,timeout=timeout)
def fixture(path,line=None):
    q=command([path/"test-tools/epb-4b3b-fixture"],line.encode()+b"\n" if line is not None else b"")
    require(q.returncode==0,"test-only signer failed")
    out=[json.loads(l) for l in q.stdout.splitlines()]
    require(len(out)==(2 if line is not None else 1) and (line is None or "error" not in out[-1]),"invalid fixture")
    return out[-1]
def recv_exact(s,n):
    data=b""
    while len(data)<n:
        a=s.recv(n-len(data))
        if not a:raise RuntimeError("SOCKS reply truncated")
        data+=a
    return data

class Test:
    def __init__(self,path,E):
        self.path=path;self.E=E;self.rows=[];self.children=[];self.logs=[];self.running={};self.used=set()
        self.tmp=None;self.nodes=[];self.m=None;self.meta={};self.error=None;self.live_clock=False
    def ck(self,name,**kw):
        self.rows.append({"check":name,"status":"PASS",**kw});ui(name,status="PASS",**kw)
    def port(self):
        for _ in range(100):
            with socket.socket() as s:
                s.bind(("127.0.0.1",0));n=s.getsockname()[1]
            if n not in self.used and n!=self.m.P2P_PORT:self.used.add(n);return n
        raise RuntimeError("cannot reserve local test port")
    def raw(self,n,cmd,*args,timeout=30):return self.m.rpc(n,self.m.config(n),cmd,*args,timeout=timeout)
    def call(self,n,cmd,*args,timeout=30):
        out=self.raw(n,cmd,*args,timeout=timeout);return json.loads(out,parse_float=Decimal) if out else None
    def tip(self,n):return self.raw(n,"getbestblockhash")
    def height(self,n):return self.call(n,"getblockcount")
    def count(self,n):return sum(p.get("version",0)>0 for p in self.call(n,"getpeerinfo"))
    def wait(self,fn,cap=70):
        end=time.monotonic()+cap;last=None
        while time.monotonic()<end:
            for n,q in self.running.items():
                if q.poll() is not None:raise RuntimeError("supervisor stopped: "+n.name)
            try:
                if fn():return
            except (OSError,subprocess.SubprocessError,ValueError) as e:last=type(e).__name__
            time.sleep(.25)
        raise RuntimeError("timeout; last transient error="+str(last))
    def synced(self,expected):self.wait(lambda:all(self.tip(n)==expected for n in self.nodes),100)
    def connections(self):
        A,B,C=self.nodes;self.wait(lambda:tuple(self.count(n) for n in (A,B,C))==(1,2,1),100)
    def start(self,n,tag):
        f=(self.E/(tag+"-supervisor.log")).open("w");self.logs.append(f)
        q=subprocess.Popen([sys.executable,"-B",str(self.path/"epb-node.py"),"run",str(n)],stdout=f,stderr=subprocess.STDOUT,start_new_session=True)
        self.children.append(q);self.running[n]=q
        self.wait(lambda:self.raw(n,"getblockhash",0)==self.m.GEN,50)
        self.call(n,"setmocktime",0)  # Real clock from startup; no long clock jump.
    def stop(self,n):
        q=self.running.pop(n,None)
        if q is None:return
        self.halt(q)
    def halt(self,q):
        if q.poll() is None:
            q.terminate()
            try:q.wait(timeout=35)
            except subprocess.TimeoutExpired:
                os.killpg(q.pid,signal.SIGTERM)
                try:q.wait(timeout=10)
                except subprocess.TimeoutExpired:os.killpg(q.pid,signal.SIGKILL);q.wait()
        # Every supervisor starts a new, dedicated process group.
        try:os.killpg(q.pid,0)
        except ProcessLookupError:return
        os.killpg(q.pid,signal.SIGTERM)
        for _ in range(30):
            try:os.killpg(q.pid,0)
            except ProcessLookupError:return
            time.sleep(.1)
        try:os.killpg(q.pid,signal.SIGKILL)
        except ProcessLookupError:return
    def mine(self,n,k,script):
        d=self.call(n,"getdescriptorinfo","raw("+script.hex()+")")["descriptor"]
        ids=self.call(n,"generatetodescriptor",k,d,timeout=90)
        require(len(ids)==k,"partial mining")
        return ids
    def coin(self,n,block,script):
        b=self.call(n,"getblock",block,2);t=b["tx"][0]
        out=[o for o in t["vout"] if o["scriptPubKey"]["hex"]==script.hex()]
        require(len(out)==1,"expected exactly one relevant output")
        o=out[0]
        return {"amount":polym(o["value"]),"txid":t["txid"],"vout":o["n"],"height":b["height"],"script":script}
    def block_economics(self,n,b,miner,fee=0):
        obj=self.call(n,"getblock",b,2);h=obj["height"]
        expected=reward(self.e,h,fee)
        outputs=[polym(o["value"]) for o in obj["tx"][0]["vout"]]
        require(tuple(self.coin(n,b,s)["amount"] for s in (miner,*self.roles))==expected,"coinbase payout incorrect")
        require(sum(outputs)==sum(expected),"unexpected issuance")
        state="6a4d9001"+self.g["state"]
        require(sum(o["scriptPubKey"]["hex"]==state and polym(o["value"])==0 for o in obj["tx"][0]["vout"])==1,"carrier state incorrect")
        return expected
    def utxo_equal(self):
        x=[self.call(n,"gettxoutsetinfo",timeout=60) for n in self.nodes]
        counts=[(v["height"],v["bestblock"],v["txouts"],polym(v["total_amount"]),v["hash_serialized_3"]) for v in x]
        require(len(set(counts))==1,"UTXO commitment mismatch")
        return counts[0]
    def resume_realtime(self):
        # GetTime in net_processing.cpp is mockable: a fixed clock prevents
        # periodic transaction inventory announcements. Assert real time again
        # before relay (already enabled on every startup, avoiding a jump).
        require(not self.live_clock,"clock already resumed")
        for n in self.nodes:self.call(n,"setmocktime",0)
        self.live_clock=True
        self.meta["relay_clock"]={"mode":"system_time","setmocktime":0,
                                 "height":self.height(self.nodes[0]),"startup_mode":"system_time",
                                 "nodes":[n.name for n in self.nodes]}
        for n in self.nodes:
            require(self.call(n,"getblockchaininfo")["initialblockdownload"] is False,
                    "node unexpectedly in IBD on realtime transition: "+n.name)
    def relay_snapshot(self,tid,seen):
        # No additional traffic or admission privileges, only read-only RPC.
        out={"txid":tid,"present":dict(seen),"nodes":{}}
        for n in self.nodes:
            try:
                peers=self.call(n,"getpeerinfo")
                out["nodes"][n.name]={"mempool_size":self.call(n,"getmempoolinfo")["size"],
                    "peers":[{"id":p.get("id"),"relaytxes":p.get("relaytxes"),
                        "sent":{k:v for k,v in p.get("bytessent_per_msg",{}).items() if k in ("inv","getdata","tx")},
                        "received":{k:v for k,v in p.get("bytesrecv_per_msg",{}).items() if k in ("inv","getdata","tx")}}
                        for p in peers]}
            except Exception as exc:
                out["nodes"][n.name]={"error":type(exc).__name__}
        self.meta.setdefault("relay_observations",[]).append(out)
    def mempool(self,tid):
        require(self.live_clock,"relay requires verified real-clock mode")
        seen={}
        def present():
            for n in self.nodes:seen[n.name]=tid in self.call(n,"getrawmempool")
            return all(seen.values()) and len(seen)==len(self.nodes)
        try:self.wait(present,100)
        finally:self.relay_snapshot(tid,seen)
        require(all(seen.values()) and len(seen)==len(self.nodes),"incomplete relay")
    def check_proxy(self,n,label,port):
        with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as s:
            s.settimeout(8);s.connect(str(n/"p.sock"));s.sendall(b"\x05\x01\x00")
            require(recv_exact(s,2)==b"\x05\x00","unexpected SOCKS greeting")
            x=label.encode();s.sendall(b"\x05\x01\x00\x03"+bytes([len(x)])+x+port.to_bytes(2,"big"))
            return recv_exact(s,10)[1]
    def native_preflight(self):
        with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as s:
            s.bind(str(self.tmp/"preflight.sock"));s.listen()
        (self.tmp/"preflight.sock").unlink()
        with socket.socket(socket.AF_INET,socket.SOCK_STREAM) as s:s.bind(("127.0.0.1",0));s.listen()
        self.ck("01_sockets_UNIX_y_TCP_loopback_nativos")
    def main(self):
        self.m,p,self.g,addresses=package(self.path);m=self.m;self.e=p["economics"]
        self.roles=tuple(bytes.fromhex(addresses["reward_addresses"][r]["script_pubkey"]) for r in ("01","02"))
        self.meta={"profile":m.PROFILE,"genesis":m.GEN,"purpose":"rehearsal","public_launch":False,"value":False,"transport":"native UNIX + hybrid loopback","binary_manifest_sha256":sha((self.path/"bin/SHA256SUMS").read_bytes()).hex(),"platform":platform.platform()}
        self.tmp=pathlib.Path(tempfile.mkdtemp(prefix="epb5d-"))
        try:self.native_preflight()
        except OSError as ex:
            self.error="AF_UNIX/TCP preflight blocked: "+str(ex);return "BLOCKED"
        self.ck("02_integridad_e_identidad_de_paquete_CP28")
        A,B,C=[self.tmp/x for x in ("a","b","c")];self.nodes=[A,B,C]
        for n in self.nodes:m.init(n,self.port(),False)
        require(len({sha((n/"peer.pub.json").read_bytes()) for n in self.nodes})==3,"duplicate credentials")
        require(all(stat.S_IMODE(n.stat().st_mode)==0o700 and stat.S_IMODE((n/"peer.key").stat().st_mode)==0o600 for n in self.nodes),"unsafe key permission")
        self.ck("03_tres_identidades_efimeras_independientes")
        ab,bc=self.port(),self.port()
        for n,label,peer,mode,port in [(A,"b",B,"dial",ab),(B,"a",A,"accept",ab),(B,"c",C,"dial",bc),(C,"b",B,"accept",bc)]:
            m.add(n,label,peer/"peer.pub.json",mode,"127.0.0.1:"+str(port))
        require(all(not m.config(n)["private_lan"] for n in self.nodes),"unexpected LAN mode")
        self.ck("04_topologia_A_B_C_solo_loopback_con_pins")
        for n in (C,B,A):self.start(n,n.name+"1")
        for n in self.nodes:
            require(self.height(n)==0 and self.raw(n,"getblock",m.GEN,0)==self.g["block_hex"],"wrong native genesis")
            require(self.call(n,"getblockchaininfo")["chain"]==m.SELECTOR,"wrong chain selector")
            require(all(self.call(n,"validateaddress",addresses["reward_addresses"][r]["address"])["isvalid"] for r in ("01","02")),"reward address invalid")
        self.ck("05_genesis_nativo_exactamente_CP28_en_tres_nodos")
        self.connections()
        require(all(stat.S_IMODE((n/"p.sock").stat().st_mode)==0o600 for n in self.nodes),"proxy socket permissions")
        require(all(all(not v["inbound"] for v in self.call(n,"getpeerinfo")) for n in self.nodes),"raw inbound peer")
        require(all(any(x["name"]=="ipv4" and x["proxy"].startswith("unix:") for x in self.call(n,"getnetworkinfo")["networks"]) for n in self.nodes),"missing native UNIX proxy")
        require(all("authenticated peer" in (n/"logs/proxy.log").read_text() for n in self.nodes),"missing authenticated session log")
        self.ck("06_dos_enlaces_hibridos_nativos_autenticados")
        # Unknown label and wrong port only target private local test-owned sockets.
        require(self.check_proxy(A,"epb-unknown.invalid",m.P2P_PORT)!=0 and self.check_proxy(A,"epb-b.invalid",m.P2P_PORT+1)!=0,"unexpected route")
        self.ck("07_proxy_rechaza_rutas_locales_no_autorizadas")
        # Standard P2WSH(OP_TRUE) outputs; laboratory only, anyone can spend.
        miner=b"\x00\x20"+sha(b"\x51");alternate=b"\x00\x20"+sha(b"\x51\x75\x51")
        first=self.mine(A,1,miner)[0];self.synced(first)
        expected=self.block_economics(A,first,miner)
        require(expected==(4895100000,1050049950000,49950000),"first reward differs")
        self.ck("08_bloque_1_asignacion_y_recompensas_en_Polym",height=1,miner=expected[0],creator=expected[1],custodian=expected[2])
        self.ck("09_propagacion_A_B_C_sin_RPC_submitblock",height=1,tip=first)
        reverse=self.mine(C,1,alternate)[0];self.synced(reverse);self.block_economics(C,reverse,alternate)
        require(self.utxo_equal()[0]==2,"reverse synchronization UTXO")
        self.ck("10_propagacion_inversa_y_UTXO_identico",height=2)
        self.stop(B);self.wait(lambda:self.count(A)==self.count(C)==0,40)
        fault=self.mine(A,2,miner)[-1];require(self.tip(C)==reverse,"unexpected bypass")
        orphan=self.mine(C,1,alternate)[0];require(orphan!=self.raw(A,"getblockhash",3),"fork not distinct")
        self.ck("11_particion_controlada_y_bifurcacion_sin_fallback",height_a=4,height_c=3)
        self.start(B,"b2");self.connections();self.synced(fault)
        require(self.call(C,"getblockheader",orphan)["confirmations"]==-1 and self.utxo_equal()[0]==4,"reorg not observed")
        self.ck("12_reconexion_reorganizacion_y_UTXO_convergente",height=4,orphan=orphan,tip=fault)
        coin=self.coin(A,first,miner);fee=100000
        testkey=fixture(self.path);dest=bytes.fromhex(testkey["scripts"][0]);require(dest not in self.roles,"fixture accidentally equals role")
        fund=request(m.GEN,coin,5,dest,fee,[b"\x51"]);raw=tx(fund).hex()
        early=self.call(A,"testmempoolaccept",json.dumps([raw]))[0]
        require(early["allowed"] is False and ("premature" in str(early).lower() or "coinbase" in str(early).lower()),"unexpected immature coinbase verdict: "+str(early))
        self.ck("13_coinbase_inmadura_no_admitida",reason=early.get("reject-reason","not allowed"))
        while self.height(A)<100:
            head=self.mine(A,min(25,100-self.height(A)),miner)[-1];self.synced(head)
        require(all(self.height(n)==100 for n in self.nodes),"maturity height")
        require(self.call(A,"getblockheader",self.tip(A))["bits"]==self.g["bits"],"unexpected early retarget")
        self.ck("14_madurez_100_bloques_y_dificultad_de_ensayo",height=100)
        self.resume_realtime()
        require(self.call(A,"testmempoolaccept",json.dumps([raw]))[0]["allowed"],"mature funding not accepted")
        tid=self.raw(A,"sendrawtransaction",raw);self.mempool(tid)
        paid=self.mine(A,1,miner)[0];self.synced(paid)
        obj=self.call(A,"getblock",paid,2);require(tid in [t["txid"] for t in obj["tx"]],"funding not mined")
        require(self.call(A,"gettxout",coin["txid"],coin["vout"]) is None,"spent immature origin retained")
        self.block_economics(A,paid,miner,fee)
        out=self.call(A,"gettxout",tid,0);require(out and out["scriptPubKey"]["hex"]==dest.hex(),"protected output missing")
        self.ck("15_transaccion_real_crea_UTXO_protegido_comision_al_minero",height=101,txid=tid,fee_polym=fee)
        pc={"txid":tid,"vout":0,"amount":polym(out["value"]),"height":101,"script":dest}
        spend=request(m.GEN,pc,102,miner,fee,[b""]*4)
        w=fixture(self.path,"spend "+pack(spend).hex())["witness"];spend["witness"]=[bytes.fromhex(x) for x in w]
        corrupt=copy.deepcopy(spend);bad=bytearray(corrupt["witness"][3]);bad[0]^=1;corrupt["witness"][3]=bytes(bad)
        require(self.call(A,"testmempoolaccept",json.dumps([tx(corrupt).hex()]))[0]["allowed"] is False,"corrupt PQ signature accepted")
        require(self.call(A,"testmempoolaccept",json.dumps([tx(spend).hex()]))[0]["allowed"],"valid hybrid signature rejected")
        self.ck("16_worker_Rust_integrado_rechaza_firma_PQ_alterada_acepta_valida")
        tid2=self.raw(A,"sendrawtransaction",tx(spend).hex());self.mempool(tid2)
        last=self.mine(C,1,alternate)[0];self.synced(last);self.block_economics(C,last,alternate,fee)
        require(all(self.call(n,"gettxout",tid,0) is None for n in self.nodes),"old protected UTXO retained")
        require(all(polym(self.call(n,"gettxout",tid2,0)["value"])==pc["amount"]-fee for n in self.nodes),"protected spend output mismatch")
        self.ck("17_gasto_hibrido_confirmado_y_propagado_en_tres_nodos",height=102,txid=tid2)
        h,tip,txouts,amount,commit=self.utxo_equal();scheduled=sum(sum(reward(self.e,j)) for j in range(1,h+1))
        require(h==102 and amount==scheduled,"total spendable supply mismatch")
        self.ck("18_emision_acumulada_y_UTXO_coinciden",height=h,tip=tip,txouts=txouts,amount_polym=amount,utxo_hash=commit)
        for n in self.nodes:self.stop(n)
        self.start(C,"c2");require(self.tip(C)==last and self.call(C,"verifychain",4,0,timeout=120),"persistent chain not valid")
        self.stop(C);self.ck("19_reinicio_persistencia_y_verifychain_nivel_4",height=102)
        return "PASS"
    def cleanup(self):
        ok=True
        for q in reversed(self.children):
            try:
                if q.poll() is None:self.halt(q)
                else:
                    try:os.killpg(q.pid,0)
                    except ProcessLookupError:continue
                    self.halt(q)
            except (OSError,subprocess.SubprocessError):ok=False
        for f in self.logs:f.close()
        for n in self.nodes:
            for name in ("core.log","proxy.log"):
                src=n/"logs"/name
                if src.is_file():
                    # Logs only; never copy datadirs, RPC cookies, private keys or configs.
                    s=src.read_text(errors="replace").replace(str(self.tmp),"<TEMP>")
                    (self.E/(n.name+"-"+name)).write_text(s[-500000:])
        if self.tmp:
            import shutil
            shutil.rmtree(self.tmp,ignore_errors=False)
        return ok
def run(path,E):
    E.mkdir(mode=0o700,parents=True,exist_ok=False);t=Test(path,E);status="FAIL"
    try:status=t.main()
    except (Exception,KeyboardInterrupt) as exc:
        t.error=type(exc).__name__+": "+str(exc);print(t.error,flush=True)
        (E/"error.log").write_text(traceback.format_exc().replace(str(t.tmp),"<TEMP>"))
    finally:
        try:
            cleaned=t.cleanup()
            if status=="PASS" and cleaned:
                t.ck("20_detencion_y_limpieza_de_todos_los_procesos")
                if len(t.rows)!=20:status="FAIL";t.error="unexpected check count"
            if not cleaned:status="FAIL";t.error="cleanup failure"
        except Exception as exc:status="FAIL";t.error="cleanup failure: "+str(exc)
        result={"status":status,"scope":"CP30 native rehearsal; no production","expected_checks":20,"checks":t.rows,"error":t.error,"metadata":t.meta}
        (E/"results.json").write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n")
        (E/"exit-code.txt").write_text(str(0 if status=="PASS" else 2 if status=="BLOCKED" else 1)+"\n")
        print(status,len(t.rows),"/20; only PASS 20/20 completes live test",flush=True)
    return 0 if status=="PASS" and len(t.rows)==20 else 2 if status=="BLOCKED" else 1
def main():
    a=argparse.ArgumentParser();a.add_argument("--package",type=pathlib.Path,default=R.parent/"phase5c");a.add_argument("--results",type=pathlib.Path,required=True);args=a.parse_args()
    return run(args.package.resolve(),args.results.resolve())
if __name__=="__main__":sys.exit(main())
