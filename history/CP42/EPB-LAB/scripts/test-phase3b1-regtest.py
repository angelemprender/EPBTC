#!/usr/bin/env python3
"""Finite private EPB phase-3B1 regtest, local machine only.
Actual node and ephemeral signer; no wallet, no public peers, no Colab generation.
"""
import argparse,copy,hashlib,json,os,pathlib,shutil,socket,subprocess,sys,tempfile,time
from decimal import Decimal
from io import BytesIO
import importlib.util
ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'upstream/bitcoin-core/test/functional'))
sys.path.insert(0,str(ROOT/'reference'))
from test_framework.blocktools import create_block,create_coinbase,add_witness_commitment
from test_framework.messages import CTransaction,CTxIn,CTxOut,COutPoint,CTxInWitness,CBlock
from test_framework.script import CScript
from monetary import allocate
spec=importlib.util.spec_from_file_location('wire_reference',ROOT/'scripts/test-phase3-policy.py')
wire=importlib.util.module_from_spec(spec);spec.loader.exec_module(wire)
GENESIS=json.loads((ROOT/'evidence/epb-lab-genesis-vector.json').read_text())['genesis']
COIN=100_000_000
def free_port():
    with socket.socket() as s:s.bind(('127.0.0.1',0));return s.getsockname()[1]
def run():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--bin-dir',type=pathlib.Path,default=ROOT/'.build/epb-core-lab/bin')
    ap.add_argument('--rust-dir',type=pathlib.Path,default=ROOT/'.build/epb-sidecar-target/release')
    ap.add_argument('--out',type=pathlib.Path,default=ROOT/'evidence/phase3b1/regtest-final')
    args=ap.parse_args();args.out.mkdir(parents=True,exist_ok=False)
    logdir=args.out;rows=[];details={}
    def passed(name,**details):
        row={'name':name,'status':'PASS',**details};rows.append(row);print(json.dumps(row),flush=True)
    def to_polym(value):return int(Decimal(value)*COIN)
    def role(i):return CScript(bytes.fromhex('07'+b'EPBLAB'.hex()+f'{i:02x}'+'7551'))
    def hashfile(p):return hashlib.sha256(p.read_bytes()).hexdigest()
    class Node:
        def __init__(self,root,name,bin_dir):
            self.name=name;self.data=root/name;self.data.mkdir(mode=0o700)
            self.rpc=free_port();self.bin=bin_dir;self.proc=None;self.starts=0;self.log=None
        def call(self,method,*params,raw=False,allow_fail=False):
            a=[str(self.bin/'bitcoin-cli'),'-regtest',f'-datadir={self.data}',f'-rpcport={self.rpc}','-rpcconnect=127.0.0.1','-rpcclienttimeout=20','-stdin',method]
            p=subprocess.run(a,input=''.join(str(v)+'\n' for v in params),capture_output=True,text=True,timeout=30)
            if p.returncode:
                if allow_fail:return {'rpc_error':p.stderr.strip(),'exit':p.returncode}
                raise RuntimeError(f'{method}: {p.stderr.strip()}')
            s=p.stdout.strip()
            return s if raw else json.loads(s,parse_float=Decimal) if s else None
        def start(self,allow_fail=False):
            self.starts+=1
            self.log=(logdir/f'{self.name}-{self.starts}.log').open('w')
            self.proc=subprocess.Popen([str(self.bin/'bitcoind'),'-regtest',f'-datadir={self.data}',f'-rpcport={self.rpc}','-rpcbind=127.0.0.1','-rpcallowip=127.0.0.1','-connect=0','-listen=0','-dnsseed=0','-fixedseeds=0','-listenonion=0','-natpmp=0','-discover=0','-server=1','-par=2','-assumevalid=0','-printtoconsole=1','-persistmempool=0'],stdout=self.log,stderr=subprocess.STDOUT)
            for _ in range(150):
                if self.proc.poll() is not None:
                    self.log.close()
                    if allow_fail:return False
                    raise RuntimeError(f'{self.name} start exited {self.proc.returncode}')
                try:self.call('getblockchaininfo');return True
                except (RuntimeError,subprocess.TimeoutExpired):time.sleep(.1)
            raise RuntimeError('start timeout')
        def stop(self):
            if self.proc is None:return
            if self.proc.poll() is None:
                try:self.call('stop',allow_fail=True);self.proc.wait(timeout=15)
                except Exception:self.proc.terminate();self.proc.wait(timeout=10)
            if self.log and not self.log.closed:self.log.close()
        def height(self):return self.call('getblockcount')
        def tip(self):return self.call('getbestblockhash',raw=True)
        def mine(self,n,script=b'\x51'):
            if n<=0:return []
            d=self.call('getdescriptorinfo','raw('+script.hex()+')')['descriptor']
            return self.call('generatetodescriptor',n,d)
        def coinbase(self,blockid,script):
            b=self.call('getblock',blockid,2)
            for o in b['tx'][0]['vout']:
                if o['scriptPubKey']['hex']==script.hex():
                    return {'txid':b['tx'][0]['txid'],'vout':o['n'],'amount':to_polym(o['value']),'script':script,'created':b['height']}
            raise RuntimeError('coinbase output absent')
        def utxo(self,c):return self.call('gettxout',c['txid'],c['vout'],'false')
        def block(self,txs=(),script=b'\x51',extra=()):
            t=self.call('getblocktemplate',json.dumps({'rules':['segwit']}))
            h=t['height'];rewards=allocate(h)
            cb=create_coinbase(h,nValue=0,script_pubkey=CScript(script))
            cb.vout[0].nValue=rewards.miner_subsidy
            for i,v in enumerate((rewards.creator_periodic,rewards.custodian,rewards.creator_initial),1):
                if v:cb.vout.append(CTxOut(v,role(i)))
            for s in extra:cb.vout.append(CTxOut(0,CScript(s)))
            b=create_block(tmpl=t,coinbase=cb,txlist=list(txs))
            add_witness_commitment(b);b.hashMerkleRoot=b.calc_merkle_root();b.solve()
            return b
        def submit(self,b,allow_fail=False):
            return self.call('submitblock',b.serialize().hex(),raw=True,allow_fail=allow_fail)
        def accept(self,b):
            r=self.submit(b)
            assert r=='',(r,b.hash_hex)
            assert self.tip()==b.hash_hex,(self.tip(),b.hash_hex)
        def reject(self,b,reason):
            before=self.tip();r=self.submit(b);assert reason in r,(reason,r)
            assert self.tip()==before
    signer=None;nodes=[]
    os.umask(0o077)
    try:
        with tempfile.TemporaryDirectory(prefix='epb-pq-b1-') as tmp:
            tmp=pathlib.Path(tmp)
            bindir=tmp/'bin';bindir.mkdir()
            for name in ('bitcoind','bitcoin-cli'):shutil.copy2(args.bin_dir/name,bindir/name)
            worker=bindir/'epb-policy-verify-lab';shutil.copy2(args.rust_dir/worker.name,worker)
            manifest=worker.with_suffix('.sha256');manifest.write_text(hashfile(worker)+'\n');manifest.chmod(0o600)
            details['node_sha256']=hashfile(bindir/'bitcoind');details['worker_sha256']=hashfile(worker)
            signer=subprocess.Popen([str((args.rust_dir/'epb-policy-test-signer').resolve())],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True)
            try:
                pub=json.loads(signer.stdout.readline());ml=bytes.fromhex(pub['ml']);slh=bytes.fromhex(pub['slh'])
                assert len(ml)==len(slh)==35 and ml[:3]==b'\x52\x21\x01' and slh[:3]==b'\x52\x21\x02'
                a=Node(tmp,'A',bindir);nodes.append(a);a.start()
                assert a.call('getblockhash',0,raw=True)==GENESIS
                assert a.call('getconnectioncount')==0
                passed('private_genesis_no_peers')
                # Every coinbase miner output is synthetic, no wallet. Mine only locally.
                coins=[]
                for _ in range(3):coins.append(a.coinbase(a.mine(1,ml)[0],ml))
                # Separate ordinary OP_FALSE coin and 65 zero-value protected coins
                # to verify mixed-script checks and deterministic work limits.
                work_block=a.block(script=b'\x00',extra=[ml]*65)
                a.accept(work_block)
                false_coin=a.coinbase(work_block.hash_hex,b'\x00')
                cb=a.call('getblock',work_block.hash_hex,2)['tx'][0]
                cap_coins=[{'txid':cb['txid'],'vout':o['n'],'amount':to_polym(o['value']),'script':ml,'created':4}
                           for o in cb['vout'] if o['scriptPubKey']['hex']==ml.hex()]
                assert len(cap_coins)==65 and all(c['amount']==0 for c in cap_coins)
                a.mine(114);assert a.height()==118
                assert all(a.utxo(c) is not None for c in coins+cap_coins+[false_coin])
                passed('protected_coinbases_mature',height=118,protected_outputs=68)
                def signed_tx(sources,dest,height,fee=1000):
                    tx=CTransaction();tx.version=2;tx.nLockTime=0
                    tx.vin=[CTxIn(COutPoint(int(c['txid'],16),c['vout']),CScript(),0xffffffff) for c in sources]
                    amount=sum(c['amount'] for c in sources)-fee
                    tx.vout=[CTxOut(amount,CScript(dest))]
                    tx.wit.vtxinwit=[CTxInWitness() for _ in sources]
                    facts=[(bytes.fromhex(c['txid']),c['vout'],0xffffffff,c['amount'],c['created'],c['script']) for c in sources]
                    for i in range(len(sources)):
                        if sources[i]['script'] not in (ml,slh):continue
                        r={'genesis':bytes.fromhex(GENESIS),'height':height,'version':2,'lock':0,'selected':i,'inputs':facts,'outputs':[(amount,dest)],'witness':[b'',b'',b'',b'']}
                        signer.stdin.write(wire.pack(r).hex()+'\n');signer.stdin.flush()
                        ans=json.loads(signer.stdout.readline());assert 'witness'in ans,ans
                        tx.wit.vtxinwit[i].scriptWitness.stack=[bytes.fromhex(x) for x in ans['witness']]
                    return tx
                # A transaction requiring 17 verifications must be rejected before
                # invoking a worker, regardless of witness contents.
                too_many=CTransaction();too_many.version=2
                too_many.vin=[CTxIn(COutPoint(int(c['txid'],16),c['vout']),CScript(),0xffffffff) for c in cap_coins[:17]]
                too_many.vout=[CTxOut(0,CScript(b'\x51'))]
                a.reject(a.block([too_many]),'bad-epb-pq-limit')
                passed('protected_input_transaction_limit_rejected')
                cap_txs=[signed_tx(cap_coins[k:k+16],b'\x51',119,fee=0) for k in range(0,65,16)]
                a.reject(a.block(cap_txs),'bad-epb-pq-limit')
                assert all(a.utxo(c) is not None for c in cap_coins)
                passed('protected_input_block_limit_rejected_without_utxo_change')
                migrate=signed_tx(coins[:2],slh,120)
                a.reject(a.block([migrate]),'bad-epb-pq-creation');passed('suite2_creation_before_activation_rejected')
                # Creation gate applies to coinbase too; legacy and unknown suite rejected.
                a.reject(a.block(script=b'\x52\x20'+b'\x11'*32),'bad-epb-pq-creation')
                a.reject(a.block(script=b'\x52\x21\x7f'+b'\x22'*32),'bad-epb-pq-creation')
                passed('legacy_unknown_coinbase_creation_rejected')
                a.mine(1);assert a.height()==119
                mixed=signed_tx([coins[2],false_coin],b'\x51',120)
                a.reject(a.block([mixed]),'block-script-verify-flag-failed')
                assert a.utxo(coins[2]) is not None and a.utxo(false_coin) is not None
                passed('ordinary_script_failure_in_mixed_protected_transaction')
                # Mempool intentionally restricted even when signature would be valid.
                pool=a.call('testmempoolaccept',json.dumps([migrate.serialize().hex()]))
                assert not pool[0]['allowed'] and 'epb-pq-mempool-deferred' in pool[0]['reject-reason'],pool
                passed('protected_mempool_deferred')
                bad=copy.deepcopy(migrate)
                w=bad.wit.vtxinwit[1].scriptWitness.stack;w[3]=bytes([w[3][0]^1])+w[3][1:]
                a.reject(a.block([bad]),'bad-epb-pq-authorization');passed('second_protected_input_bad_signature_rejected')
                bad=copy.deepcopy(migrate);bad.wit.vtxinwit[0].scriptWitness.stack=[]
                a.reject(a.block([bad]),'bad-epb-pq-authorization');passed('missing_witness_rejected')
                # All inputs signed. Proposal path must distinguish local integrity failure.
                valid=a.block([migrate]);old_tip=a.tip()
                manifest.write_text('00'*32+'\n')
                try:
                    proposal=a.call('getblocktemplate',json.dumps({'mode':'proposal','data':valid.serialize().hex(),'rules':['segwit']}),allow_fail=True,raw=True)
                    assert ('epb-pq-verifier-unavailable' in str(proposal) or 'verify' in str(proposal).lower()),proposal
                    assert a.proc.poll() is None and a.tip()==old_tip
                finally:manifest.write_text(hashfile(worker)+'\n')
                passed('proposal_integrity_mismatch_runtime_not_invalid')
                # Fault only this private copy of worker; no system or real funds involved.
                removed=worker.with_name('worker-removed')
                worker.rename(removed)
                try:
                    response=a.submit(valid,allow_fail=True)
                    a.proc.wait(timeout=30)
                    if a.log and not a.log.closed:a.log.close()
                    text=(logdir/'A-1.log').read_text(errors='replace')
                    assert 'epb-pq-verifier-unavailable' in text and 'stopping without declaring the block invalid' in text
                    passed('worker_missing_stops_node_no_invalid_verdict',rpc_result=str(response))
                finally:
                    removed.rename(worker)
                a.start()
                for _ in range(100):
                    if a.tip()==valid.hash_hex:break
                    # Block accepted to disk earlier; submitting again after restoring should work.
                    a.submit(valid,allow_fail=True);time.sleep(.1)
                assert a.tip()==valid.hash_hex and a.height()==120
                assert all(a.utxo(c) is None for c in coins[:2])
                target={'txid':migrate.txid_hex,'vout':0,'amount':migrate.vout[0].nValue,'script':slh,'created':120}
                assert a.utxo(target) is not None
                passed('same_block_recovers_without_reconsider',block=valid.hash_hex)
                # Actual disconnect/reconnect crossing activation height.
                a.call('invalidateblock',valid.hash_hex)
                assert a.height()==119 and all(a.utxo(c) is not None for c in coins[:2]) and a.utxo(target) is None
                a.call('reconsiderblock',valid.hash_hex)
                assert a.tip()==valid.hash_hex and a.utxo(target) is not None
                passed('activation_boundary_disconnect_reconnect')
                a.mine(19);assert a.height()==139
                a.reject(a.block(script=ml),'bad-epb-pq-creation')
                passed('retired_suite1_coinbase_rejected_at_140')
                # Existing suite1 output is still spendable, and suite2 actual authorization works.
                old=signed_tx([coins[2]],b'\x51',140)
                new=signed_tx([target],b'\x51',140)
                bad=copy.deepcopy(new);w=bad.wit.vtxinwit[0].scriptWitness.stack;w[2]=bytes([w[2][0]^1])+w[2][1:]
                a.reject(a.block([old,bad]),'bad-epb-pq-authorization')
                passed('suite2_invalid_classical_signature_rejected')
                final=a.block([old,new]);a.accept(final)
                assert a.height()==140 and a.utxo(coins[2]) is None and a.utxo(target) is None
                passed('old_suite_spend_and_suite2_spend_after_retirement')
                # The exact block maximum is accepted, using unchanged signatures
                # created earlier (they do not sign a block height).
                cap_valid=a.block(cap_txs[:4]);a.accept(cap_valid)
                assert a.height()==141 and all(a.utxo(c) is None for c in cap_coins[:64]) and a.utxo(cap_coins[64]) is not None
                passed('exact_64_protected_inputs_per_block_accepted')
                # Second independent node replays the actual accepted chain via local RPC, no peers.
                b=Node(tmp,'B',bindir);nodes.append(b);b.start()
                for h in range(1,a.height()+1):
                    bh=a.call('getblockhash',h,raw=True)
                    raw=a.call('getblock',bh,0,raw=True)
                    res=b.call('submitblock',raw,raw=True)
                    assert res=='',(h,res)
                assert b.tip()==a.tip() and b.height()==141
                assert all(b.utxo(c) is None for c in coins) and b.utxo(target) is None
                assert b.call('getconnectioncount')==a.call('getconnectioncount')==0
                assert all(b.utxo(c) is None for c in cap_coins[:64]) and b.utxo(cap_coins[64]) is not None
                passed('independent_node_replays_all_141_blocks',tip=b.tip())
                details.update({'final_height':a.height(),'final_tip':a.tip(),'genesis':GENESIS,'no_public_peers':True,'mempool_protected':'deferred','blocks_generated_local_only':True})
                for n in reversed(nodes):n.stop()
                passed('clean_shutdown_both_nodes')
            finally:
                for n in reversed(nodes):n.stop()
                if signer.stdin:signer.stdin.close()
                try:signer.wait(timeout=5)
                except subprocess.TimeoutExpired:signer.terminate();signer.wait(timeout=5)
    except Exception as exc:
        rows.append({'name':'suite','status':'FAIL','error':repr(exc)})
        raise
    finally:
        (logdir/'result.json').write_text(json.dumps({'status':'PASS' if rows and all(x['status']=='PASS' for x in rows) else 'FAIL','checks':rows,'details':details,'not_production':True},indent=2)+'\n')
if __name__=='__main__':run()
