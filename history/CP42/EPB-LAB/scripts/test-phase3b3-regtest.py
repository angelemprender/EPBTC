#!/usr/bin/env python3
"""Finite private EPB phase-3B3 regtest, local machine only.
Actual node and ephemeral signer; no wallet, no public peers, no Colab generation.
"""
import argparse,copy,hashlib,json,os,pathlib,shutil,socket,subprocess,sys,tempfile,time,statistics,struct,resource,platform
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
    ap.add_argument('--baseline-dir',type=pathlib.Path,default=ROOT/'.build/cp10-baseline')
    ap.add_argument('--samples',type=int,default=9)
    ap.add_argument('--cache-only',action='store_true',help='Run only the same-process admission/proposal cache probe on the synthetic fixture.')
    ap.add_argument('--rust-dir',type=pathlib.Path,default=ROOT/'.build/epb-sidecar-target/release')
    ap.add_argument('--out',type=pathlib.Path,default=ROOT/'evidence/phase3b3/regtest-final')
    args=ap.parse_args();assert 5<=args.samples<=30;args.out.mkdir(parents=True,exist_ok=False)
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
            a=[str(self.bin/'bitcoin-cli'),'-regtest',f'-datadir={self.data}',f'-rpcport={self.rpc}','-rpcconnect=127.0.0.1','-rpcclienttimeout=180','-stdin',method]
            p=subprocess.run(a,input=''.join(str(v)+'\n' for v in params),capture_output=True,text=True,timeout=210)
            if p.returncode:
                if allow_fail:return {'rpc_error':p.stderr.strip(),'exit':p.returncode}
                raise RuntimeError(f'{method}: {p.stderr.strip()}')
            s=p.stdout.strip()
            return s if raw else json.loads(s,parse_float=Decimal) if s else None
        def start(self,allow_fail=False,assumevalid="0",extra=(),persist=True,par=2):
            self.starts+=1
            self.log=(logdir/f'{self.name}-{self.starts}.log').open('w')
            self.proc=subprocess.Popen([str(self.bin/'bitcoind'),'-regtest',f'-datadir={self.data}',f'-rpcport={self.rpc}','-rpcbind=127.0.0.1','-rpcallowip=127.0.0.1','-connect=0',f'-listen={int(self.listen)}',f'-port={self.p2p}',*([f'-bind=127.0.0.1:{self.p2p}'] if self.listen else []),'-onlynet=ipv4','-acceptnonstdtxn=1','-dnsseed=0','-fixedseeds=0','-listenonion=0','-natpmp=0','-discover=0','-server=1',f'-par={par}',f'-assumevalid={assumevalid}','-printtoconsole=1',f'-persistmempool={int(persist)}',*extra],stdout=self.log,stderr=subprocess.STDOUT)
            for _ in range(3000):
                if self.proc.poll() is not None:
                    self.log.close()
                    if allow_fail:return False
                    raise RuntimeError(f'{self.name} start exited {self.proc.returncode}')
                try:
                    self.call('getblockchaininfo')
                    if not self.call('getmempoolinfo')['loaded']:time.sleep(.1);continue
                    return True
                except (RuntimeError,subprocess.TimeoutExpired):time.sleep(.1)
            raise RuntimeError('start timeout')
        def stop(self):
            if self.proc is None:return
            if self.proc.poll() is None:
                try:self.call('stop',allow_fail=True);self.proc.wait(timeout=30)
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
    def snapshot(n):
        r=n.call('gettxoutsetinfo')
        return {'height':r['height'],'bestblock':r['bestblock'],'txouts':r['txouts'],'hash_serialized_3':r['hash_serialized_3'],'total_amount':str(r['total_amount'])}
    def allowed(n,tx):
        return n.call('testmempoolaccept',json.dumps([tx.serialize().hex()]))[0]
    def reject(n,tx,reason):
        r=allowed(n,tx)
        assert not r['allowed'] and reason in r.get('reject-reason',''),(reason,r)
    def send(n,tx):
        assert n.call('sendrawtransaction',tx.serialize().hex(),raw=True)==tx.txid_hex
        assert tx.txid_hex in n.call('getrawmempool')
    def outpoint(tx,vout,height):
        o=tx.vout[vout]
        return {'txid':tx.txid_hex,'vout':vout,'amount':o.nValue,'script':bytes(o.scriptPubKey),'created':height}
    def frame_batch(frames):
        return b'EPBB\x01'+struct.pack('>I',len(frames))+b''.join(struct.pack('>I',len(f))+f for f in frames)
    def verdict(exe,message):
        p=subprocess.run([str(exe)],input=message,capture_output=True,timeout=20)
        return (p.returncode,p.stdout.decode().strip())
    def measure_node_metrics(n):
        stat=pathlib.Path(f'/proc/{n.proc.pid}/stat').read_text()
        fields=stat[stat.rindex(')')+2:].split()
        # proc stat fields 14..17: self and waited-child user/system jiffies.
        cpu=sum(int(fields[i]) for i in (11,12,13,14))/os.sysconf('SC_CLK_TCK')
        mem={}
        for line in pathlib.Path(f'/proc/{n.proc.pid}/status').read_text().splitlines():
            if line.startswith(('VmRSS:','VmHWM:')):
                k,v=line.split(':');mem[k+'_KiB']=int(v.split()[0])
        return {'cpu_seconds_node_and_waited_children':cpu,**mem}
    def stats(x):
        return {'samples_ms':x,'median_ms':statistics.median(x),'min_ms':min(x),'max_ms':max(x)}
    nodes=[];signer=None;os.umask(0o077)
    bench={}
    try:
        with tempfile.TemporaryDirectory(prefix='epb-pq-b3-') as tmp:
            tmp=pathlib.Path(tmp)
            def stage(name,cpp,worker):
                bindir=tmp/name;bindir.mkdir()
                for x in ('bitcoind','bitcoin-cli'):shutil.copy2(cpp/x,bindir/x)
                w=bindir/'epb-policy-verify-lab';shutil.copy2(worker,w)
                manifest=w.with_suffix('.sha256');manifest.write_text(hashfile(w)+'\n');manifest.chmod(0o600)
                return bindir
            old=stage('old-bin',args.baseline_dir,args.baseline_dir/'epb-policy-verify-lab')
            new=stage('new-bin',args.bin_dir,args.rust_dir/'epb-policy-verify-lab')
            details['binary_hashes']={d.name:{f:hashfile(d/f) for f in ('bitcoind','bitcoin-cli','epb-policy-verify-lab')} for d in (old,new)}
            details['platform']={'machine':platform.machine(),'kernel':platform.release(),'logical_cpus':os.cpu_count(),'affinity_cpus':len(os.sched_getaffinity(0)),'samples':args.samples}
            signer=subprocess.Popen([str((args.rust_dir/'epb-policy-test-signer').resolve())],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True)
            try:
                pub=json.loads(signer.stdout.readline());ml=bytes.fromhex(pub['ml']);slh=bytes.fromhex(pub['slh'])
                ordinary=b'\x04test\x75\x51';alt=b'\x04fork\x75\x51'
                def sign(sources,outputs,height):
                    tx=CTransaction();tx.version=2;tx.nLockTime=0
                    tx.vin=[CTxIn(COutPoint(int(c['txid'],16),c['vout']),CScript(),0xffffffff) for c in sources]
                    tx.vout=[CTxOut(a,CScript(s)) for a,s in outputs]
                    tx.wit.vtxinwit=[CTxInWitness() for _ in sources]
                    facts=[(bytes.fromhex(c['txid']),c['vout'],0xffffffff,c['amount'],c['created'],c['script']) for c in sources]
                    requests=[]
                    for i,c in enumerate(sources):
                        if c['script'] not in (ml,slh):continue
                        r={'genesis':bytes.fromhex(GENESIS),'height':height,'version':2,'lock':0,'selected':i,'inputs':facts,'outputs':outputs,'witness':[b'',b'',b'',b'']}
                        signer.stdin.write(wire.pack(r).hex()+'\n');signer.stdin.flush()
                        ans=json.loads(signer.stdout.readline());assert 'witness'in ans,ans
                        r['witness']=[bytes.fromhex(x) for x in ans['witness']]
                        tx.wit.vtxinwit[i].scriptWitness.stack=r['witness']
                        requests.append(wire.pack(r))
                    return tx,requests
                def payment(sources,dest,height,fee=2500):
                    return sign(sources,[(sum(c['amount'] for c in sources)-fee,dest)],height)
                base=Node(tmp,'baseline',old);nodes.append(base);base.start()
                # One private fixture; both versions benchmark the same UTXOs and signatures.
                initial=base.block(script=ml,extra=[(ml,2000000) for _ in range(20)])
                base.accept(initial)
                cb=base.call('getblock',initial.hash_hex,2)['tx'][0]
                coins=[{'txid':cb['txid'],'vout':o['n'],'amount':to_polym(o['value']),'script':ml,'created':1} for o in cb['vout'] if o['scriptPubKey']['hex']==ml.hex()]
                assert len(coins)==21
                base.mine(118);assert base.height()==119
                each=(coins[0]['amount']-100000)//16
                outputs=[(each,slh)]*16
                migration,_=sign([coins[0]],outputs,120)
                send(base,migration);base.mine(1)
                assert base.height()==120
                slh_coins=[outpoint(migration,i,120) for i in range(16)]
                assert all(base.utxo(c) is not None for c in coins[1:]+slh_coins)
                snap120=snapshot(base);base.stop()
                candidate=Node(tmp,'candidate',new);nodes.append(candidate)
                shutil.copytree(base.data,candidate.data,dirs_exist_ok=True)
                passed('same_fixture_sources_and_confirmed_outputs',height=120,utxos=snap120['txouts'])
                cases={}
                for mode,sources,dest in [('ml_to_slh',coins[1:17],slh),('slh_to_ordinary',slh_coins,ordinary)]:
                    for count in (1,8,16):
                        tx,frames=payment(sources[:count],dest,121,fee=max(5000,count*4000))
                        cases[f'{mode}_{count}']=(tx,frames)
                if args.cache_only:
                    candidate.start()
                    tx=cases['ml_to_slh_16'][0]
                    manifest=new/'epb-policy-verify-lab.sha256'
                    assert allowed(candidate,tx)['allowed']
                    assert allowed(candidate,tx)['allowed']
                    assert candidate.call('getrawmempool')==[]
                    manifest.write_text('00'*32+'\n')
                    try:
                        reject(candidate,tx,'epb-pq-verifier-unavailable')
                        assert candidate.proc.poll() is None
                    finally:manifest.write_text(hashfile(new/'epb-policy-verify-lab')+'\n')
                    assert allowed(candidate,tx)['allowed']
                    passed('same_wtxid_warm_admission_still_requires_live_verified_worker')
                    b=candidate.block([tx])
                    proposal=json.dumps({'mode':'proposal','data':b.serialize().hex(),'rules':['segwit']})
                    assert candidate.call('getblocktemplate',proposal,raw=True)==''
                    manifest.write_text('00'*32+'\n')
                    try:
                        # Even after successful proposal checks, authorization
                        # is not implied by a script execution cache hit.
                        r=candidate.call('getblocktemplate',proposal,raw=True,allow_fail=True)
                        assert 'epb-pq-verifier-unavailable' in str(r),(r,candidate.tip())
                        assert candidate.proc.poll() is None and snapshot(candidate)==snap120
                    finally:manifest.write_text(hashfile(new/'epb-policy-verify-lab')+'\n')
                    assert candidate.call('getblocktemplate',proposal,raw=True)==''
                    candidate.accept(b)
                    assert candidate.height()==121 and all(candidate.utxo(c) is None for c in coins[1:17])
                    passed('warm_block_proposal_no_cache_bypass_same_block_then_accepted')
                    details['final_snapshot']=snapshot(candidate)
                    candidate.stop()
                    passed('clean_shutdown_cache_probe')
                    return
                # Cross-check complete batch against individual CP10 requests and
                # fail closed for final corrupted witness and malformed transport.
                for label,(tx,frames) in cases.items():
                    assert all(verdict(old/'epb-policy-verify-lab',f)==(0,'VALID') for f in frames),label
                    assert verdict(new/'epb-policy-verify-lab',frame_batch(frames))==(0,'VALID'),label
                    assert verdict(new/'epb-policy-verify-lab',frames[0])==(0,'VALID'),label
                    tampered=frames[:-1]+[frames[-1][:-1]+bytes([frames[-1][-1]^1])]
                    assert verdict(new/'epb-policy-verify-lab',frame_batch(tampered))==(2,'INVALID'),label
                passed('six_cases_batch_matches_individual_and_rejects_last_corrupt_witness')
                f=cases['ml_to_slh_1'][1][0]
                malformed=[b'EPBB\x01'+struct.pack('>I',0),frame_batch([f]*17),frame_batch([f])[:-1],frame_batch([f])+b'\x00',b'EPBB\x02'+frame_batch([f])[5:],frame_batch([b''])]
                assert all(verdict(new/'epb-policy-verify-lab',msg)==(1,'UNAVAILABLE') for msg in malformed)
                assert verdict(old/'epb-policy-verify-lab',frame_batch([f]))==(1,'UNAVAILABLE')
                passed('malformed_batch_and_incompatible_old_worker_fail_closed')
                # Direct process comparison: same logical requests/keys, old
                # one-shot each vs new per-transaction group. No parallel load.
                for label,(tx,frames) in cases.items():
                    timings={'CP10':[],'CP11':[]}
                    for i in range(args.samples):
                        for variant in (('CP10','CP11') if i%2==0 else ('CP11','CP10')):
                            begin=time.perf_counter_ns()
                            if variant=='CP10':
                                assert all(verdict(old/'epb-policy-verify-lab',f)==(0,'VALID') for f in frames)
                            else:assert verdict(new/'epb-policy-verify-lab',frame_batch(frames))==(0,'VALID')
                            timings[variant].append((time.perf_counter_ns()-begin)/1e6)
                    bench[label]={'inputs':len(frames),'old_payload_bytes':sum(map(len,frames)),'new_payload_bytes':len(frame_batch(frames)),'direct_worker':{k:stats(v) for k,v in timings.items()},'node_rpc':{}}
                passed('paired_worker_benchmarks_completed',cases=len(cases),samples_per_variant=args.samples)
                # Live node end-to-end comparison: same confirmed UTXO hash,
                # transaction bytes, release versions, CPU host and RPC shape.
                for tag,n in [('CP10',base),('CP11',candidate)]:
                    n.start()
                    assert snapshot(n)==snap120 and n.call('getrawmempool')==[]
                    for label,(tx,frames) in cases.items():
                        assert allowed(n,tx)['allowed'],label
                        first=measure_node_metrics(n);times=[]
                        for _ in range(args.samples):
                            start=time.perf_counter_ns()
                            assert allowed(n,tx)['allowed'],label
                            times.append((time.perf_counter_ns()-start)/1e6)
                        last=measure_node_metrics(n)
                        bench[label]['node_rpc'][tag]={**stats(times),'cpu_before':first,'cpu_after':last,'cpu_delta_seconds':last['cpu_seconds_node_and_waited_children']-first['cpu_seconds_node_and_waited_children']}
                    assert n.call('getrawmempool')==[]
                    # One cold template sample (not benchmark series); first
                    # call after restart/tx admission.
                    tx=cases['ml_to_slh_16'][0]
                    send(n,tx)
                    t=time.perf_counter_ns()
                    tpl=n.call('getblocktemplate',json.dumps({'rules':['segwit']}))
                    assert tx.txid_hex in [x['txid'] for x in tpl['transactions']]
                    bench['ml_to_slh_16'].setdefault('cold_template_ms',{})[tag]=(time.perf_counter_ns()-t)/1e6
                    n.stop()
                (logdir/'benchmark.json').write_text(json.dumps({'method':'same synthetic signed transactions, same UTXO state, local release binaries; wall including CLI; node CPU includes waited children; RSS/HWM node only; one cold template sample','cases':bench,'platform':details['platform']},indent=2)+'\n')
                passed('paired_node_admission_benchmarks_same_chain_and_transaction_bytes')
                # Candidate's mempool persisted the 16-input migration. Restart,
                # ensure revalidation not just stale dump. Preserve the dump.
                candidate.start();pending=cases['ml_to_slh_16'][0]
                assert candidate.call('getrawmempool')==[pending.txid_hex]
                assert snapshot(candidate)==snap120
                passed('protected_mempool_survives_clean_restart')
                candidate.call('savemempool')
                dump=candidate.data/'epb-pq-lab'/'mempool.dat'
                saved=dump.read_bytes()
                candidate.stop()
                manifest=(new/'epb-policy-verify-lab.sha256')
                manifest.write_text('00'*32+'\n')
                try:
                    candidate.start()
                    assert candidate.call('getrawmempool')==[] and snapshot(candidate)==snap120
                    assert '1 failed' in (logdir/f'candidate-{candidate.starts}.log').read_text()
                    candidate.stop()
                    passed('persisted_protected_tx_is_revalidated_worker_missing_integrity')
                finally:manifest.write_text(hashfile(new/'epb-policy-verify-lab')+'\n')
                dump.write_bytes(saved)
                candidate.start()
                assert candidate.call('getrawmempool')==[pending.txid_hex]
                passed('saved_tx_restored_after_verifier_recovery')
                # Confirm all 16; test candidate also with 16 SLH verifications.
                candidate.mine(1)
                assert candidate.height()==121 and all(candidate.utxo(c) is None for c in coins[1:17])
                slh_spend=cases['slh_to_ordinary_16'][0]
                # Corrupt last witness in a real tx; ensure same txid does not
                # poison the valid transaction or chainstate.
                bad=copy.deepcopy(slh_spend);w=bad.wit.vtxinwit[-1].scriptWitness.stack;w[-1]=w[-1][:-1]+bytes([w[-1][-1]^1])
                reject(candidate,bad,'bad-epb-pq-authorization')
                send(candidate,slh_spend);candidate.mine(1)
                assert candidate.height()==122 and all(candidate.utxo(c) is None for c in slh_coins)
                passed('batch_16_ml_and_16_slh_confirmed_last_bad_witness_rejected')
                # Old suite1 output created at next height 139. Persist it,
                # move tip to 139 without including it, then load the stale dump.
                candidate.mine(16);assert candidate.height()==138
                expiring,_=payment([coins[17]],ml,139,fee=8000)
                send(candidate,expiring);candidate.call('savemempool');stale=dump.read_bytes()
                candidate.accept(candidate.block(script=alt));assert candidate.height()==139
                assert candidate.call('getrawmempool')==[]
                snap139=snapshot(candidate);candidate.stop();dump.write_bytes(stale)
                candidate.start()
                assert candidate.call('getrawmempool')==[] and snapshot(candidate)==snap139
                assert '1 failed' in (logdir/f'candidate-{candidate.starts}.log').read_text()
                passed('stale_persisted_tx_rejected_against_retired_suite_policy')
                # Commit chainstate and save an eligible tx before an abrupt
                # process interruption. This is not an arbitrary power loss test.
                survivor,_=payment([coins[17]],ordinary,140,fee=8000)
                send(candidate,survivor);candidate.call('savemempool')
                assert snapshot(candidate)==snap139
                candidate.proc.kill();candidate.proc.wait(timeout=10);candidate.log.close()
                candidate.start()
                assert snapshot(candidate)==snap139 and candidate.call('getrawmempool')==[survivor.txid_hex]
                passed('abrupt_process_exit_recovers_committed_tip_and_saved_mempool')
                candidate.mine(1);assert candidate.height()==140
                # To exercise actual assumevalid skipping in unchanged Bitcoin
                # rules, bury block 120 by >2016 blocks of equivalent work.
                candidate.mine(2000);assert candidate.height()==2140
                final=snapshot(candidate)
                assert candidate.call('getrawmempool')==[]
                assert candidate.call('verifychain',4,0) is True
                passed('historical_verifychain_level4_completed',height=2140)
                candidate.stop()
                details['final_snapshot']=final
                details['assumevalid_height']=2140
                # Full rebuild from existing blk files on independent clone.
                reindex=Node(tmp,'reindex',new);nodes.append(reindex)
                shutil.copytree(candidate.data,reindex.data,dirs_exist_ok=True)
                start=time.perf_counter_ns()
                assert reindex.start(extra=('-reindex',),par=1)
                assert snapshot(reindex)==final
                reindex_ms=(time.perf_counter_ns()-start)/1e6
                reindex.stop()
                passed('full_reindex_reconstructs_identical_utxo_commitment',elapsed_ms=reindex_ms)
                # Actual assumevalid script skip, not just passing the argument.
                # Missing worker on a separately copied datadir must stop at
                # a protected spend despite ordinary script check skip.
                isolated=stage('assume-bin',args.bin_dir,args.rust_dir/'epb-policy-verify-lab')
                av=Node(tmp,'assumevalid',isolated);nodes.append(av)
                shutil.copytree(candidate.data,av.data,dirs_exist_ok=True)
                job=isolated/'epb-policy-verify-lab';removed=isolated/'worker-removed';job.rename(removed)
                try:
                    ok=av.start(allow_fail=True,assumevalid=final['bestblock'],extra=('-reindex-chainstate',))
                    assert not ok,'expected worker absence to stop rebuild'
                    log=(logdir/f'assumevalid-{av.starts}.log').read_text()
                    assert 'Disabling script verification at block #' in log,log[-4000:]
                    assert 'epb-pq-verifier-unavailable' in log and 'stopping without declaring the block invalid' in log,log[-4000:]
                    passed('assumevalid_actually_skips_ordinary_scripts_but_pq_gate_stops_without_worker')
                finally:removed.rename(job)
                start=time.perf_counter_ns()
                # Restart explicitly reindex-chainstate on the isolated copy,
                # never reconsider a block. Rebuild all historical UTXOs.
                assert av.start(assumevalid=final['bestblock'],extra=('-reindex-chainstate',))
                assert snapshot(av)==final
                log=(logdir/f'assumevalid-{av.starts}.log').read_text()
                assert 'Disabling script verification at block #' in log
                passed('reindex_chainstate_assumevalid_recovers_same_commitment_after_worker_restore',elapsed_ms=(time.perf_counter_ns()-start)/1e6)
                details['network']='isolated private local regtest; no peers'
                av.stop()
                passed('clean_shutdown_all_nodes')
            finally:
                for n in reversed(nodes):n.stop()
                if signer.stdin:signer.stdin.close()
                try:signer.wait(timeout=5)
                except subprocess.TimeoutExpired:signer.terminate();signer.wait(timeout=5)
    except Exception as e:
        rows.append({'name':'suite','status':'FAIL','error':repr(e)})
        raise
    finally:
        (logdir/'result.json').write_text(json.dumps({'status':'PASS' if rows and all(x['status']=='PASS' for x in rows) else 'FAIL','checks':rows,'details':details,'not_production':True},indent=2)+'\n')
if __name__=='__main__':run()
