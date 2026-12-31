#!/usr/bin/env python3
"""Offline EPBTC genesis preparation: only public artifacts leave the ceremony."""
import argparse, copy, datetime, hashlib, json, os, pathlib, re, secrets, struct
import subprocess, sys, tempfile, zipfile
import ceremony as C
from segwit_addr import encode_segwit_address, decode_segwit_address
ROOT=pathlib.Path(__file__).resolve().parent
BIN=ROOT/"bin/epb-genesis-ceremony"
RAT_HASH="7c34cc1f747807ed55dfe8922a24f0ecddfd4a1ef3b246d4c63b88226ca12d6a"
BASE_HASH="9b39a945fa5660bf5b56484a70ea223f1f53f0df1ced865c1409fee273382392"
BASE=ROOT/"base-profile.json";RAT=ROOT/"ratification.json"
ROLES=("01","02");MAX_NONCES=2**32
INITIAL_BITS="1d00ffff"; BITCOIN_POW_LIMIT=2**224-1
KNOWN_MAGIC={"f9beb4d9","0b110907","fabfb5da","0a03cf40","1c163f28","e7504322"}
os.umask(0o077)
def sha(x):return hashlib.sha256(x).digest()
def h(x):return sha(x).hex()
def hash256(x):return sha(sha(x))
def canonical(v):return json.dumps(v,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode()
def load(p,maxsize=256_000):
    b=pathlib.Path(p).read_bytes()
    if len(b)>maxsize:raise ValueError("Documento demasiado grande")
    def pairs(v):
        d={}
        for k,x in v:
            if k in d:raise ValueError("Clave JSON duplicada")
            d[k]=x
        return d
    return json.loads(b,object_pairs_hook=pairs)
def write(p,v):
    with p.open("xb") as f:f.write(canonical(v)+b"\n")
def check_hashes():
    expected={}
    for l in (ROOT/"bin/SHA256SUMS").read_text().splitlines():
        d,n=l.split(maxsplit=1)
        if n in expected:raise ValueError("Manifiesto duplicado")
        expected[n]=d
    if set(expected)!={"epb-role-ceremony","epb-genesis-ceremony","epb-genesis-mine"}:raise ValueError("Manifiesto inesperado")
    if any(h((ROOT/"bin"/n).read_bytes())!=d for n,d in expected.items()):raise ValueError("Integridad de binarios")
    if h(RAT.read_bytes())!=RAT_HASH or h(BASE.read_bytes().rstrip(b"\n"))!=BASE_HASH:raise ValueError("Perfil base alterado")
def call(*args,data=None):
    p=subprocess.run([str(BIN),*map(str,args)],input=data,capture_output=True,timeout=30)
    if p.returncode:raise RuntimeError("Ceremonia de génesis rechazada: "+p.stderr.decode(errors="replace").strip()[:200])
    return p.stdout
def paths(root):return [root/"public"/f"role-{r}.json" for r in ROLES]
def role_docs(root):return [load(p,32*1024) for p in paths(root)]
def digest(domain,*parts):
    return sha(b"".join(struct.pack(">Q",len(x))+x for x in (domain,*parts)))
def state_independent(docs):
    if [d["role"] for d in docs]!=[1,2]:raise ValueError("Exactamente dos roles económicos")
    pol=digest(b"EPB/phase3/suite/v1",bytes([3]),b"ed25519",b"ml-dsa-87",*(struct.pack(">I",n) for n in (32,64,2592,4627)))
    out=b"EPBS\x02"
    for d in docs:
        c=bytes.fromhex(d["classical_public"]);p=bytes.fromhex(d["pq_public"])
        prog=digest(b"EPB/phase3/identity/v1",pol,c,p)
        script=b"\x52\x21\x03"+prog
        if d["reward_script"]!=script.hex():raise ValueError("Script de recompensa no coincide")
        out+=script
    if len(out)!=75 or out[5:40]==out[40:75]:raise ValueError("Estado inválido")
    return out
def compact_target(n):
    exp=n>>24; mant=n&0x007fffff
    if n&0x00800000 or not mant or not 1<=exp<=32:raise ValueError("nBits inválido")
    target=(mant >> (8*(3-exp))) if exp<=3 else mant<<(8*(exp-3))
    if not 0<target<2**256 or encode_target(target)!=n:raise ValueError("nBits no canónico")
    return target
def encode_target(t):
    size=(t.bit_length()+7)//8
    m=t<<(8*(3-size)) if size<=3 else t>>(8*(size-3))
    if m&0x00800000:m>>=8;size+=1
    return (size<<24)|m
def parse_bits(s):
    if not re.fullmatch("[0-9a-f]{8}",s):raise ValueError("Bits: 8 caracteres hex minúsculos, sin 0x")
    n=int(s,16);compact_target(n);return n
def magic(ceremony,purpose):
    for i in range(256):
        m=h(b"EPBTC/5B/network-magic/v1"+bytes.fromhex(ceremony)+purpose.encode()+bytes([i]))[:8]
        if m not in KNOWN_MAGIC and m!="00000000":return m
    raise ValueError("Magic no disponible")
def profile(docs,state,purpose,bits,limit,time):
    b=parse_bits(bits);l=parse_bits(limit)
    if compact_target(b)>compact_target(l):raise ValueError("Dificultad inicial fuera del límite PoW")
    if type(time) is not int or not 0<time<2**32:raise ValueError("Tiempo de génesis inválido")
    if purpose not in ("rehearsal","deployment-candidate"):raise ValueError("Alcance")
    if purpose=="deployment-candidate" and (bits!=INITIAL_BITS or limit!=INITIAL_BITS):
        raise ValueError("La política acordada usa dificultad inicial 1 (1d00ffff), no regtest ni otra dificultad")
    q=load(BASE);rat=load(RAT);cer=docs[0]["ceremony"]
    q.update(schema="epbtc-genesis-profile-v2",purpose=purpose,network=("EPBTC-MAINNET-CANDIDATE" if purpose=="deployment-candidate" else "EPBTC-5B-REHEARSAL"),
             ceremony=cer,initial_state_sha256=h(state),public_launch=False,value=False,core_chain_selector="epbtc-candidate")
    q["economics"]=copy.deepcopy(rat["economic"])
    trial=purpose=="rehearsal"
    q["network_parameters"]={"magic":magic(cer,purpose),"rpc_port":39653 if trial else 39643,
        "p2p_port":39654 if trial else 39644,"wire_port":39655 if trial else 39645,
        "datadir":"epbtc-5b-rehearsal" if trial else "epbtc-mainnet-candidate",
        "bech32_hrp":"epbrehearsal" if trial else "epb",
        "base58_pubkey":38 if trial else 37,"base58_script":88 if trial else 87,
        "base58_secret":166 if trial else 165,"ext_pub":"04e9c426" if trial else "04e9c424",
        "ext_secret":"04e9c427" if trial else "04e9c425","dns_seeds":[],"fixed_seeds":[]}
    q["consensus"].update(genesis_bits=bits,pow_limit=f"{(BITCOIN_POW_LIMIT if not trial else compact_target(l)):064x}",pow_limit_bits=limit,
        retarget_arithmetic="exact floor(target*elapsed/timespan), cap at pow limit; overflow-safe")
    for field in ("carrier_end_exclusive","custodian_designation_last_inclusion"):q["authorization"].pop(field,None)
    q["authorization"].update(payout_destinations="immutable-genesis",succession=False,
        recovery="local encrypted backups; no master key or protocol designation",
        retirement="none-in-candidate; any future change requires compatible consensus adoption")
    q["transport"].update(enforcement="mandatory bridge; public peer behavior to be integrated in 5C; no raw Core P2P",
        peer_keys="pinned independently generated public credentials")
    q["genesis"]={"time":time,"version":1,"reward_polym":0,"timestamp_prefix":"EPBTC GENESIS ",
        "initial_keys":"fresh role credentials; no fixture reuse; rehearsal has disposable credentials only",
        "state_proof":"both signatures over canonical profile hash, exact fixed destinations v2, role index"}
    return q
def compact(n):
    if n<253:return bytes([n])
    if n<=65535:return b"\xfd"+struct.pack("<H",n)
    return b"\xfe"+struct.pack("<I",n)
def tx_for(p,ph,state):
    timestamp=(p["genesis"]["timestamp_prefix"]+ph).encode("ascii")
    if len(timestamp)>90:raise ValueError("Mensaje de génesis demasiado largo")
    push=(bytes([len(timestamp)]) if len(timestamp)<=75 else b"\x4c"+bytes([len(timestamp)]))
    script=b"\x04\xff\xff\x00\x1d\x01\x04"+push+timestamp
    if not 2<=len(script)<=100:raise ValueError("Coinbase script fuera de rango")
    if len(state)!=75 or state[:5]!=b"EPBS\x02" or state[5:40]==state[40:75]:raise ValueError("Estado de génesis")
    output=b"\x6a"+bytes([len(state)])+state
    tx=struct.pack("<i",1)+b"\x01"+bytes(32)+b"\xff"*4+compact(len(script))+script+b"\xff"*4+b"\x01"+bytes(8)+compact(len(output))+output+bytes(4)
    return timestamp.decode(),tx
def block_at(p,ph,state,nonce):
    timestamp,tx=tx_for(p,ph,state)
    merkle=hash256(tx);bits=int(p["consensus"]["genesis_bits"],16);time=p["genesis"]["time"]
    header=struct.pack("<i",1)+bytes(32)+merkle+struct.pack("<III",time,bits,nonce)
    return {"genesis":hash256(header)[::-1].hex(),"profile":ph,"merkle":merkle[::-1].hex(),
        "time":time,"nonce":nonce,"bits":f"{bits:08x}","state":state.hex(),"timestamp":timestamp,
        "reward_polym":0,"block_hex":(header+b"\x01"+tx).hex()}
def mine(p,ph,state,count,start=0):
    if not 1<=count<=MAX_NONCES or not 0<=start<=2**32-count:raise ValueError("Rango de nonce inválido")
    _,tx=tx_for(p,ph,state);bits=int(p["consensus"]["genesis_bits"],16)
    prefix=struct.pack("<i",1)+bytes(32)+hash256(tx)+struct.pack("<II",p["genesis"]["time"],bits)
    t=compact_target(bits)
    for n in range(start,start+count):
        if int.from_bytes(hash256(prefix+struct.pack("<I",n)),"little")<=t:return block_at(p,ph,state,n)
    raise RuntimeError("No se encontró nonce en ese rango. Conserva las bóvedas y el perfil; se puede continuar con otro rango.")
def mine_native(p,ph,state,count,start=0,threads=1):
    if not 1<=count<=MAX_NONCES or not 0<=start<=2**32-count or not 1<=threads<=64:
        raise ValueError("Rango de nonce o hilos inválido")
    _,tx=tx_for(p,ph,state)
    bits=int(p["consensus"]["genesis_bits"],16)
    prefix=struct.pack("<i",1)+bytes(32)+hash256(tx)+struct.pack("<II",p["genesis"]["time"],bits)
    target=compact_target(bits)
    proc=subprocess.run([str(ROOT/"bin/epb-genesis-mine"),prefix.hex(),f"{target:064x}",str(start),str(count),str(threads)],capture_output=True,text=True)
    if proc.returncode:raise RuntimeError("Minero local: "+proc.stderr.strip())
    result=proc.stdout.strip()
    if result=="NONE":raise RuntimeError("Rango agotado sin nonce. Conserva credenciales y perfil; continúa con otro rango o nuevo timestamp si se agotó todo.")
    n=int(result)
    if not start<=n<start+count:raise ValueError("Nonce fuera del rango")
    g=block_at(p,ph,state,n);verify_block(p,ph,state,g);return g
def addresses(p,docs):
    hrp=p["network_parameters"]["bech32_hrp"];a={}
    for d in docs:
        if d["role"] not in (1,2):raise ValueError("Rol no permitido")
        script=bytes.fromhex(d["reward_script"])
        if len(script)!=35 or script[:3]!=b"\x52\x21\x03":raise ValueError("Script no corresponde a suite 3")
        addr=encode_segwit_address(hrp,2,list(script[2:]))
        if not addr:raise ValueError("Dirección Bech32m inválida")
        v,pg=decode_segwit_address(hrp,addr)
        if v!=2 or bytes(pg)!=script[2:]:raise ValueError("Decodificación de dirección incoherente")
        a[f'{d["role"]:02d}']={"address":addr,"script_pubkey":script.hex()}
    if set(a)!={"01","02"} or a["01"]["address"]==a["02"]["address"]:raise ValueError("Dos destinos económicos distintos requeridos")
    return {"network":p["network"],"purpose":p["purpose"],"reward_addresses":a,
            "warning":"Direcciones de candidato sin red activa. No depositar fondos."}
def verify_profile(p,docs,state):
    if p!=profile(docs,state,p["purpose"],p["consensus"]["genesis_bits"],p["consensus"]["pow_limit_bits"],p["genesis"]["time"]):
        raise ValueError("Perfil no coincide con plantilla canónica y parámetros")
def verify_block(p,ph,state,g):
    if g!=block_at(p,ph,state,g["nonce"]):raise ValueError("Génesis no reproduce los bytes")
    if int(g["genesis"],16)>compact_target(int(g["bits"],16)):raise ValueError("PoW insuficiente")
def sign_role(root,role,pw,home,profile_path,pubs):
    proc=signer=None
    try:
        with C.password_fd(pw) as fd:
            proc=subprocess.Popen(C.gpg_command(home,fd)+["--decrypt",str(C.vault_path(root,role))],
                stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,pass_fds=(fd,))
            signer=subprocess.Popen([str(BIN),"genesis-sign-pipe",str(profile_path),*map(str,pubs)],
                stdin=proc.stdout,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
            proc.stdout.close()
            out,err=signer.communicate(timeout=90);proc.wait(timeout=15)
            if proc.returncode or signer.returncode:raise RuntimeError("Firma de génesis rechazada para rol "+role)
            result=json.loads(out)
            if result["role"]!=int(role):raise RuntimeError("Rol de firma inesperado")
            return result
    finally:C.stop(signer);C.stop(proc)
def public_prepare(root,out,passwords,purpose,bits,limit,time,count,start=0,threads=1):
    # Public directory is new. The separately created encrypted vaults are NEVER removed here.
    out.mkdir(mode=0o700)
    pubs=paths(root);docs=role_docs(root)
    state=bytes.fromhex(call("genesis-state",*pubs).decode().strip())
    if state!=state_independent(docs):raise ValueError("Discrepancia del estado de génesis")
    p=profile(docs,state,purpose,bits,limit,time);ph=h(canonical(p))
    for r,d in zip(ROLES,docs):write(out/("role-"+r+".json"),d)
    write(out/"profile.json",p)
    with C.gpg_home() as home:
        proofs=[sign_role(root,r,passwords[r],home,out/"profile.json",pubs) for r in ROLES]
    write(out/"genesis-possession.json",{"profile":ph,"state":state.hex(),"proofs":proofs})
    out_pubs=[out/("role-"+r+".json") for r in ROLES]
    call("genesis-verify",out/"profile.json",*out_pubs,out/"genesis-possession.json")
    if purpose=="deployment-candidate":
        print("Búsqueda SHA-256d local, dificultad inicial 1, hilos:",threads,flush=True)
        g=mine_native(p,ph,state,count,start,threads)
    else:g=mine(p,ph,state,count,start)
    write(out/"genesis.json",g)
    write(out/"reward-addresses.json",addresses(p,docs))
    verify_directory(out)
    return p,g
PUBLIC_FILES={"role-01.json","role-02.json","profile.json","genesis-possession.json","genesis.json","reward-addresses.json"}
def verify_directory(out):
    pubs=[out/("role-"+r+".json") for r in ROLES];docs=[load(f,32*1024) for f in pubs]
    p=load(out/"profile.json",64*1024);g=load(out/"genesis.json",64*1024)
    state=bytes.fromhex(call("genesis-state",*pubs).decode().strip())
    if state!=state_independent(docs):raise ValueError("Estado contradictorio")
    verify_profile(p,docs,state)
    call("genesis-verify",out/"profile.json",*pubs,out/"genesis-possession.json")
    verify_block(p,h(canonical(p)),state,g)
    if load(out/"reward-addresses.json")!=addresses(p,docs):raise ValueError("Direcciones públicas incoherentes")
    return p,g
def public_zip(out,dest):
    if set(p.name for p in out.iterdir())!=PUBLIC_FILES:raise ValueError("Directorio público con archivos inesperados")
    manifest="".join(h((out/n).read_bytes())+"  "+n+"\n" for n in sorted(PUBLIC_FILES))
    with zipfile.ZipFile(dest,"x",zipfile.ZIP_DEFLATED) as z:
        for n in sorted(PUBLIC_FILES):z.write(out/n,n)
        z.writestr("SHA256SUMS",manifest)
def expect_failure(fn):
    try:fn()
    except (ValueError,RuntimeError,KeyError,TypeError,OverflowError,struct.error,subprocess.SubprocessError):return
    raise RuntimeError("Entrada incorrecta aceptada")
def tests(results):
    rows=[];status="FAIL";error=None
    def ck(condition,n):
        if not condition:raise RuntimeError(n)
        rows.append({"check":n,"status":"PASS"})
    try:
        check_hashes();ck(True,"Integridad de perfiles y ejecutables")
        # Independent reproduction of the historical CP22 fixture, not a new network test.
        old=load(ROOT/"cp22-genesis-fixture.json");b=load(BASE)
        expect_failure(lambda:block_at(b,old["profile"],bytes.fromhex(old["state"]),old["nonce"]))
        ck(True,"Estado CP22 histórico rechazado por perfil fijo v2")
        with tempfile.TemporaryDirectory(prefix="epbtc-5b-test-") as t:
            root=pathlib.Path(t)/"credentials";out=pathlib.Path(t)/"public-test"
            pw={r:secrets.token_urlsafe(32) for r in ROLES};C.create(root,pw)
            ck(True,"Ceremonia desechable local con dos bóvedas cifradas")
            p,g=public_prepare(root,out,pw,"rehearsal","207fffff","207fffff",1766707202,100000)
            docs=role_docs(root);state=bytes.fromhex(g["state"]);pubs=[out/("role-"+r+".json") for r in ROLES]
            ck(p["economics"]==load(RAT)["economic"],"Economía ratificada exacta")
            ck(state==state_independent(docs) and len(state)==75,"Estado canónico 75 bytes: cálculo independiente Rust y Python")
            ck(len(docs)==2 and docs[0]["reward_script"]!=docs[1]["reward_script"],"Dos destinos fijos sin autoridad")
            addrs=load(out/"reward-addresses.json");ck(addrs==addresses(p,docs) and set(addrs["reward_addresses"])=={"01","02"},"Dos direcciones Bech32m coinciden con scripts y prefijo de red")
            ck(len(load(out/"genesis-possession.json")["proofs"])==2,"Dos pruebas híbridas ligadas al perfil y estado")
            ck(g==mine(p,g["profile"],state,100000),"Reproducción determinista del bloque génesis")
            ck(g==mine_native(p,g["profile"],state,100000),"Minero Rust coincide con la referencia Python (rehearsal secuencial)")
            multi=mine_native(p,g["profile"],state,100000,threads=4)
            verify_block(p,g["profile"],state,multi);ck(True,"Minero Rust paralelo y hash comprobado por Python (rehearsal)")
            ck(g["reward_polym"]==0 and int(g["genesis"],16)<=compact_target(int(g["bits"],16)),"Coinbase sin emisión y PoW válido")
            ck(g["genesis"]!=old["genesis"] and p["network_parameters"]["magic"]!=b["network_parameters"]["magic"],"Identidad distinta de CP22")
            cand=profile(docs,state,"deployment-candidate",INITIAL_BITS,INITIAL_BITS,1766707202)
            ck(cand["consensus"]["genesis_bits"]==INITIAL_BITS and int(cand["consensus"]["pow_limit"],16)==BITCOIN_POW_LIMIT and cand["consensus"]["target_spacing_seconds"]==600 and cand["consensus"]["retarget_interval"]==2016,"Política histórica Bitcoin: dificultad 1, límite completo y reajuste conservados")
            ck(cand["purpose"]!=p["purpose"] and cand["network_parameters"]["magic"]!=p["network_parameters"]["magic"] and cand["network_parameters"]["bech32_hrp"]!=p["network_parameters"]["bech32_hrp"],"Separación ensayo y candidato de despliegue")
            expect_failure(lambda:profile(docs,state,"deployment-candidate","207fffff","207fffff",1766707202));ck(True,"Rechaza límite regtest en candidato")
            expect_failure(lambda:profile(docs,state,"deployment-candidate","1f800001","1f0fffff",1766707202));ck(True,"Rechaza nBits no canónico/negativo")
            expect_failure(lambda:profile(docs,state,"deployment-candidate","1f0fffff","1e0fffff",1766707202));ck(True,"Rechaza objetivo sobre límite PoW")
            for label,mut in [("economía",lambda x:x["economics"].update(creator_bps=200)),
                ("tiempo",lambda x:x["genesis"].update(time=x["genesis"]["time"]+1)),
                ("compromiso de estado",lambda x:x.update(initial_state_sha256="00"*32))]:
                bad=copy.deepcopy(p);mut(bad);path=pathlib.Path(t)/("bad-profile.json");path.write_bytes(canonical(bad)+b"\n")
                expect_failure(lambda:call("genesis-verify",path,*pubs,out/"genesis-possession.json"));ck(True,"Rechaza alteración de "+label)
            original=load(out/"genesis-possession.json")
            for label,mut in [("firma clásica",lambda x:x["proofs"][0].update(classical_sig="00"*64)),
                ("firma PQ",lambda x:x["proofs"][0].update(pq_sig="00"*4627)),
                ("rol",lambda x:x["proofs"][1].update(role=1)),
                ("estado",lambda x:x.update(state="00"*75)),
                ("prueba omitida",lambda x:x["proofs"].pop())]:
                bad=copy.deepcopy(original);mut(bad);path=pathlib.Path(t)/"bad-proof.json";path.write_bytes(canonical(bad))
                expect_failure(lambda:call("genesis-verify",out/"profile.json",*pubs,path));ck(True,"Rechaza "+label)
            bad=copy.deepcopy(g);bad["block_hex"]=bad["block_hex"][:-2]+"ff"
            expect_failure(lambda:verify_block(p,g["profile"],state,bad));ck(True,"Rechaza bytes de génesis adulterados")
            with C.gpg_home() as home:
                expect_failure(lambda:sign_role(root,"01",secrets.token_urlsafe(32),home,out/"profile.json",paths(root)))
            ck(True,"No firma con contraseña de bóveda incorrecta")
            dest=pathlib.Path(t)/"public.zip";public_zip(out,dest)
            with zipfile.ZipFile(dest) as z:
                ck(set(z.namelist())==PUBLIC_FILES|{"SHA256SUMS"},"Exportación exclusivamente pública; no contiene secretos ni bóvedas")
                for l in z.read("SHA256SUMS").decode().splitlines():
                    H,n=l.split(maxsplit=1);assert h(z.read(n))==H
            ck(True,"Integridad de exportación pública")
        status="PASS"
    except (Exception,KeyboardInterrupt) as e:error=str(e) or "Interrumpido"
    results.mkdir(parents=True,exist_ok=True)
    d=results/("EPBTC_RESULTADOS_5B_"+datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")+"-"+secrets.token_hex(3));d.mkdir(mode=0o700)
    write(d/"results.json",{"status":status,"checks":rows,"error":error,"scope":"Ensayo 5B: credenciales desechables, génesis rehearsal sin valor; no candidato real"})
    (d/"exit-code.txt").write_text("0\n" if status=="PASS" else "1\n")
    manifest="".join(h(f.read_bytes())+"  "+f.name+"\n" for f in sorted(d.iterdir()))
    (d/"SHA256SUMS").write_text(manifest)
    dest=d.with_suffix(".zip")
    with zipfile.ZipFile(dest,"x",zipfile.ZIP_DEFLATED) as z:
        for f in sorted(d.iterdir()):z.write(f,d.name+"/"+f.name)
    print(status,"|",len(rows),"comprobaciones aprobadas")
    if error:print(error)
    print("ENVÍA SOLO:",dest)
    return 0 if status=="PASS" else 1
def utc_epoch(s):
    d=datetime.datetime.fromisoformat(s.replace("Z","+00:00"))
    if d.tzinfo is None:raise ValueError("Indica fecha/hora con zona UTC explícita")
    return int(d.timestamp())
def main():
    parser=argparse.ArgumentParser(description=__doc__);sub=parser.add_subparsers(dest="mode",required=True)
    t=sub.add_parser("test");t.add_argument("--results",type=pathlib.Path,default=ROOT)
    p=sub.add_parser("prepare")
    p.add_argument("--out",type=pathlib.Path,required=True)
    p.add_argument("--credentials",type=pathlib.Path)
    p.add_argument("--bits",default=INITIAL_BITS);p.add_argument("--pow-limit-bits",default=INITIAL_BITS)
    p.add_argument("--confirm-final-ceremony",action="store_true",help="Usar solo cuando el proyecto esté listo y el creador autorice minería real")
    p.add_argument("--time-utc",required=True);p.add_argument("--nonce-start",type=int,default=0);p.add_argument("--nonce-count",type=int,default=2**32);p.add_argument("--threads",type=int,default=min(32,os.cpu_count() or 1))
    v=sub.add_parser("verify-public");v.add_argument("--directory",type=pathlib.Path,required=True)
    a=parser.parse_args();check_hashes()
    if a.mode=="test":return tests(a.results.resolve())
    if a.mode=="verify-public":
        _,g=verify_directory(a.directory.resolve());print("VALID",g["genesis"]);return 0
    # CP40 retains the candidate-generation library but intentionally does not
    # expose the legacy CLI that mined immediately after generating credentials.
    # The definitive build selector and candidate validation must be prepared
    # and verified before a later checkpoint enables mining.
    raise ValueError("CP40: minería definitiva bloqueada. Prepara y verifica las credenciales con PREPARAR_CREDENCIALES_EPBTC.sh; el génesis se minará en la etapa de puesta en marcha del candidato.")

if __name__=="__main__":
    try:sys.exit(main())
    except (Exception,KeyboardInterrupt) as e:print("EPBTC 5B:",str(e) or "Interrumpido",file=sys.stderr);sys.exit(1)
