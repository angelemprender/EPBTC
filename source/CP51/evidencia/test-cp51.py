#!/usr/bin/env python3
"""CP51 targeted integration, synthetic fixtures only; no daemon, no RPC, no live wallets."""
import hashlib,json,os,pathlib,secrets,subprocess,sys,tempfile
ROOT=pathlib.Path(__file__).resolve().parent
sys.dont_write_bytecode=True
sys.path.insert(0,str(ROOT/'runtime/wallet'))
import epbtc_sdk as S, wallet as W
OLD=ROOT/'old-wallet';NEW=ROOT/'runtime/wallet/bin/epb-wallet-rehearsal'
def check(cond,name,**extra):
    if not cond:raise RuntimeError(name)
    row={'check':name,'status':'PASS',**extra};checks.append(row);print(json.dumps(row),flush=True)
def fixture(plan,raw):
    lines=[S.GEN,str(plan['height']),raw,str(len(plan['inputs']))]
    for i in plan['inputs']:lines.extend(str(i[k]) for k in ('txid','vout','amount_polym','created','script'))
    return '\n'.join(lines)+'\n'
def gate(which,plan,raw):
    r=subprocess.run([ROOT/which/'native-gate'],input=fixture(plan,raw),text=True,capture_output=True,check=True,timeout=30)
    return r.stdout.strip()
checks=[]
os.umask(0o077)
with tempfile.TemporaryDirectory(prefix='epb-cp51-lab-') as temp:
    t=pathlib.Path(temp);password=secrets.token_urlsafe(32)
    for suite in (1,2,3):
        wallet=t/f'old-wallet-{suite}'
        S.SIGNER=OLD
        doc=W.create(wallet,suite,password)
        before=hashlib.sha256((wallet/'vault.gpg').read_bytes()).hexdigest()
        src=S.public_script(doc);dest=S.address(src)
        coin={'txid':hashlib.sha256(f'CP51 synthetic prevout {suite}'.encode()).hexdigest(),'vout':0,'amount_polym':100000000,'created':1,'script':src.hex(),'coinbase':True}
        plan=S.plan_from_coins(doc,[coin],dest,40000000,100000,102)
        old=W.sign(wallet,plan,password)
        S.SIGNER=NEW
        d=W.unlock(wallet,password)
        new=W.sign(wallet,plan,password)
        check(S.public_script(d)==src and hashlib.sha256((wallet/'vault.gpg').read_bytes()).hexdigest()==before,'existing_encrypted_wallet_read_only',suite=suite)
        check(new['txid']==old['txid'] and new['raw']!=old['raw'] and new['vsize']==old['vsize'],'same_txid_and_size_new_witness',suite=suite)
        expected='VALID VALID 1'
        check(gate('gate',plan,new['raw'])==expected,'candidate_wallet_native_block_and_mempool_gate',suite=suite)
        check(gate('oldgate',plan,new['raw'])==expected and gate('gate',plan,old['raw'])==expected,'cross_version_native_gate',suite=suite)
        # Only a synthetic wallet fixture; no broadcast and no external system.
        w=W.unlock(wallet,password,S.request(plan,0));w[3]=bytes([w[3][0]^1])+w[3][1:]
        check(gate('gate',plan,S.serialize(plan,[w]).hex())=='INVALID INVALID 1','native_gate_rejects_modified_synthetic_witness',suite=suite)
print(json.dumps({'status':'PASS','checks':checks,'scope':'unchanged CP44 wallet/SDK; actual candidate Rust binaries; exact CP42 C++ gate on synthetic coins; no full daemon or P2P; no real chain or keys'}),flush=True)
