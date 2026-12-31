#!/usr/bin/env python3
"""Finite private EPB phase-3B2 regtest, local machine only.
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
    ap.add_argument('--out',type=pathlib.Path,default=ROOT/'evidence/phase3b2/regtest-final')
    args=ap.parse_args();args.out.mkdir(parents=True,exist_ok=False)
    logdir=args.out;rows=[];details={}
    def passed(name,**details):
        row={'name':name,'status':'PASS',**details};rows.append(row);print(json.dumps(row),flush=True)
    def to_polym(value):return int(Decimal(value)*COIN)
    def role(i):return CScript(bytes.fromhex('07'+b'EPBLAB'.hex()+f'{i:02x}'+'7551'))
    def hashfile(p):return hashlib.sha256(p.read_bytes()).hexdigest()
    class Node:
        def __init__(self,root,name,bin_dir,listen=False):
            self.name=name;self.data=root/name;self.data.mkdir(mode=0o700)
            self.rpc=free_port();self.p2p=free_port();self.listen=listen;self.bin=bin_dir;self.proc=None;self.starts=0;self.log=None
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
            self.proc=subprocess.Popen([str(self.bin/'bitcoind'),'-regtest',f'-datadir={self.data}',f'-rpcport={self.rpc}','-rpcbind=127.0.0.1','-rpcallowip=127.0.0.1','-connect=0',f'-listen={int(self.listen)}',f'-port={self.p2p}',*([f'-bind=127.0.0.1:{self.p2p}'] if self.listen else []),'-onlynet=ipv4','-acceptnonstdtxn=1','-dnsseed=0','-fixedseeds=0','-listenonion=0','-natpmp=0','-discover=0','-server=1','-par=2','-assumevalid=0','-printtoconsole=1','-persistmempool=0'],stdout=self.log,stderr=subprocess.STDOUT)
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
            for s,amount in extra:
                cb.vout[0].nValue-=amount
                cb.vout.append(CTxOut(amount,CScript(s)))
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
    def wait(pred, label, timeout=55):
        end=time.monotonic()+timeout
        while time.monotonic()<end:
            if pred():return
            time.sleep(.15)
        raise AssertionError('timeout: '+label)
    def allowed(n,tx):
        return n.call('testmempoolaccept',json.dumps([tx.serialize().hex()]))[0]
    def reject(n,tx,reason):
        r=allowed(n,tx)
        assert not r['allowed'] and reason in r.get('reject-reason',''),(reason,r)
    def send(n,tx):
        assert n.call('sendrawtransaction',tx.serialize().hex(),raw=True)==tx.txid_hex
        assert tx.txid_hex in n.call('getrawmempool')
    def pool(n,tx):return tx.txid_hex in n.call('getrawmempool')
    def template(n):return n.call('getblocktemplate',json.dumps({'rules':['segwit']}))
    def outpoint(tx,vout,height):
        o=tx.vout[vout]
        return {'txid':tx.txid_hex,'vout':vout,'amount':o.nValue,'script':bytes(o.scriptPubKey),'created':height}
    nodes=[];bridges=[];signer=None;os.umask(0o077)
    try:
        with tempfile.TemporaryDirectory(prefix='epb-pq-b2-') as tmp:
            tmp=pathlib.Path(tmp)
            bindir=tmp/'bin';bindir.mkdir()
            for name in ('bitcoind','bitcoin-cli'):shutil.copy2(args.bin_dir/name,bindir/name)
            worker=bindir/'epb-policy-verify-lab';shutil.copy2(args.rust_dir/worker.name,worker)
            manifest=worker.with_suffix('.sha256');manifest.write_text(hashfile(worker)+'\n');manifest.chmod(0o600)
            details['node_sha256']=hashfile(bindir/'bitcoind');details['worker_sha256']=hashfile(worker)
            signer=subprocess.Popen([str((args.rust_dir/'epb-policy-test-signer').resolve())],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True)
            tunnel=(args.rust_dir/'epb-tunnel-lab').resolve()
            details['tunnel_sha256']=hashfile(tunnel)
            keys=tmp/'keys';keys.mkdir(mode=0o700)
            for key in ('a','b'):
                pub=subprocess.check_output([str(tunnel),'keygen',str(keys/(key+'.key'))],text=True,timeout=10)
                (keys/(key+'.json')).write_text(pub)
            bridge_round=0
            def stop_bridges():
                for proc in bridges:
                    if proc.poll() is None:
                        proc.terminate()
                        try:proc.wait(timeout=5)
                        except subprocess.TimeoutExpired:proc.kill();proc.wait(timeout=5)
                bridges.clear()
            def connect(a,b):
                nonlocal bridge_round
                bridge_round+=1
                front,remote=free_port(),free_port()
                assert front!=remote and front!=b.p2p and remote!=b.p2p
                for name,cmd in [
                    ('responder',[str(tunnel),'accept',str(keys/'b.key'),str(keys/'a.json'),GENESIS,'42'*32,'1',str(remote),str(b.p2p)]),
                    ('initiator',[str(tunnel),'connect',str(keys/'a.key'),str(keys/'b.json'),GENESIS,'42'*32,'1',str(front),str(remote)])
                ]:
                    log=logdir/f'bridge-{bridge_round}-{name}.log'
                    with log.open('w') as f:proc=subprocess.Popen(cmd,stdout=f,stderr=subprocess.STDOUT)
                    bridges.append(proc)
                    wait(lambda: 'bridge ready on loopback' in log.read_text(),name+' ready')
                a.call('setnetworkactive','true')
                b.call('setnetworkactive','true')
                a.call('addnode',f'127.0.0.1:{front}','onetry')
                wait(lambda:len(a.call('getpeerinfo'))==len(b.call('getpeerinfo'))==1 and a.call('getpeerinfo')[0]['version']>0 and b.call('getpeerinfo')[0]['version']>0,'P2P handshake')
                assert a.call('getpeerinfo')[0]['addr']==f'127.0.0.1:{front}'
            def partition(a,b):
                a.call('setnetworkactive','false')
                b.call('setnetworkactive','false')
                wait(lambda:a.call('getconnectioncount')==b.call('getconnectioncount')==0,'partition')
                stop_bridges()
            try:
                pub=json.loads(signer.stdout.readline());ml=bytes.fromhex(pub['ml']);slh=bytes.fromhex(pub['slh'])
                ordinary=b'\x04test\x75\x51'
                alternate=b'\x04fork\x75\x51'
                unknown=b'\x53\x20'+b'\x77'*32
                a=Node(tmp,'A',bindir);b=Node(tmp,'B',bindir,True);nodes.extend([a,b])
                a.start();b.start()
                assert a.tip()==b.tip()==GENESIS and a.call('getconnectioncount')==b.call('getconnectioncount')==0
                coins=[a.coinbase(a.mine(1,ml)[0],ml) for _ in range(6)]
                work=a.block(script=b'\x00',extra=[(ml,100000) for _ in range(65)]+[(unknown,100000)])
                a.accept(work)
                false_coin=a.coinbase(work.hash_hex,b'\x00')
                other=a.coinbase(work.hash_hex,unknown)
                cb=a.call('getblock',work.hash_hex,2)['tx'][0]
                cap=[{'txid':cb['txid'],'vout':o['n'],'amount':to_polym(o['value']),'script':ml,'created':7} for o in cb['vout'] if o['scriptPubKey']['hex']==ml.hex()]
                assert len(cap)==65 and all(c['amount']==100000 for c in cap)
                a.mine(111);assert a.height()==118
                connect(a,b);wait(lambda:b.tip()==a.tip(),'initial protected chain sync')
                passed('independent_nodes_sync_118_blocks_over_pq_tunnel')
                def signed_tx(sources,dest,height,fee=10000):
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
                migration=signed_tx(coins[:2],slh,120)
                reject(a,migration,'bad-epb-pq-creation')
                passed('next_height_pre_activation_creation_rejected')
                a.mine(1);wait(lambda:b.tip()==a.tip(),'height 119')
                assert a.height()==b.height()==119
                # Same txid, corrupt witness only, followed by valid authorization.
                bad=copy.deepcopy(migration);w=bad.wit.vtxinwit[1].scriptWitness.stack;w[3]=bytes([w[3][0]^1])+w[3][1:]
                assert bad.txid_hex==migration.txid_hex and bad.wtxid_hex!=migration.wtxid_hex
                reject(a,bad,'bad-epb-pq-authorization')
                passed('bad_second_witness_rejected_in_mempool')
                missing=copy.deepcopy(migration);missing.wit.vtxinwit[0].scriptWitness.stack=[]
                reject(a,missing,'bad-epb-pq-authorization')
                passed('missing_witness_rejected_in_mempool')
                mixed=signed_tx([coins[2],false_coin],ordinary,120)
                reject(a,mixed,'script-verify-flag-failed')
                mixed_unknown=signed_tx([coins[2],other],ordinary,120)
                reject(a,mixed_unknown,'script-verify-flag-failed')
                passed('normal_and_unknown_witness_policy_still_enforced_for_other_inputs')
                manifest.write_text('00'*32+'\n')
                try:
                    reject(a,migration,'epb-pq-verifier-unavailable')
                    assert a.proc.poll() is None and not pool(a,migration)
                finally:manifest.write_text(hashfile(worker)+'\n')
                passed('local_worker_error_no_shutdown_or_mempool_accept')
                assert allowed(a,migration)['allowed']
                send(a,migration)
                wait(lambda:pool(b,migration),'protected migration relayed over tunnel')
                passed('valid_same_txid_accepted_and_relayed_after_worker_restore')
                child=signed_tx([outpoint(migration,0,120)],ordinary,120)
                reject(a,child,'epb-pq-confirmed-inputs-required')
                passed('unconfirmed_protected_parent_deferred')
                assert migration.txid_hex in [x['txid'] for x in template(a)['transactions']]
                passed('protected_transaction_in_real_mining_template')
                # Partition after both nodes have the tx. A confirms it; B creates
                # two different, empty blocks. No invalidation RPC is used.
                partition(a,b)
                original=a.mine(1)[0];assert a.height()==120 and not pool(a,migration)
                assert a.utxo(outpoint(migration,0,120)) is not None
                # A protected child of the now-confirmed output is eligible on A.
                # Reorg will turn its parent back into a mempool transaction.
                reorg_child=signed_tx([outpoint(migration,0,120)],ordinary,121,fee=21000)
                send(a,reorg_child)
                b.accept(b.block(script=alternate));b.accept(b.block(script=alternate))
                assert b.height()==121 and b.tip()!=a.tip()
                connect(a,b);wait(lambda:a.tip()==b.tip() and a.height()==121,'natural heavier branch')
                assert a.utxo(outpoint(migration,0,120)) is None
                assert all(a.utxo(c) is not None for c in coins[:2])
                wait(lambda:pool(a,migration),'reorg resurrection')
                passed('natural_p2p_reorg_resurrects_valid_protected_spend',old_tip=original,new_tip=a.tip())
                assert not pool(a,reorg_child)
                reject(a,reorg_child,'epb-pq-confirmed-inputs-required')
                passed('reorg_evicts_child_when_protected_parent_loses_confirmation')
                a.mine(1);wait(lambda:b.tip()==a.tip(),'reconfirmation at 122')
                target=outpoint(migration,0,122)
                assert a.height()==122 and b.utxo(target) is not None and not pool(a,migration)
                passed('same_signature_reconfirmed_after_height_change')
                # Test the second suite in ordinary relay/confirmation.
                child=signed_tx([target],ordinary,123,fee=20000)
                send(a,child);wait(lambda:pool(b,child),'suite 2 relay')
                a.mine(1);wait(lambda:b.tip()==a.tip(),'suite 2 block')
                assert a.utxo(target) is None and b.utxo(target) is None
                passed('suite2_spend_relays_and_confirms')
                a.mine(15);wait(lambda:b.tip()==a.tip(),'height 138')
                assert a.height()==138
                expiring=signed_tx([coins[3]],ml,139)
                send(a,expiring);wait(lambda:pool(b,expiring),'suite1 creation relayed')
                # Do not mine expiring tx; step to height 139, where next block
                # is 140 and creation is retired. Both pools must evict it.
                a.accept(a.block(script=alternate));wait(lambda:b.tip()==a.tip(),'retirement height')
                assert a.height()==139 and not pool(a,expiring) and not pool(b,expiring)
                reject(a,expiring,'bad-epb-pq-creation')
                assert expiring.txid_hex not in [x['txid'] for x in template(a)['transactions']]
                passed('forward_boundary_evicts_retired_suite_creation_both_nodes')
                old_spend=signed_tx([coins[3]],ordinary,140)
                send(a,old_spend);wait(lambda:pool(b,old_spend),'historic suite relay')
                a.mine(1);wait(lambda:b.tip()==a.tip(),'historic suite confirmation')
                assert a.height()==140 and a.utxo(coins[3]) is None and b.utxo(coins[3]) is None
                passed('retired_suite_historical_spend_remains_relayable')
                # Count cap via actual mempool admission and templates; no
                # protected unconfirmed inputs allowed.
                too_many=CTransaction();too_many.version=2
                too_many.vin=[CTxIn(COutPoint(int(c['txid'],16),c['vout']),CScript(),0xffffffff) for c in cap[:17]]
                too_many.vout=[CTxOut(0,CScript(ordinary))]
                reject(a,too_many,'bad-epb-pq-limit')
                passed('per_transaction_limit_applied_before_worker')
                chunks=[signed_tx(cap[i:i+16],ordinary,141,fee=100000 if i<64 else 2000) for i in range(0,65,16)]
                for tx in chunks:send(a,tx)
                wait(lambda:all(pool(b,x) for x in chunks),'all 65 inputs relayed')
                templateids={x['txid'] for x in template(a)['transactions']}
                count=sum(len(x.vin) for x in chunks if x.txid_hex in templateids)
                assert count==64,count
                passed('template_selects_exactly_64_of_65_protected_inputs',selected=count)
                a.mine(1);wait(lambda:b.tip()==a.tip(),'cap block relay')
                assert a.height()==141 and all(a.utxo(c) is None for c in cap[:64]) and a.utxo(cap[64]) is not None
                assert pool(a,chunks[-1]) and pool(b,chunks[-1])
                passed('cap_block_confirms_64_leaves_remainder_in_mempool')
                a.mine(1);wait(lambda:b.tip()==a.tip(),'remainder block relay')
                assert a.height()==b.height()==142 and all(a.utxo(c) is None and b.utxo(c) is None for c in cap)
                assert a.call('getrawmempool')==b.call('getrawmempool')==[]
                passed('remaining_protected_input_confirmed_next_block')
                details.update({'final_height':a.height(),'final_tip':a.tip(),'network':'private TCP loopback through hybrid BPQA tunnels','natural_reorg':True,'confirmed_inputs_only_for_protected_relay':True,'no_public_peers':True})
                for n in reversed(nodes):n.stop()
                passed('clean_shutdown')
            finally:
                for n in reversed(nodes):n.stop()
                stop_bridges()
                if signer.stdin:signer.stdin.close()
                try:signer.wait(timeout=5)
                except subprocess.TimeoutExpired:signer.terminate();signer.wait(timeout=5)
    except Exception as e:
        rows.append({'name':'suite','status':'FAIL','error':repr(e)})
        raise
    finally:
        (logdir/'result.json').write_text(json.dumps({'status':'PASS' if rows and all(x['status']=='PASS' for x in rows) else 'FAIL','checks':rows,'details':details,'not_production':True},indent=2)+'\n')
if __name__=='__main__':run()
