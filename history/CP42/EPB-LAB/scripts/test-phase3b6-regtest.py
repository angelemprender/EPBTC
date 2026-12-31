#!/usr/bin/env python3
"""Finite private EPB phase-3B6 regtest, local machine only.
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
from test_framework.messages import CTransaction,CTxIn,CTxOut,COutPoint,CTxInWitness,CBlock, CInv, MSG_WTX, msg_inv, msg_tx, MAGIC_BYTES
from test_framework.p2p import NetworkThread, P2PInterface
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
    ap.add_argument('--baseline-dir',type=pathlib.Path,default=ROOT/'.build/cp13-baseline')
    ap.add_argument('--rust-dir',type=pathlib.Path,default=ROOT/'.build/epb-sidecar-target/release')
    ap.add_argument('--out',type=pathlib.Path,default=ROOT/'evidence/phase3b6/regtest-final')
    args=ap.parse_args();args.out.mkdir(parents=True,exist_ok=False)
    logdir=args.out;rows=[];details={}
    def passed(name,**details):
        row={'name':name,'status':'PASS',**details};rows.append(row);print(json.dumps(row),flush=True)
    def to_polym(value):return int(Decimal(value)*COIN)
    def role(i):return CScript(bytes.fromhex('07'+b'EPBLAB'.hex()+f'{i:02x}'+'7551'))
    def hashfile(p):return hashlib.sha256(p.read_bytes()).hexdigest()
    class Node:
        def __init__(self,root,name,bin_dir,listen=False,connect_to=None):
            self.name=name;self.data=root/name;self.data.mkdir(mode=0o700)
            self.rpc=free_port();self.p2p=free_port();self.listen=listen;self.connect_to=connect_to;self.bin=bin_dir;self.proc=None;self.starts=0;self.log=None
        def call(self,method,*params,raw=False,allow_fail=False):
            a=[str(self.bin/'bitcoin-cli'),'-regtest',f'-datadir={self.data}',f'-rpcport={self.rpc}','-rpcconnect=127.0.0.1','-rpcclienttimeout=20','-stdin',method]
            p=subprocess.run(a,input=''.join(str(v)+'\n' for v in params),capture_output=True,text=True,timeout=30)
            if p.returncode:
                if allow_fail:return {'rpc_error':p.stderr.strip(),'exit':p.returncode}
                raise RuntimeError(f'{method}: {p.stderr.strip()}')
            s=p.stdout.strip()
            return s if raw else json.loads(s,parse_float=Decimal) if s else None
        def start(self,allow_fail=False,extra=()):
            self.starts+=1
            self.log=(logdir/f'{self.name}-{self.starts}.log').open('w')
            self.proc=subprocess.Popen([str(self.bin/'bitcoind'),'-regtest',f'-datadir={self.data}',f'-rpcport={self.rpc}','-rpcbind=127.0.0.1','-rpcallowip=127.0.0.1',f'-connect={self.connect_to or 0}',f'-listen={int(self.listen)}',f'-port={self.p2p}',*([f'-bind=127.0.0.1:{self.p2p}'] if self.listen else []),'-onlynet=ipv4','-acceptnonstdtxn=0','-dnsseed=0','-fixedseeds=0','-listenonion=0','-natpmp=0','-discover=0','-server=1','-par=2','-assumevalid=0','-printtoconsole=1','-persistmempool=0',*extra],stdout=self.log,stderr=subprocess.STDOUT)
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
    def wait(pred,label,timeout=90):
        end=time.monotonic()+timeout
        while time.monotonic()<end:
            if pred():return
            time.sleep(.15)
        raise AssertionError('timeout: '+label)
    def pool(n,tx):return tx.txid_hex in n.call('getrawmempool')
    def allowed(n,tx):return n.call('testmempoolaccept',json.dumps([tx.serialize().hex()]))[0]
    def reject(n,tx,reason):
        r=allowed(n,tx);assert not r['allowed'] and reason in r.get('reject-reason',''),(reason,r)
    def send(n,tx):
        assert n.call('sendrawtransaction',tx.serialize().hex(),raw=True)==tx.txid_hex
        assert pool(n,tx)
    def package(n,txs):
        result=n.call('submitpackage',json.dumps([x.serialize().hex() for x in txs]))
        assert result['package_msg']=='success',result
        assert all(pool(n,x) for x in txs),result
        return result
    def outpoint(tx,vout,height):
        o=tx.vout[vout]
        return {'txid':tx.txid_hex,'vout':vout,'amount':o.nValue,'script':bytes(o.scriptPubKey),'created':height}
    def template(n):return n.call('getblocktemplate',json.dumps({'rules':['segwit']}))
    def rss(n):
        for line in pathlib.Path(f'/proc/{n.proc.pid}/status').read_text().splitlines():
            if line.startswith('VmRSS:'):return int(line.split()[1])
        raise RuntimeError('RSS missing')
    nodes=[];bridges=[];signer=None;os.umask(0o077)
    try:
        with tempfile.TemporaryDirectory(prefix='epb-pq-b6-') as tmp:
            tmp=pathlib.Path(tmp)
            def install(bindir,new=False):
                node_src=args.bin_dir if new else args.baseline_dir
                worker_src=args.rust_dir if new else args.baseline_dir
                for x in ('bitcoind','bitcoin-cli'):shutil.copy2(node_src/x,bindir/x)
                worker=bindir/'epb-policy-verify-lab';shutil.copy2(worker_src/worker.name,worker)
                manifest=worker.with_suffix('.sha256');manifest.write_text(hashfile(worker)+'\n');manifest.chmod(0o600)
            def stage(name):
                bindir=tmp/name;bindir.mkdir();install(bindir);return bindir
            abin,bbin,cbin=stage('A-bin'),stage('B-bin'),stage('C-bin')
            details['binaries']={'old_node':hashfile(abin/'bitcoind'),'old_worker':hashfile(abin/'epb-policy-verify-lab'),'new_node':hashfile(args.bin_dir/'bitcoind'),'new_worker':hashfile(args.rust_dir/'epb-policy-verify-lab')}
            assert details['binaries']['old_node']!=details['binaries']['new_node']
            assert details['binaries']['old_worker']!=details['binaries']['new_worker']
            tunnel=(args.baseline_dir/'epb-tunnel-lab').resolve()
            details['unchanged_transport_binary_sha256']=hashfile(tunnel)
            signer=subprocess.Popen([str((args.rust_dir/'epb-policy-test-signer').resolve())],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True)
            keys=tmp/'keys';keys.mkdir(mode=0o700)
            for key in ('a','b'):
                pub=subprocess.check_output([str(tunnel),'keygen',str(keys/(key+'.key'))],text=True,timeout=10)
                (keys/(key+'.json')).write_text(pub)
            front,remote=free_port(),free_port()
            a=Node(tmp,'A',abin,connect_to=f'127.0.0.1:{front}');b=Node(tmp,'B',bbin,listen=True)
            nodes.extend([a,b]);assert len({front,remote,a.rpc,b.rpc,a.p2p,b.p2p})==6
            bridge_round=0
            def stop_bridges():
                for proc in bridges:
                    if proc.poll() is None:
                        proc.terminate()
                        try:proc.wait(timeout=5)
                        except subprocess.TimeoutExpired:proc.kill();proc.wait(timeout=5)
                bridges.clear()
            def start_bridges(label,policy_a='42'*32,policy_b='42'*32,epoch_a=1,epoch_b=1):
                nonlocal bridge_round
                assert not bridges
                bridge_round+=1
                for name,cmd in [
                    ('responder',[str(tunnel),'accept-loop',str(keys/'b.key'),str(keys/'a.json'),GENESIS,policy_b,str(epoch_b),str(remote),str(b.p2p)]),
                    ('initiator',[str(tunnel),'connect-loop',str(keys/'a.key'),str(keys/'b.json'),GENESIS,policy_a,str(epoch_a),str(front),str(remote)])
                ]:
                    log=logdir/f'bridge-{label}-{name}.log'
                    with log.open('w') as f:proc=subprocess.Popen(cmd,stdout=f,stderr=subprocess.STDOUT)
                    bridges.append(proc)
                    wait(lambda:'bridge ready on loopback' in log.read_text(),name+' ready')
            def connected():
                x=a.call('getpeerinfo');y=b.call('getpeerinfo')
                return len(x)==len(y)==1 and x[0]['version']>0 and y[0]['version']>0 and x[0]['addr']==f'127.0.0.1:{front}'
            def snapshot(n):
                q=n.call('gettxoutsetinfo')
                return (q['bestblock'],q['hash_serialized_3'],q['txouts'])
            def sync(label):
                wait(lambda:a.tip()==b.tip(),label)
                assert snapshot(a)==snapshot(b)
            def upgrade(n):
                before=snapshot(n);start=time.monotonic()
                n.stop();install(n.bin,new=True);n.start()
                assert snapshot(n)==before
                wait(connected,'rolling upgrade reconnect')
                return (time.monotonic()-start)*1000
            try:
                pub=json.loads(signer.stdout.readline());ml=bytes.fromhex(pub['ml']);slh=bytes.fromhex(pub['slh']);ml87=bytes.fromhex(pub['ml87'])
                ordinary=b'\x00\x20'+hashlib.sha256(b'\x51').digest()
                alternate=b'\x00\x20'+hashlib.sha256(b'\x52').digest()
                unknown=b'\x53\x20'+b'\x77'*32
                def sign(sources,outputs,height):
                    tx=CTransaction();tx.version=2;tx.nLockTime=0
                    tx.vin=[CTxIn(COutPoint(int(c['txid'],16),c['vout']),CScript(),0xffffffff) for c in sources]
                    tx.vout=[CTxOut(a,CScript(s)) for a,s in outputs]
                    tx.wit.vtxinwit=[CTxInWitness() for _ in sources]
                    facts=[(bytes.fromhex(c['txid']),c['vout'],0xffffffff,c['amount'],c['created'],c['script']) for c in sources]
                    for i,c in enumerate(sources):
                        if c['script']==ordinary:tx.wit.vtxinwit[i].scriptWitness.stack=[b'\x51'];continue
                        if c['script'] not in (ml,slh,ml87):continue
                        r={'genesis':bytes.fromhex(GENESIS),'height':height,'version':2,'lock':0,'selected':i,'inputs':facts,'outputs':outputs,'witness':[b'',b'',b'',b'']}
                        signer.stdin.write(wire.pack(r).hex()+'\n');signer.stdin.flush()
                        ans=json.loads(signer.stdout.readline());assert 'witness'in ans,ans
                        tx.wit.vtxinwit[i].scriptWitness.stack=[bytes.fromhex(x) for x in ans['witness']]
                    return tx
                def pay(sources,dest,height,fee=10000):
                    return sign(sources,[(sum(c['amount'] for c in sources)-fee,dest)],height)
                b.start();start_bridges('original');a.start();wait(connected,'old nodes authenticated')
                assert a.tip()==b.tip()==GENESIS
                initial=a.block(script=ordinary,extra=[(ml,2000000)]*4+[(ordinary,2000000)]*8)
                a.accept(initial)
                def fixture(block,script):
                    q=a.call('getblock',block.hash_hex,2);cb=q['tx'][0]
                    return [{'txid':cb['txid'],'vout':o['n'],'amount':to_polym(o['value']),'script':script,'created':q['height']} for o in cb['vout'] if o['scriptPubKey']['hex']==script.hex() and to_polym(o['value'])==2000000]
                m=fixture(initial,ml);o=fixture(initial,ordinary)
                a.mine(118,ordinary)
                assert a.height()==119
                slh_block=a.block(script=ordinary,extra=[(slh,2000000)]*8);a.accept(slh_block)
                s=fixture(slh_block,slh)
                assert len(m)==4 and len(o)==8 and len(s)==8
                a.mine(119,ordinary);sync('old network mature history')
                assert a.height()==b.height()==239
                passed('two_unmodified_cp13_nodes_build_mature_history')
                # Update B alone before activation. A still has old executable.
                original_bridge_pids=[p.pid for p in bridges]
                old_a_pid=a.proc.pid
                upgrade_b_ms=upgrade(b)
                assert a.proc.pid==old_a_pid and [p.pid for p in bridges]==original_bridge_pids
                oldpay=pay([s[0]],slh,240)
                send(a,oldpay);wait(lambda:pool(b,oldpay),'old suite on mixed node versions')
                a.mine(1,ordinary);sync('mixed-version protected block')
                assert a.height()==240 and b.utxo(outpoint(oldpay,0,240)) is not None
                # New candidate rejects suite 3 before activation (old node
                # does not recognize it at all). Ordinary source avoids a
                # signer-side rejection and exercises native consensus policy.
                a.mine(8,ordinary);sync('height 248')
                early=pay([o[0]],ml87,250)
                reject(b,early,'bad-epb-pq-creation')
                reject(a,early,'bad-epb-pq-creation')
                pre=b.tip();b.reject(b.block([early],script=ordinary),'bad-epb-pq-creation');assert b.tip()==pre
                passed('rolling_upgrade_first_node_old_payments_continue_and_new_suite_early_rejected')
                a.mine(1,ordinary);sync('height 249')
                # Retain detached old validator C at the exact preactivation
                # state. C is never connected to the candidate network.
                before_a=snapshot(a)
                c=Node(tmp,'C-old-offline',cbin);nodes.append(c)
                assert len({a.rpc,b.rpc,c.rpc,a.p2p,b.p2p,c.p2p,front,remote})==8
                t=time.monotonic();a.stop();shutil.copytree(a.data,c.data,dirs_exist_ok=True)
                install(abin,new=True);a.start();assert snapshot(a)==before_a
                wait(connected,'second rolling upgrade reconnect')
                upgrade_a_with_copy_ms=(time.monotonic()-t)*1000
                c.start();assert c.call('getconnectioncount')==0 and snapshot(c)==before_a
                assert [p.pid for p in bridges]==original_bridge_pids
                passed('second_node_upgraded_in_place_no_reindex_and_detached_old_validator')
                # Height 250: migration of funds signed by the prior suite;
                # same old signature cannot authorize any different amount.
                migrate=pay([s[1],s[2]],ml87,250,fee=20000)
                send(a,migrate);send(a,early)
                wait(lambda:pool(b,migrate) and pool(b,early),'activation relay')
                a.mine(1,ordinary);sync('first suite3 block')
                assert a.height()==250
                assert a.utxo(outpoint(migrate,0,250)) is not None
                assert a.utxo(s[1]) is None and a.utxo(s[2]) is None
                assert migrate.vout[0].nValue==s[1]['amount']+s[2]['amount']-20000
                newblock=a.call('getblock',a.tip(),0,raw=True)
                old_result=c.call('submitblock',newblock,raw=True)
                assert 'bad-epb-pq-creation' in old_result and snapshot(c)==before_a
                assert c.call('getconnectioncount')==0
                c.stop()
                passed('activation_250_old_signed_funds_migrate_old_offline_validator_rejects',old_validator=old_result)
                # Spend both old and new in a single transaction after
                # activation with their own original signing requirements.
                mixed=pay([outpoint(migrate,0,250),s[3]],ml87,251,fee=20000)
                wrong=copy.deepcopy(mixed);w=wrong.wit.vtxinwit[0].scriptWitness.stack;w[3]=w[3][:-1]+bytes([w[3][-1]^1])
                reject(a,wrong,'bad-epb-pq-authorization')
                wrong_classical=copy.deepcopy(mixed);w=wrong_classical.wit.vtxinwit[0].scriptWitness.stack;w[2]=w[2][:-1]+bytes([w[2][-1]^1])
                reject(a,wrong_classical,'bad-epb-pq-authorization')
                wrong_shape=copy.deepcopy(mixed);w=wrong_shape.wit.vtxinwit[0].scriptWitness.stack;w[1]=w[1][:-1]
                reject(a,wrong_shape,'bad-epb-pq-authorization')
                send(a,mixed);wait(lambda:pool(b,mixed),'three-schedule mixed suite relay')
                a.mine(1,ordinary);sync('mixed suite block')
                assert a.utxo(outpoint(mixed,0,251)) is not None and a.utxo(outpoint(migrate,0,250)) is None
                passed('new_suite_requires_exact_shapes_and_both_signatures_mixed_spend_valid')
                a.mine(17,ordinary);sync('height 268')
                assert a.height()==268
                keep=pay([s[4]],slh,269);expire=pay([s[5]],slh,269)
                send(a,keep);send(a,expire);wait(lambda:pool(b,keep) and pool(b,expire),'retirement pending relay')
                a.accept(a.block([keep],script=ordinary));sync('height 269 retirement boundary')
                for n in (a,b):
                    assert not pool(n,expire) and not pool(n,keep)
                    reject(n,expire,'bad-epb-pq-creation')
                    assert n.utxo(outpoint(keep,0,269)) is not None and n.utxo(s[5]) is not None
                passed('suite2_creation_retired_at_270_existing_output_preserved_pending_creation_evicted')
                # Use 3 generations together: ML65 (height1), SLH (height269),
                # ML87 (height251). Old proofs remain necessary.
                three=pay([m[0],outpoint(keep,0,269),outpoint(mixed,0,251)],ml87,270,fee=30000)
                send(a,three);wait(lambda:pool(b,three),'three historical suites relay')
                a.mine(1,ordinary);sync('three suite historical spend')
                assert a.height()==270
                assert a.utxo(outpoint(three,0,270)) is not None
                assert a.utxo(m[0]) is None and a.utxo(outpoint(keep,0,269)) is None and a.utxo(outpoint(mixed,0,251)) is None
                passed('all_three_suites_verify_together_after_retirement')
                # Transport scope change, independent of authorization migration:
                # use exactly the original transport binary, same node processes.
                pids=[a.proc.pid,b.proc.pid];state=snapshot(a)
                digest=hashfile(ROOT/'spec/suite-registry-lab.json')
                stop_bridges();wait(lambda:a.call('getconnectioncount')==0 and b.call('getconnectioncount')==0,'old link closed')
                start_bridges('mismatch',policy_a=digest,policy_b='42'*32,epoch_a=2,epoch_b=1)
                wait(lambda:any('session failed/closed' in (logdir/f'bridge-mismatch-{n}.log').read_text() for n in ('initiator','responder')),'mismatched scope fails')
                assert a.call('getconnectioncount')<=1 and not connected()
                assert b.call('getconnectioncount')==0 and snapshot(a)==snapshot(b)==state
                stop_bridges();wait(lambda:a.call('getconnectioncount')==0,'mismatched link closed')
                t=time.monotonic();start_bridges('rotated',policy_a=digest,policy_b=digest,epoch_a=2,epoch_b=2)
                wait(connected,'matching new transport scope')
                a.mine(1,ordinary);sync('same nodes after scope rotation')
                rotation_ms=(time.monotonic()-t)*1000
                assert [a.proc.pid,b.proc.pid]==pids and a.height()==271
                passed('transport_scope_mismatch_closed_then_reconnect_new_scope_without_node_restart')
                # Actual full chainstate rebuild with all three suites.
                before=snapshot(b);t=time.monotonic();b.stop();b.start(extra=('-reindex-chainstate',))
                wait(lambda:b.height()==271,'chainstate rebuild complete',timeout=150)
                assert snapshot(b)==before
                assert b.call('verifychain',4,0)
                wait(connected,'reindex recovery peer')
                rebuild_ms=(time.monotonic()-t)*1000
                assert snapshot(a)==snapshot(b)
                passed('new_worker_rebuilds_entire_chainstate_and_all_historical_suites')
                details.update({'rolling_upgrade_first_ms':upgrade_b_ms,'rolling_upgrade_second_including_detached_copy_ms':upgrade_a_with_copy_ms,'transport_scope_rotation_and_next_block_ms':rotation_ms,'reindex_chainstate_verify_and_reconnect_ms':rebuild_ms,'registry_sha256':digest,'final_height':a.height(),'final_tip':a.tip(),'utxo_hash':snapshot(a)[1],'utxos':snapshot(a)[2],'no_public_peers':True,'no_new_genesis':True,'reused_node_data':True,'old_validator_rejects_new_suite':True,'transport_algorithms_unchanged':True})
                for n in reversed(nodes):n.stop()
                passed('clean_shutdown_final_same_utxo')
            finally:
                for n in reversed(nodes):n.stop()
                for proc in bridges:
                    if proc.poll() is None:
                        proc.terminate()
                        try:proc.wait(timeout=5)
                        except subprocess.TimeoutExpired:proc.kill();proc.wait(timeout=5)
                if signer.stdin:signer.stdin.close()
                try:signer.wait(timeout=5)
                except subprocess.TimeoutExpired:signer.terminate();signer.wait(timeout=5)
    except Exception as e:
        rows.append({'name':'suite','status':'FAIL','error':repr(e)})
        raise
    finally:
        (logdir/'result.json').write_text(json.dumps({'status':'PASS' if rows and all(x['status']=='PASS' for x in rows) else 'FAIL','checks':rows,'details':details,'not_production':True},indent=2)+'\n')
if __name__=='__main__':run()
