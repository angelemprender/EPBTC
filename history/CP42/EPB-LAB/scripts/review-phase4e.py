#!/usr/bin/env python3
"""Independent arithmetic/evidence reconciliation; no network or executables."""
import argparse, hashlib, io, json, pathlib, re, struct, tomllib, zipfile
from decimal import Decimal
P=argparse.ArgumentParser(description=__doc__)
P.add_argument("--root",type=pathlib.Path,default=pathlib.Path(__file__).resolve().parents[1])
P.add_argument("--mint-package",type=pathlib.Path,help="Optional original delivered Mint ZIP")
P.add_argument("--output",type=pathlib.Path,required=True)
a=P.parse_args();R=a.root.resolve();E=R/"evidence/phase4e"
rows=[]
def h(b):return hashlib.sha256(b).hexdigest()
def read(p):return (R/p).read_bytes()
def j(p):return json.loads(read(p))
def ck(v,name,**data):
    assert v,name
    rows.append(dict(check=name,status="PASS",**data))
def manifest(path,base):
    lines=path.read_text().splitlines();seen=set()
    for line in lines:
        d,n=line.split(maxsplit=1);n=n.lstrip("*").removeprefix("./")
        assert n not in seen and not pathlib.PurePosixPath(n).is_absolute() and ".." not in pathlib.PurePosixPath(n).parts,n
        seen.add(n);assert h((base/n).read_bytes())==d,n
    return len(seen)
def evidence(name):
    p=E/"inputs"/name
    with zipfile.ZipFile(p) as z:
        files={i.filename for i in z.infolist() if not i.is_dir()}
        assert len(files)==len([i for i in z.infolist() if not i.is_dir()])
        root=next(iter(files)).split("/")[0]+"/"
        manifest_name=root+"SHA256SUMS"
        entries={}
        for l in z.read(manifest_name).decode().splitlines():
            digest,n=l.split(maxsplit=1);n=n.lstrip("*").removeprefix("./")
            assert n not in entries and ".." not in pathlib.PurePosixPath(n).parts and not n.startswith("/")
            entries[n]=digest
        assert files=={root+n for n in entries}|{manifest_name}
        for n,d in entries.items():assert h(z.read(root+n))==d,n
        data={n:z.read(root+n) for n in entries}
        return data,len(entries),h(p.read_bytes())
def ej(data,n):return json.loads(data[n])
ck(manifest(R/"CHECKPOINT_SHA256SUMS",R)>0,"Current checkpoint manifest verified",
   entries=len(read("CHECKPOINT_SHA256SUMS").splitlines()))
for path,base in [("evidence/source-bundles-sha256.txt",R),("distribution/phase4d/bin/SHA256SUMS",R/"distribution/phase4d/bin")]:
    n=manifest(R/path,base);ck(n>0,"Pinned inputs and binaries: "+path,entries=n)
for path in ("artifacts/cp21-private-regtest-linux-x86_64","artifacts/cp22-private-testnet-linux-x86_64"):
    n=manifest(R/path/"SHA256SUMS",R/path);ck(n>0,"Historical artifact manifest: "+path,entries=n)
# Ratification and profile are checked independently, without importing the implementation.
rat=j("spec/phase4-economic-ratification.json")
prof=j("spec/phase4c-testnet-profile.json");econ=rat["economic"]
ck(econ==prof["economics"] and h(read("spec/phase4-economic-ratification.json"))==prof["policy_ratification_sha256"]
   and rat["draft_option_sha256"]==prof["ratified_option_sha256"],"Economic ratification and exact candidate profile agree")
gen=j("evidence/phase4c/genesis.json")
profile_hash=h(json.dumps(prof,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode())
ck(profile_hash==gen["profile"] and gen["timestamp"]==prof["genesis"]["timestamp_prefix"]+profile_hash,
   "Canonical profile commitment",sha256=profile_hash)
header=struct.pack("<i",prof["genesis"]["version"])+bytes(32)+bytes.fromhex(gen["merkle"])[::-1]+struct.pack("<III",gen["time"],gen["bits"] and int(gen["bits"],16),gen["nonce"])
genhash=hashlib.sha256(hashlib.sha256(header).digest()).digest()[::-1].hex()
bits=int(gen["bits"],16);target=(bits&0x007fffff)<<(8*((bits>>24)-3))
ck(genhash==gen["genesis"] and int(genhash,16)<=target<=int(prof["consensus"]["pow_limit"],16)
   and prof["genesis"]["reward_polym"]==0 and not prof["public_launch"] and not prof["value"],
   "Genesis header SHA256d, compact target and private zero-value profile",genesis=genhash)
N=econ["initial_nominal_subsidy_polym"];H=econ["halving_interval"]
end1=econ["creator_end_height_exclusive"];end2=econ["custodian_end_height_exclusive"]
first=econ["creator_initial_allocation_height"];offset=econ["reserve_recovery_per_block_polym"]
lo=econ["reserve_recovery_start_height"];hi=econ["reserve_recovery_end_height_inclusive"]
initial=econ["creator_initial_allocation_polym"];bp1=econ["creator_bps"];bp2=econ["custodian_bps"]
def payout(height):
    if height==0:return dict(issuance_polym=0,personal_polym=0,creator_periodic_polym=0,creator_initial_polym=0,custodian_polym=0,miner_subsidy_polym=0,reserve_offset_polym=0)
    nominal=N>>(height//H);deduct=offset if lo<=height<=hi else 0
    s=nominal-deduct;assert s>=0
    c=(s*bp1)//10000 if height<end1 else 0
    d=(s*bp2)//10000 if height<end2 else 0
    grant=initial if height==first else 0
    return dict(issuance_polym=s+grant,personal_polym=c+grant,creator_periodic_polym=c,
                creator_initial_polym=grant,custodian_polym=d,miner_subsidy_polym=s-c-d,reserve_offset_polym=deduct)
opt=j("evidence/phase4a/proposal-comparison.json")["options"]["B"]
for v in opt["boundary_vectors"]:
    assert all(v[k]==value for k,value in payout(v["height"]).items()),v["height"]
ck(True,"Independent payout arithmetic agrees at all historical boundary vectors",vectors=len(opt["boundary_vectors"]))
# Sum by disjoint constant intervals instead of walking the chain or reusing reference code.
limit=H*N.bit_length()
boundaries=sorted({1,2,lo,hi+1,first,first+1,end1,end2,*range(H,limit+1,H)})
tot={k:0 for k in payout(0)}
nominal_total=0
for start,stop in zip(boundaries,boundaries[1:]):
    v=payout(start);n=stop-start
    for k,q in v.items():tot[k]+=n*q
    nominal_total+=n*(N>>(start//H))
actual={k.removesuffix("_polym"):v for k,v in tot.items()};actual["nominal"]=nominal_total
assert initial==offset*(hi-lo+1)==actual["reserve_offset"]
assert actual["issuance"]==nominal_total==actual["personal"]+actual["custodian"]+actual["miner_subsidy"]
ck(actual==opt["all_scheduled_subsidies_claimed"]["polym"],"Independent full scheduled issuance and exact reserve offset",polym=actual,
   epbtc={k:str(Decimal(v)/Decimal(econ["atomic_units_per_coin"])) for k,v in actual.items()})
ck(end1-1==262800 and end2-1==420480 and payout(end1)["creator_periodic_polym"]==0
   and payout(end2)["custodian_polym"]==0 and prof["authorization"]["carrier_end_exclusive"]==end2
   and prof["authorization"]["custodian_designation_last_inclusion"]==end2-2,
   "Time-bounded economic roles and carrier specification consistent (not live-chain maturity proof)")
# Compare the freshly reconstructed source snapshots, not just filenames in a patch.
def snap(name):
    return {n:d for d,n in (l.split(maxsplit=1) for l in (E/name).read_text().splitlines())}
old,new=snap("cp22-source.sha256"),snap("cp23-source.sha256")
changed=sorted(k for k in old.keys()|new.keys() if old.get(k)!=new.get(k))
ck(changed==["src/init.cpp","src/net.cpp"],"CP22 to CP23 clean patched source reconstruction delta",changed=changed,files=len(new))
# The new evidence is from the user's laboratory; same scenarios are not counted as novel.
native,n,nd=evidence("EPBTC_RESULTADOS_4D_20261227T212617Z-111709.zip")
nr=ej(native,"network/results.json")
ck(native["exit-code.txt"].strip()==b"0" and nr["status"]=="PASS" and len(nr["checks"])==12
   and all(x["status"]=="PASS" for x in nr["checks"]) and nr["local_boundary"]=="native UNIX, CP23 Core",
   "Mint native result reconciled",checks=12,manifest_files=n,archive_sha256=nd)
dock,n,dd=evidence("EPBTC_RESULTADOS_DOCKER_20261227t214222z-b4e06f.zip")
dr=ej(dock,"results.json")
ck(dock["exit-code.txt"].strip()==b"0" and dr["status"]=="PASS" and len(dr["checks"])==16
   and not dr["error"] and not dr["cleanup_errors"] and all(x["status"]=="PASS" for x in dr["checks"]),
   "Docker private network result reconciled",checks=16,manifest_files=n,archive_sha256=dd)
ck(ej(dock,"red-docker.json")[0]["Internal"] and all(ej(dock,x+"-docker-ports.json")=={} for x in "ab")
   and dock["a-public-sha256.txt"]!=dock["b-public-sha256.txt"],
   "Different public identities/internal Docker network/no published ports")
for height in (3,5,7):
    v=ej(dock,f"estado-altura-{height}.json")
    assert v["height"]==height and v["utxo_a"]==v["utxo_b"] and len(v["blockhash"])==64
v=ej(dock,"estado-altura-7.json")
for x,other in (("a","b"),("b","a")):
    chain=ej(dock,f"reinicio-{x}-getblockchaininfo.json")
    utxo=ej(dock,f"reinicio-{x}-gettxoutsetinfo.json");net=ej(dock,f"reinicio-{x}-getnetworkinfo.json")
    peer=ej(dock,f"reinicio-{x}-getpeerinfo.json")
    assert chain["chain"]=="regtest" and chain["blocks"]==7 and chain["bestblockhash"]==v["blockhash"]
    assert utxo["hash_serialized_3"]==v["utxo_a"] and len(peer)==1 and not peer[0]["inbound"] and peer[0]["version"]>0
    assert any(i["name"]=="ipv4" and i["proxy"].startswith("unix:") for i in net["networks"])
    assert ("authenticated peer epb-"+other+".invalid").encode() in dock[x+"-bpqa.log"]
ck(True,"Independent comparison heights 3/5/7, final chain/UTXO, authenticated peers and mandatory Unix proxy",
   final_height=7,tip=v["blockhash"],utxo=v["utxo_a"])
mint_expected="91ec0528b03bd9d0526c2a73c9e5b6372588c43f4ee7c99db133fb924a616f4d"
ck(ej(dock,"preflight.json")["package_sha256"]==mint_expected,"Docker used exact recorded CP23 package",sha256=mint_expected)
if a.mint_package:
    b=a.mint_package.read_bytes();assert h(b)==mint_expected
    with zipfile.ZipFile(io.BytesIO(b)) as z:
        paths=[i.filename for i in z.infolist() if not i.is_dir()]
        dist=R/"distribution/phase4d"
        assert set(paths)=={str(p.relative_to(dist)) for p in dist.rglob("*") if p.is_file()}
        assert all(z.read(n)==(dist/n).read_bytes() for n in paths)
    ck(True,"Exact original Mint ZIP matches every distributed file",files=len(paths))
# Supply-chain inventory (not a vulnerability scan nor license opinion).
cargo=tomllib.loads(read("epb-sidecar/Cargo.lock").decode())["package"]
reg=[p for p in cargo if p.get("source","").startswith("registry+")]
ck(len(cargo)==75 and len(reg)==71 and all(re.fullmatch("[0-9a-f]{64}",p.get("checksum","")) for p in reg),
   "Pinned Rust dependency inventory",total=len(cargo),registry=len(reg),local=len(cargo)-len(reg))
out={"status":"PASS","scope":"documentary reconciliation and independent arithmetic, not external security audit",
     "checks":rows,"public_testnet":"NO-GO pending gates","mainnet":"NO-GO"}
a.output.write_text(json.dumps(out,indent=2,ensure_ascii=False)+"\n")
print(f"{len(rows)}/{len(rows)} reconciliations passed; publication gates remain open.")
