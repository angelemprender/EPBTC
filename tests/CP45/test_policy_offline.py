#!/usr/bin/env python3
"""Self-owned disposable wallets and synthetic nonexistent UTXOs; no network."""
import json,sys,pathlib,tempfile,subprocess,secrets,hashlib,os
root=pathlib.Path(sys.argv[1]).resolve()
sys.path.insert(0,str(root/'wallet'))
import epbtc_sdk as S
signer=root/'wallet/bin/epb-wallet-rehearsal'
verifier=root/'node/bin/epb-policy-verify-lab'
results={'scope':'CP38 rehearsal offline policy; synthetic UTXOs; no chain acceptance or consensus migration','checks':[]}
def run(cmd,**kwargs):return subprocess.run([str(c) for c in cmd],capture_output=True,check=True,**kwargs)
def flip(b):return bytes([b[0]^1])+b[1:]
def check(frame,expected,case,suite,dest):
    p=subprocess.run([str(verifier)],input=frame,capture_output=True)
    v=p.stdout.decode().strip()
    results['checks'].append({'suite':suite,'destination_suite':dest,'case':case,'expected':expected,'observed':v,'returncode':p.returncode,'status':'PASS' if (v,p.returncode)==(expected,{'VALID':0,'INVALID':2}[expected]) else 'FAIL'})
os.umask(0o077)
with tempfile.TemporaryDirectory() as t:
    d=pathlib.Path(t); docs={}; keys={}; paths={}
    for s in (1,2,3):
        path=d/f'public-{s}.json'; paths[s]=path
        keys[s]=run([signer,'generate-pipe',s,path]).stdout
        docs[s]=json.loads(path.read_text())
    for src,dst in ((1,2),(2,3),(3,1)):
        script=S.public_script(docs[src])
        coin={'txid':secrets.token_hex(32),'vout':0,'amount_polym':200000000,'created':1,'script':script.hex(),'coinbase':False}
        plan=S.plan_from_coins(docs[src],[coin],S.address(S.public_script(docs[dst])),100000000,100000,102)
        request=d/'request.bin'; request.write_bytes(S.request(plan,0))
        w=[bytes.fromhex(x) for x in json.loads(run([signer,'sign-pipe',paths[src],request],input=keys[src]).stdout)]
        check(S.request(plan,0,w),'VALID','both_signatures_valid',src,dst)
        for i,label in ((2,'altered_classical_signature'),(3,'altered_pq_signature')):
            changed=w.copy();changed[i]=flip(changed[i])
            check(S.request(plan,0,changed),'INVALID',label,src,dst)
        # Only aggregate results and hashes, never keys or transaction frames.
    del keys
results['status']='PASS' if all(r['status']=='PASS' for r in results['checks']) else 'FAIL'
print(json.dumps(results,indent=2))
sys.exit(results['status']!='PASS')
