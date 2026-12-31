#!/usr/bin/env python3
"""Generate wrapper for the compiled non-production candidate."""
import argparse,pathlib,json,hashlib
R=pathlib.Path(__file__).resolve().parents[1]
a=argparse.ArgumentParser();a.add_argument("--output",type=pathlib.Path,required=True);args=a.parse_args()
P=R/"reference/phase5/rehearsal-public"
p=json.loads((P/"profile.json").read_text());g=json.loads((P/"genesis.json").read_text());assert p["purpose"]=="rehearsal" and p["value"] is False and p["public_launch"] is False
ph=hashlib.sha256(json.dumps(p,sort_keys=True,separators=(",",":"),ensure_ascii=True).encode()).hexdigest();assert ph==g["profile"]
s=(R/"distribution/phase4d/epb-node.py").read_text()
s=s.replace("EPBTC CP23 private laboratory node","EPBTC CP28 private rehearsal node")
s=s.replace("GEN='74cc7726aac783d2a00594651cea044b13d69b37171855ee0ffd37e19186e459'",f"GEN={g['genesis']!r}\nPROFILE={ph!r}\nP2P_PORT={p['network_parameters']['p2p_port']}\nRPC_PORT={p['network_parameters']['rpc_port']}\nSELECTOR={p['core_chain_selector']!r}")
s=s.replace("'epb-succession-verify-lab.sha256'}","'epb-succession-verify-lab.sha256','epb-profile-probe'}")
s=s.replace("'-regtest'","'-chain='+SELECTOR")
s=s.replace("x['label']+':29644'","x['label']+':'+str(P2P_PORT)")
s=s.replace("default=29643","default=RPC_PORT").replace("READY CP23","READY CP28 REHEARSAL")
# Wrapper does not authorize mainnet even if files are swapped.
s=s.replace("    d={}\n    for l in (B/'SHA256SUMS')",'''    p=json.loads((R/'public/profile.json').read_text())
    g=json.loads((R/'public/genesis.json').read_text())
    ph=hashlib.sha256(json.dumps(p,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()).hexdigest()
    if p.get('purpose')!='rehearsal' or p.get('public_launch') is not False or p.get('value') is not False or ph!=PROFILE or g.get('genesis')!=GEN or g.get('profile')!=PROFILE:fail('public rehearsal identity mismatch')
    d={}
    for l in (B/'SHA256SUMS')''')
args.output.parent.mkdir(parents=True,exist_ok=True);args.output.write_text(s)
