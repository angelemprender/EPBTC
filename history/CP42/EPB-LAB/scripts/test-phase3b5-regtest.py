#!/usr/bin/env python3
"""Finite private EPB phase-3B5 regtest, local machine only.
Actual node and ephemeral signer; no wallet, no public peers, no Colab generation.
"""
import argparse,hashlib,json,os,pathlib,shutil,socket,subprocess,sys,tempfile,time,signal,threading,math,platform
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
import importlib.util
ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'upstream/bitcoin-core/test/functional'))
sys.path.insert(0,str(ROOT/'reference'))
from test_framework.blocktools import create_block,create_coinbase,add_witness_commitment
from test_framework.messages import CTransaction,CTxIn,CTxOut,COutPoint,CTxInWitness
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
    ap.add_argument('--out',type=pathlib.Path,default=ROOT/'evidence/phase3b5/regtest-final')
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
        def start(self,allow_fail=False):
            self.starts+=1
            self.log=(logdir/f'{self.name}-{self.starts}.log').open('w')
            self.proc=subprocess.Popen([str(self.bin/'bitcoind'),'-regtest',f'-datadir={self.data}',f'-rpcport={self.rpc}','-rpcbind=127.0.0.1','-rpcallowip=127.0.0.1',f'-connect={self.connect_to or 0}',f'-listen={int(self.listen)}',f'-port={self.p2p}',*([f'-bind=127.0.0.1:{self.p2p}'] if self.listen else []),'-onlynet=ipv4','-acceptnonstdtxn=0','-dnsseed=0','-fixedseeds=0','-listenonion=0','-natpmp=0','-discover=0','-server=1','-par=2','-assumevalid=0','-printtoconsole=1','-persistmempool=0'],stdout=self.log,stderr=subprocess.STDOUT)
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
    def template(n):return n.call('getblocktemplate',json.dumps({'rules':['segwit']}))
    def percentile(values,q):
        return sorted(values)[max(0,math.ceil(len(values)*q)-1)]
    def summary(values):
        return {'n':len(values),'p50':percentile(values,.5),'p95':percentile(values,.95),'p99':percentile(values,.99),'max':max(values)}
    hz=os.sysconf('SC_CLK_TCK')
    def stat(pid):
        # /proc stat: CPU seconds include reaped child times separately.
        try:
            rest=pathlib.Path(f'/proc/{pid}/stat').read_text().rsplit(')',1)[1].split()
            rss=int(rest[21])*os.sysconf('SC_PAGE_SIZE')//1024
            return {'ppid':int(rest[1]),'cpu_ticks':int(rest[11])+int(rest[12]),'child_ticks':int(rest[13])+int(rest[14]),'rss_KiB':rss,'threads':int(rest[17])}
        except (FileNotFoundError,ProcessLookupError):return None
    def child_stats(parents):
        # Some isolated Linux environments omit /proc/<pid>/task/*/children.
        # Enumerate local /proc entries and filter by observed actual PPID.
        out={}
        for entry in pathlib.Path('/proc').iterdir():
            if not entry.name.isdecimal():continue
            try:x=stat(int(entry.name))
            except PermissionError:continue
            if x and x['ppid'] in parents:out[int(entry.name)]=x
        return out
    def children(pid):return set(child_stats({pid}))
    def monitor(pids,stop,peaks):
        while True:
            alive={name:stat(pid) for name,pid in pids.items()}
            for name,x in alive.items():
                if x is None:continue
                peak=peaks.setdefault(name,{'rss_KiB':0,'threads':0})
                for key in peak:peak[key]=max(peak[key],x[key])
            # sample ephemeral verification subprocesses independently;
            # RSS sampling cannot guarantee observing all short-lived workers.
            workers=list(child_stats({pids['A'],pids['B']}).values())
            peak=peaks.setdefault('node_children_observed',{'count':0,'rss_KiB_sum':0})
            peak['count']=max(peak['count'],len(workers))
            peak['rss_KiB_sum']=max(peak['rss_KiB_sum'],sum(x['rss_KiB'] for x in workers))
            if stop.wait(.05):return
    nodes=[];bridges=[];signer=None;os.umask(0o077)
    try:
        with tempfile.TemporaryDirectory(prefix='epb-pq-b5-') as tmp:
            tmp=pathlib.Path(tmp)
            def stage(name):
                bindir=tmp/name;bindir.mkdir()
                for x in ('bitcoind','bitcoin-cli'):shutil.copy2(args.bin_dir/x,bindir/x)
                worker=bindir/'epb-policy-verify-lab';shutil.copy2(args.rust_dir/worker.name,worker)
                manifest=worker.with_suffix('.sha256');manifest.write_text(hashfile(worker)+'\n');manifest.chmod(0o600)
                return bindir
            abin,bbin=stage('A-bin'),stage('B-bin')
            amanifest=abin/'epb-policy-verify-lab.sha256'
            details['node_sha256']=hashfile(abin/'bitcoind');details['worker_sha256']=hashfile(abin/'epb-policy-verify-lab')
            tunnel=(args.rust_dir/'epb-tunnel-lab').resolve();details['tunnel_sha256']=hashfile(tunnel)
            signer=subprocess.Popen([str((args.rust_dir/'epb-policy-test-signer').resolve())],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True)
            keys=tmp/'keys';keys.mkdir(mode=0o700)
            for key in ('a','b'):
                pub=subprocess.check_output([str(tunnel),'keygen',str(keys/(key+'.key'))],text=True,timeout=10)
                (keys/(key+'.json')).write_text(pub)
            front,remote=free_port(),free_port()
            a=Node(tmp,'A',abin,connect_to=f'127.0.0.1:{front}');b=Node(tmp,'B',bbin,listen=True)
            nodes.extend([a,b]);assert len({front,remote,a.rpc,b.rpc,a.p2p,b.p2p})==6
            supervisor=ROOT/'scripts/epb-lab-bridge-supervisor.py'
            names=('responder','initiator')
            bridge_logs={name:logdir/f'bridge-{name}.log' for name in names}
            def supervisor_events(name):
                events=[]
                for line in bridge_logs[name].read_text().splitlines():
                    if line.startswith('{'):
                        try:events.append(json.loads(line))
                        except json.JSONDecodeError:pass
                return events
            def spawned(name):return [e['pid'] for e in supervisor_events(name) if e['event']=='spawn']
            def start_bridges():
                for name,cmd in [
                    ('responder',[str(tunnel),'accept-loop',str(keys/'b.key'),str(keys/'a.json'),GENESIS,'42'*32,'1',str(remote),str(b.p2p)]),
                    ('initiator',[str(tunnel),'connect-loop',str(keys/'a.key'),str(keys/'b.json'),GENESIS,'42'*32,'1',str(front),str(remote)])
                ]:
                    with bridge_logs[name].open('w') as f:proc=subprocess.Popen([sys.executable,str(supervisor),*cmd],stdout=f,stderr=subprocess.STDOUT)
                    bridges.append(proc)
                    wait(lambda:'bridge ready on loopback' in bridge_logs[name].read_text(),name+' ready')
            def connected():
                x=a.call('getpeerinfo');y=b.call('getpeerinfo')
                return len(x)==len(y)==1 and x[0]['version']>0 and y[0]['version']>0 and x[0]['addr']==f'127.0.0.1:{front}'
            def sync(label):wait(lambda:a.tip()==b.tip(),label)
            def kill_child(name):
                # Signal only the child of our own laboratory supervisor.
                pid=spawned(name)[-1]
                assert pid in children(bridges[names.index(name)].pid)
                os.kill(pid,signal.SIGKILL)
                return pid
            def snapshot(n):
                x=n.call('gettxoutsetinfo')
                return (x['bestblock'],x['hash_serialized_3'],x['txouts'])
            try:
                pub=json.loads(signer.stdout.readline());ml=bytes.fromhex(pub['ml']);slh=bytes.fromhex(pub['slh'])
                ordinary=b'\x00\x20'+hashlib.sha256(b'\x51').digest()
                def sign(sources,outputs,height):
                    tx=CTransaction();tx.version=2;tx.nLockTime=0
                    tx.vin=[CTxIn(COutPoint(int(c['txid'],16),c['vout']),CScript(),0xffffffff) for c in sources]
                    tx.vout=[CTxOut(a,CScript(s)) for a,s in outputs]
                    tx.wit.vtxinwit=[CTxInWitness() for _ in sources]
                    facts=[(bytes.fromhex(c['txid']),c['vout'],0xffffffff,c['amount'],c['created'],c['script']) for c in sources]
                    for i,c in enumerate(sources):
                        if c['script']==ordinary:tx.wit.vtxinwit[i].scriptWitness.stack=[b'\x51'];continue
                        if c['script'] not in (ml,slh):continue
                        r={'genesis':bytes.fromhex(GENESIS),'height':height,'version':2,'lock':0,'selected':i,'inputs':facts,'outputs':outputs,'witness':[b'',b'',b'',b'']}
                        signer.stdin.write(wire.pack(r).hex()+'\n');signer.stdin.flush()
                        ans=json.loads(signer.stdout.readline());assert 'witness'in ans,ans
                        tx.wit.vtxinwit[i].scriptWitness.stack=[bytes.fromhex(x) for x in ans['witness']]
                    return tx
                def pay(sources,dest,height,fee=10000):
                    return sign(sources,[(sum(c['amount'] for c in sources)-fee,dest)],height)
                details['environment']={'kernel':platform.release(),'arch':platform.machine(),'cpu_count':os.cpu_count(),'available_cpus':len(os.sched_getaffinity(0)),'clock_ticks_per_second':hz,'sample_period_ms':50,'parallel_rpc_clients':4}
                b.start();start_bridges();a.start();wait(connected,'initial authenticated P2P handshake')
                assert a.tip()==b.tip()==GENESIS
                node_pids=[a.proc.pid,b.proc.pid];supervisor_pids=[p.pid for p in bridges]
                # 192 inputs of each kind for nine matching waves; 8 extra
                # protected coins per suite for recovery probes.
                count=200;amount=2_000_000
                initial=a.block(script=ordinary,extra=[(ml,amount)]*count+[(ordinary,amount)]*count)
                a.accept(initial)
                def fixture(block,script):
                    binfo=a.call('getblock',block.hash_hex,2);cb=binfo['tx'][0]
                    return [{'txid':cb['txid'],'vout':o['n'],'amount':to_polym(o['value']),'script':script,'created':binfo['height']} for o in cb['vout'] if o['scriptPubKey']['hex']==script.hex() and to_polym(o['value'])==amount]
                sources={'ML':fixture(initial,ml),'ordinary':fixture(initial,ordinary)}
                a.mine(118,ordinary);assert a.height()==119
                second=a.block(script=ordinary,extra=[(slh,amount)]*count);a.accept(second)
                sources['SLH']=fixture(second,slh)
                a.mine(99,ordinary);sync('mature fixture')
                assert a.height()==b.height()==219 and all(len(c)==count for c in sources.values())
                passed('strict_two_nodes_mature_600_source_coins')
                waves=[]
                for cycle in range(3):
                    # Rotate order to reduce simple warm-cache/order bias.
                    order=('ordinary','ML','SLH')
                    order=order[cycle:]+order[:cycle]
                    for kind in order:
                        base=cycle*64
                        t0=time.perf_counter()
                        txs=[pay(sources[kind][i:i+8],ordinary,a.height()+1,fee=200000) for i in range(base,base+64,8)]
                        sign_ms=(time.perf_counter()-t0)*1000
                        assert len(txs)==8 and all(len(tx.vin)==8 for tx in txs)
                        pids={'A':a.proc.pid,'B':b.proc.pid,'supervisor_A':bridges[1].pid,'supervisor_B':bridges[0].pid,'bridge_A':spawned('initiator')[-1],'bridge_B':spawned('responder')[-1]}
                        before={k:stat(v) for k,v in pids.items()};assert all(before.values())
                        peaks={};stop=threading.Event(); sampler=threading.Thread(target=monitor,args=(pids,stop,peaks));sampler.start()
                        ids={tx.txid_hex for tx in txs}
                        def admit(tx):
                            t=time.perf_counter()
                            result=a.call('sendrawtransaction',tx.serialize().hex(),raw=True)
                            assert result==tx.txid_hex
                            return (time.perf_counter()-t)*1000
                        try:
                            start=time.perf_counter()
                            with ThreadPoolExecutor(max_workers=4) as ex: lat=list(ex.map(admit,txs))
                            admission_ms=(time.perf_counter()-start)*1000
                            assert set(a.call('getrawmempool'))==ids
                            wait(lambda:set(b.call('getrawmempool'))==ids,'wave relay')
                            relay_ms=(time.perf_counter()-start)*1000
                            m=[a.call('getmempoolinfo'),b.call('getmempoolinfo')]
                            start_tpl=time.perf_counter();tpl=template(a);template_ms=(time.perf_counter()-start_tpl)*1000
                            assert {x['txid'] for x in tpl['transactions']}==ids
                            t=time.perf_counter();a.mine(1,ordinary);sync('wave block confirmation');confirm_ms=(time.perf_counter()-t)*1000
                            assert a.call('getrawmempool')==b.call('getrawmempool')==[]
                            assert snapshot(a)==snapshot(b)
                            after={k:stat(v) for k,v in pids.items()};assert all(after.values())
                        finally:
                            stop.set();sampler.join(timeout=5)
                        cpu={k:{'self_cpu_s':(after[k]['cpu_ticks']-before[k]['cpu_ticks'])/hz,'reaped_children_cpu_s':(after[k]['child_ticks']-before[k]['child_ticks'])/hz} for k in pids}
                        assert all(x['self_cpu_s']>=0 and x['reaped_children_cpu_s']>=0 for x in cpu.values())
                        assert all(p.poll() is None for p in bridges)
                        assert connected()
                        row={'cycle':cycle+1,'suite':kind,'tx_count':len(txs),'inputs':64,'protected_inputs':0 if kind=='ordinary' else 64,'wire_transaction_bytes':sum(len(tx.serialize()) for tx in txs),'fixture_signing_ms_excluded_from_admission':sign_ms,'admission_rpc_ms':lat,'admission_wall_ms':admission_ms,'admission_to_both_pools_ms':relay_ms,'template_ms':template_ms,'confirm_and_sync_ms':confirm_ms,'cpu':cpu,'sampled_peaks':peaks,'mempool_usage_bytes':[x['usage'] for x in m],'mempool_vbytes':[x['bytes'] for x in m],'height':a.height()}
                        waves.append(row);(logdir/'waves.json').write_text(json.dumps(waves,indent=2)+'\n')
                        print(json.dumps({'wave':len(waves),'suite':kind,'height':a.height(),'admission_ms':round(admission_ms,2),'relay_ms':round(relay_ms,2),'confirm_ms':round(confirm_ms,2)}),flush=True)
                details['wave_count']=len(waves);details['workload_tx_count']=sum(w['tx_count'] for w in waves);details['workload_inputs']=sum(w['inputs'] for w in waves);details['workload_pq_inputs']=sum(w['protected_inputs'] for w in waves)
                details['by_suite']={}
                for kind in ('ordinary','ML','SLH'):
                    rs=[w for w in waves if w['suite']==kind]
                    s={'rpc_admission_ms':summary([v for w in rs for v in w['admission_rpc_ms']]),'wave_admission_ms':summary([w['admission_wall_ms'] for w in rs]),'wave_relay_ms':summary([w['admission_to_both_pools_ms'] for w in rs]),'wave_template_ms':summary([w['template_ms'] for w in rs]),'wave_confirm_ms':summary([w['confirm_and_sync_ms'] for w in rs]),'wire_transaction_bytes':sum(w['wire_transaction_bytes'] for w in rs),'max_node_rss_KiB':max(w['sampled_peaks'][k]['rss_KiB'] for w in rs for k in ('A','B')),'max_bridge_rss_KiB':max(w['sampled_peaks'][k]['rss_KiB'] for w in rs for k in ('bridge_A','bridge_B')),'max_sampled_worker_count':max(w['sampled_peaks']['node_children_observed']['count'] for w in rs),'max_sampled_worker_rss_sum_KiB':max(w['sampled_peaks']['node_children_observed']['rss_KiB_sum'] for w in rs),'max_supervisor_rss_KiB':max(w['sampled_peaks'][k]['rss_KiB'] for w in rs for k in ('supervisor_A','supervisor_B')),'supervisor_cpu_s_total':sum(w['cpu'][k]['self_cpu_s'] for w in rs for k in ('supervisor_A','supervisor_B')),'node_cpu_s_total':sum(w['cpu'][k]['self_cpu_s'] for w in rs for k in ('A','B')),'node_reaped_child_cpu_s_total':sum(w['cpu'][k]['reaped_children_cpu_s'] for w in rs for k in ('A','B')),'bridge_cpu_s_total':sum(w['cpu'][k]['self_cpu_s'] for w in rs for k in ('bridge_A','bridge_B'))}
                    details['by_suite'][kind]=s
                assert details['workload_tx_count']==72 and details['workload_inputs']==576 and details['workload_pq_inputs']==384
                passed('nine_controlled_waves_four_parallel_clients_both_suites_and_ordinary')
                assert a.height()==b.height()==228 and snapshot(a)==snapshot(b)
                passed('all_72_transactions_confirmed_identical_utxo_after_each_wave')
                # Kill one child (not its supervisor) at a time; let the
                # original configured peer reconnect without human intervention.
                recoveries=[]
                for name,kind in [('initiator','ML'),('responder','SLH')]:
                    before_pid=spawned(name)[-1];sessions=[bridge_logs[k].read_text().count('authenticated session established') for k in names]
                    tx=pay(sources[kind][192:200],ordinary,a.height()+1,fee=200000)
                    t=time.monotonic();assert kill_child(name)==before_pid
                    wait(lambda:a.call('getconnectioncount')==0,'peer disconnected')
                    # Submit local valid transaction while the peer is down;
                    # relay or block sync must deliver the subsequent state.
                    assert a.call('sendrawtransaction',tx.serialize().hex(),raw=True)==tx.txid_hex
                    prior_b_tip=b.tip()
                    a.mine(1,ordinary)
                    assert a.call('getconnectioncount')==0 and b.tip()==prior_b_tip and a.tip()!=prior_b_tip
                    wait(lambda:len(spawned(name))>=2,'supervisor replacement')
                    wait(connected,'fresh authenticated peer')
                    sync('block during failure catchup')
                    assert spawned(name)[-1]!=before_pid
                    assert all(bridge_logs[k].read_text().count('authenticated session established')>sessions[i] for i,k in enumerate(names))
                    assert [a.proc.pid,b.proc.pid]==node_pids and [p.pid for p in bridges]==supervisor_pids
                    assert snapshot(a)==snapshot(b) and a.call('getrawmempool')==b.call('getrawmempool')==[]
                    recoveries.append({'failed_bridge':name,'elapsed_ms':(time.monotonic()-t)*1000,'before_child':before_pid,'after_child':spawned(name)[-1],'height':a.height()})
                    passed('supervised_'+name+'_child_restarted_and_chain_caught_up')
                details['recoveries']=recoveries
                # Separate deliberately invalid local configuration; prove the
                # restart limit is finite and no child remains.
                fail_log=logdir/'supervisor-budget.log'
                invalid_ports=[free_port(),free_port()]
                while invalid_ports[1]==invalid_ports[0]:invalid_ports[1]=free_port()
                with fail_log.open('w') as f:
                    invalid=subprocess.Popen([sys.executable,str(supervisor),str(tunnel),'accept-loop',str(keys/'missing.key'),str(keys/'a.json'),GENESIS,'42'*32,'1',str(invalid_ports[0]),str(invalid_ports[1])],stdout=f,stderr=subprocess.STDOUT)
                    try:rc=invalid.wait(timeout=15)
                    finally:
                        if invalid.poll() is None:invalid.terminate();invalid.wait(timeout=8)
                ev=[json.loads(line) for line in fail_log.read_text().splitlines() if line.startswith('{')]
                assert rc==75 and len([e for e in ev if e['event']=='spawn'])==4
                assert any(e['event']=='restart_budget_exhausted' for e in ev)
                passed('invalid_local_configuration_stops_after_three_restarts')
                assert snapshot(a)==snapshot(b)
                aa=a.call('gettxoutsetinfo')
                details.update({'final_height':a.height(),'final_tip':a.tip(),'utxo_hash':aa['hash_serialized_3'],'utxos':aa['txouts'],'no_public_peers':True,'strict_relay':True,'supervisor_sha256':hashfile(supervisor)})
                for n in reversed(nodes):n.stop()
                last_children=[spawned(k)[-1] for k in names]
                for proc in bridges:proc.terminate();assert proc.wait(timeout=10)==0
                assert all(not pathlib.Path(f'/proc/{pid}').exists() for pid in last_children)
                passed('clean_shutdown_supervisors_reap_children')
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
