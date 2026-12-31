#!/usr/bin/env python3
"""Phase 3C: CP15 cross-platform regression with actual UNIX IPC and ZMQ.
Finite isolated regtest; no wallet, no public peers, no Colab generation.
CP15's original pipe harness remains intact for provenance.
"""
import argparse,hashlib,json,os,pathlib,shutil,socket,subprocess,sys,tempfile,time,select,struct
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
import importlib.util
import stat
from phase3c_native import Notifications, ipc_query
ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'upstream/bitcoin-core/test/functional'))
sys.path.insert(0,str(ROOT/'reference'))
from test_framework.blocktools import create_block,create_coinbase,add_witness_commitment
from test_framework.messages import CTransaction,CTxIn,CTxOut,COutPoint,CTxInWitness
from test_framework.script import CScript
from monetary import allocate
spec=importlib.util.spec_from_file_location('wire_reference',ROOT/'scripts/test-phase3-policy.py')
wire=importlib.util.module_from_spec(spec);spec.loader.exec_module(wire)
spec2=importlib.util.spec_from_file_location('observer_reference',ROOT/'scripts/test-epb-replay.py')
obsref=importlib.util.module_from_spec(spec2);spec2.loader.exec_module(obsref)
GENESIS=json.loads((ROOT/'evidence/epb-lab-genesis-vector.json').read_text())['genesis']
COIN=100_000_000
def free_port():
    with socket.socket() as s:s.bind(('127.0.0.1',0));return s.getsockname()[1]
def run():
    if not __debug__:raise RuntimeError('Assertions required; do not run with python -O')
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--bin-dir',type=pathlib.Path,default=ROOT/'.build/epb-core-lab/bin')
    ap.add_argument('--bitcoin-dir',type=pathlib.Path,default=ROOT/'.build/bitcoin-baseline/bin')
    ap.add_argument('--rust-dir',type=pathlib.Path,default=ROOT/'.build/epb-sidecar-target/release')
    ap.add_argument('--out',type=pathlib.Path,default=ROOT/'evidence/phase3c-native/regtest-final')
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
            self.zport=None;self.zsocket=None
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
    nodes=[];bridges=[];observers={};signer=None;notifications=None;adapter=None;os.umask(0o077)
    try:
        with tempfile.TemporaryDirectory(prefix='epb-pq-3c-',dir='/tmp') as tmp:
            tmp=pathlib.Path(tmp)
            def stage(name):
                bindir=tmp/name;bindir.mkdir()
                for x in ('bitcoind','bitcoin-cli'):shutil.copy2(args.bin_dir/x,bindir/x)
                worker=bindir/'epb-policy-verify-lab';shutil.copy2(args.rust_dir/worker.name,worker)
                manifest=worker.with_suffix('.sha256');manifest.write_text(hashfile(worker)+'\n');manifest.chmod(0o600)
                return bindir
            abin,bbin,cbin=stage('A-bin'),stage('B-bin'),stage('C-bin')
            tunnel=(args.rust_dir/'epb-tunnel-lab').resolve()
            sidecar=(args.rust_dir/'epb-sidecar').resolve()
            registry=hashfile(ROOT/'spec/suite-registry-lab.json')
            details['binaries']={'node':hashfile(abin/'bitcoind'),'worker':hashfile(abin/'epb-policy-verify-lab'),'tunnel':hashfile(tunnel),'observer_native':hashfile(sidecar),'signer':hashfile(args.rust_dir/'epb-policy-test-signer'),'original_bitcoin':hashfile(args.bitcoin_dir/'bitcoind')}
            signer=subprocess.Popen([str((args.rust_dir/'epb-policy-test-signer').resolve())],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True)
            keys=tmp/'keys';keys.mkdir(mode=0o700)
            for key in ('a','b','c'):
                pub=subprocess.check_output([str(tunnel),'keygen',str(keys/(key+'.key'))],text=True,timeout=10)
                (keys/(key+'.json')).write_text(pub)
            af,ar,cf,cr,*assigned=obsref.free_ports(13)
            a=Node(tmp,'A',abin,connect_to=f'127.0.0.1:{af}')
            b=Node(tmp,'B',bbin,listen=True)
            c=Node(tmp,'C',cbin,connect_to=f'127.0.0.1:{cf}')
            nodes.extend([a,b,c])
            for i,n in enumerate(nodes):
                n.rpc,n.p2p,n.zport=assigned[3*i:3*i+3];n.zsocket=n.data/'zmq.sock'
            assert len({af,ar,cf,cr,*[p for n in nodes for p in (n.rpc,n.p2p,n.zport)]})==13
            def zmq_flags(n):
                endpoints=(f'tcp://127.0.0.1:{n.zport}',f'unix:{n.zsocket}')
                return ['-disablewallet=1',*[f'-zmqpub{topic}={address}' for topic in ('hashblock','sequence') for address in endpoints]]
            def verify_notifications(n):
                result=n.call('getzmqnotifications')
                expected={(f'pub{topic}',address) for topic in ('hashblock','sequence') for address in (f'tcp://127.0.0.1:{n.zport}',f'ipc://{n.zsocket}')}
                actual={(row['type'],row['address'].replace('unix:','ipc://',1) if row['address'].startswith('unix:') else row['address']) for row in result}
                assert actual==expected,(n.name,actual,expected)
                assert stat.S_ISSOCK(n.zsocket.stat().st_mode)
                return result
            def expect_events(label,ns,expected,tip):
                checks=[notifications.expect(n.name,tr,expected,tip) for n in ns for tr in ('tcp','unix')]
                details.setdefault('native_event_verification',{})[label]=checks
                return checks
            def start_bridges():
                for leaf,front,remote in [('a',af,ar),('c',cf,cr)]:
                    for label,cmd in [
                        (f'{leaf}-responder',[str(tunnel),'accept-loop',str(keys/'b.key'),str(keys/(leaf+'.json')),GENESIS,registry,'2',str(remote),str(b.p2p)]),
                        (f'{leaf}-initiator',[str(tunnel),'connect-loop',str(keys/(leaf+'.key')),str(keys/'b.json'),GENESIS,registry,'2',str(front),str(remote)])
                    ]:
                        log=logdir/f'bridge-{label}.log'
                        with log.open('w') as f:proc=subprocess.Popen(cmd,stdout=f,stderr=subprocess.STDOUT)
                        bridges.append(proc)
                        wait(lambda:'bridge ready on loopback' in log.read_text(),label+' ready')
            def topology(full=True):
                pp=[n.call('getpeerinfo') for n in (a,b,c)]
                counts=[1,2,1] if full else [1,1,0]
                return [len(x) for x in pp]==counts and all(x['version']>0 and x['addr'].startswith('127.0.0.1:') for ps in pp for x in ps) and pp[0][0]['addr']==f'127.0.0.1:{af}' and (not full or pp[2][0]['addr']==f'127.0.0.1:{cf}')
            def snapshot(n):
                q=n.call('gettxoutsetinfo')
                return (q['bestblock'],q['hash_serialized_3'],q['txouts'],to_polym(q['total_amount']))
            def sync(ns,label):
                wait(lambda:len({n.tip() for n in ns})==1,label)
                assert len({snapshot(n) for n in ns})==1
            def partition():
                c.call('setnetworkactive','false')
                wait(lambda:topology(False),'C partition, A-B still connected')
                assert all(p.poll() is None for p in bridges)
            def reconnect():
                c.call('setnetworkactive','true')
                wait(topology,'C authenticates to B')
                sync((a,b,c),'all 3 rejoin')
            class Lookout:
                def __init__(self,n):
                    self.n=n;self.folder=tmp/f'observer-{n.name}';self.folder.mkdir(mode=0o700,exist_ok=True)
                    self.i=0;self.socket=self.folder/('control-'+str(time.monotonic_ns())+'.sock')
                    self.log=(logdir/f'observer-{n.name}.log').open('a')
                    self.proc=subprocess.Popen([str(sidecar),'serve',str(n.bin/'bitcoin-cli'),str(n.data),str(n.rpc),GENESIS,str(self.socket)],stdout=self.log,stderr=self.log)
                    try:
                        wait(lambda:self.socket.exists() and stat.S_ISSOCK(self.socket.stat().st_mode) and stat.S_IMODE(self.socket.stat().st_mode)==0o600,n.name+' native UNIX socket',timeout=180)
                        assert self.proc.poll() is None and stat.S_IMODE(self.folder.stat().st_mode)==0o700
                        st=self.query('status');assert st['state']=='observed' and st['consensus_authority'] is False
                    except Exception:
                        self.stop()
                        raise
                def query(self,op,**fields):
                    self.i+=1
                    return ipc_query(self.socket,{'version':1,'id':self.i,'command':{'op':op,**fields}})
                def stop(self):
                    if self.proc.poll() is None:
                        self.proc.terminate()
                        try:self.proc.wait(timeout=10)
                        except subprocess.TimeoutExpired:self.proc.kill();self.proc.wait();raise
                    if not self.log.closed:self.log.close()
            observations=[]
            def observe(label,ns=(a,b,c),ancestors=None):
                def one(n):
                    w=observers[n.name]
                    ch=w.query('refresh');st=w.query('status');p=w.query('proof',height=n.height())
                    root=obsref.verify_proof(p)
                    assert st['consensus_authority'] is False and bytes(st['tip']['hash']).hex()==n.tip()
                    assert root==bytes(st['root']).hex() and bytes(p['header']['hash']).hex()==n.tip()
                    assert p['header']['height']==n.height()
                    if ancestors is not None and n.name in ancestors:assert ch['known_ancestor']==ancestors[n.name],(n.name,ch)
                    return {'node':n.name,'change':ch,'root':root,'height':n.height(),'tip':n.tip(),'proof':p}
                with ThreadPoolExecutor(max_workers=3) as ex:values=list(ex.map(one,ns))
                observations.append({'label':label,'nodes':values})
                (logdir/'observations.json').write_text(json.dumps(observations,indent=2)+'\n')
                return values
            def same_root(values):
                roots={x['root'] for x in values};assert len(roots)==1;return next(iter(roots))
            def audit_chain(n):
                ledger={};rows_=[]
                for height in range(1,n.height()+1):
                    bid=n.call('getblockhash',height,raw=True);block=n.call('getblock',bid,2)
                    assert block['height']==height and 'coinbase' in block['tx'][0]['vin'][0]
                    cb=block['tx'][0];fees=0
                    def add(tx):
                        for v in tx['vout']:
                            sc=v['scriptPubKey']['hex']
                            if sc.startswith('6a') or len(sc)>20000:continue
                            key=(tx['txid'],v['n']);assert key not in ledger
                            ledger[key]=to_polym(v['value'])
                    # Process coinbase and spends in canonical order. Genesis
                    # reward never enters the spendable ledger.
                    add(cb)
                    for tx in block['tx'][1:]:
                        ins=sum(ledger.pop((x['txid'],x['vout'])) for x in tx['vin'])
                        outs=sum(to_polym(v['value']) for v in tx['vout'])
                        assert ins>=outs;fees+=ins-outs;add(tx)
                    r=allocate(height,fees)
                    roles=[]
                    for idx,amount in enumerate((r.creator_periodic,r.custodian,r.creator_initial),1):
                        matched=[to_polym(v['value']) for v in cb['vout'] if v['scriptPubKey']['hex']==role(idx).hex()]
                        assert matched==([amount] if amount else []),(height,idx,matched,amount)
                        roles.append(sum(matched))
                    gross=sum(to_polym(v['value']) for v in cb['vout'])
                    assert gross==r.total_payout and gross-sum(roles)==r.miner_total,(height,gross,r)
                    rows_.append({'height':height,'block':bid,'creator':roles[0],'custodian':roles[1],'initial':roles[2],'fees':fees,'miner_total':r.miner_total,'issuance':r.issuance})
                q=snapshot(n);assert len(ledger)==q[2] and sum(ledger.values())==q[3]
                totals={k:sum(x[k] for x in rows_) for k in ('creator','custodian','initial','fees','miner_total','issuance')}
                assert totals['issuance']==q[3] # all fees paid and no spendable burn
                assert totals['initial']==allocate(1).creator_initial
                assert totals['creator']==totals['custodian']
                (logdir/'monetary-audit.json').write_text(json.dumps({'status':'PASS','blocks':rows_,'totals_polym':totals,'utxos':len(ledger),'utxo_amount_polym':sum(ledger.values())},indent=2)+'\n')
                return totals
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
                b.start(extra=zmq_flags(b));start_bridges();a.start(extra=zmq_flags(a));c.start(extra=zmq_flags(c));wait(topology,'3 nodes via 2 independent bridge pairs')
                notifications=Notifications(logdir/'zmq-events.jsonl')
                for n in (a,b,c):
                    verify_notifications(n)
                    notifications.connect(n.name,'tcp',f'tcp://127.0.0.1:{n.zport}')
                    notifications.connect(n.name,'unix',f'ipc://{n.zsocket}')
                time.sleep(1.5)
                assert a.tip()==b.tip()==c.tip()==GENESIS
                initial_pids=[n.proc.pid for n in (a,b,c)];bridge_pids=[p.pid for p in bridges]
                for n in (a,b,c):observers[n.name]=Lookout(n)
                root0=same_root(observe('genesis'))
                passed('three_independent_nodes_two_authenticated_links_three_read_only_observers')
                passed('native_unix_0600_and_both_zmq_transports_configured_on_each_node')
                initial=a.block(script=ordinary,extra=[(ml,2000000)]*4+[(ordinary,2000000)]*8)
                a.accept(initial)
                def fixture(block,script):
                    q=a.call('getblock',block.hash_hex,2);cb=q['tx'][0]
                    return [{'txid':cb['txid'],'vout':o['n'],'amount':to_polym(o['value']),'script':script,'created':q['height']} for o in cb['vout'] if o['scriptPubKey']['hex']==script.hex() and to_polym(o['value'])==2000000]
                m=fixture(initial,ml);o=fixture(initial,ordinary)
                a.mine(118,ordinary);assert a.height()==119
                sb=a.block(script=ordinary,extra=[(slh,2000000)]*8);a.accept(sb);s=fixture(sb,slh)
                assert len(m)==4 and len(o)==8 and len(s)==8
                a.mine(129,ordinary);sync((a,b,c),'mature sources at activation-1')
                assert a.height()==249
                old=same_root(observe('before_activation',ancestors={'A':0,'B':0,'C':0}))
                assert old!=root0
                expect_events('initial_history',(a,b,c),[(a.tip(),'C')],a.tip())
                passed('three_observers_reconcile_without_adapter_and_mature_history')
                # Branch A/B begins creating suite3 at h250; C never sees
                # those blocks until the longer branch reconnects.
                partition()
                parent=pay([s[0]],ml87,250)
                send(a,parent);wait(lambda:pool(b,parent),'parent on A/B')
                a.mine(1,ordinary);sync((a,b),'activation branch block250')
                child=pay([outpoint(parent,0,250)],ml87,251,fee=20000)
                send(b,child);wait(lambda:pool(a,child),'child relayed from B to A')
                orphan1=a.mine(1,ordinary)[0];sync((a,b),'activation branch block251')
                assert a.utxo(outpoint(child,0,251)) is not None and a.utxo(s[0]) is None
                lose=same_root(observe('activation_losing_branch',(a,b),{'A':249,'B':249}))
                losing_activation=[a.call('getblockhash',h,raw=True) for h in (251,250)]
                c.mine(3,alternate);assert c.height()==252
                win=same_root(observe('activation_winning_branch',(c,),{'C':249}))
                winning_activation=[c.call('getblockhash',h,raw=True) for h in (250,251,252)]
                assert lose!=win and c.utxo(s[0]) is not None
                reconnect();assert a.height()==b.height()==c.height()==252
                assert all(n.tip()!=orphan1 and n.utxo(s[0]) is not None and n.utxo(outpoint(child,0,251)) is None for n in (a,b,c))
                obs=same_root(observe('after_activation_reorg',ancestors={'A':249,'B':249,'C':252}))
                assert obs==win and obs!=lose
                expect_events('activation_reorg',(a,b),[(h,'D') for h in losing_activation]+[(h,'C') for h in winning_activation],a.tip())
                details['activation_reorg']={'ancestor':249,'losing_tip':orphan1,'winning_tip':a.tip(),'resurrected_A':{x.txid_hex:pool(a,x) for x in (parent,child)},'resurrected_B':{x.txid_hex:pool(b,x) for x in (parent,child)}}
                passed('natural_three_node_reorg_crosses_suite3_activation_observers_agree')
                # Re-use the exact signatures after reorg, without re-signing.
                for tx in (parent,child):
                    if not pool(a,tx):send(a,tx)
                assert pool(a,parent) and pool(a,child)
                a.mine(1,ordinary);sync((a,b,c),'recovered package confirmation 253')
                assert all(n.utxo(outpoint(child,0,253)) is not None and n.utxo(s[0]) is None for n in (a,b,c))
                passed('original_migration_parent_child_reconfirmed_after_height_change')
                a.mine(15,ordinary);sync((a,b,c),'height268')
                assert a.height()==268
                same_root(observe('before_retirement',ancestors={'A':252,'B':252,'C':252}))
                # At 269 A/B have a fresh SLH output; at 270 it is spent
                # into suite3. C grows a longer branch without that output.
                partition()
                retired=pay([s[1]],slh,269)
                send(b,retired);wait(lambda:pool(a,retired),'old-suite creation before retirement')
                a.mine(1,ordinary);sync((a,b),'retirement branch block269')
                descendant=pay([outpoint(retired,0,269)],ml87,270,fee=20000)
                send(a,descendant);wait(lambda:pool(b,descendant),'old confirmed output may migrate')
                orphan2=b.mine(1,ordinary)[0];sync((a,b),'retirement branch block270')
                assert b.utxo(outpoint(descendant,0,270)) is not None
                lose2=same_root(observe('retirement_losing_branch',(a,b),{'A':268,'B':268}))
                losing_retirement=[a.call('getblockhash',h,raw=True) for h in (270,269)]
                c.mine(3,alternate);assert c.height()==271
                win2=same_root(observe('retirement_winning_branch',(c,),{'C':268}))
                winning_retirement=[c.call('getblockhash',h,raw=True) for h in (269,270,271)]
                assert lose2!=win2
                reconnect();assert a.height()==271
                for n in (a,b,c):
                    assert n.tip()!=orphan2 and n.utxo(s[1]) is not None
                    assert n.utxo(outpoint(retired,0,269)) is None and n.utxo(outpoint(descendant,0,270)) is None
                    assert not pool(n,retired) and not pool(n,descendant)
                    reject(n,retired,'bad-epb-pq-creation')
                obs2=same_root(observe('after_retirement_reorg',ancestors={'A':268,'B':268,'C':271}))
                assert obs2==win2 and obs2!=lose2
                expect_events('retirement_reorg',(a,b),[(h,'D') for h in losing_retirement]+[(h,'C') for h in winning_retirement],a.tip())
                passed('native_tcp_and_unix_zmq_order_across_both_reorgs')
                passed('natural_reorg_crosses_retirement_evicts_old_creation_and_descendant_all_nodes')
                # Observer C is optional, stop it entirely. The node must
                # still validate, produce relay, and converge. Then reopen
                # same private journal and reconstruct missed observations.
                observers['C'].stop()
                assert observers['C'].proc.poll() is not None
                tip_before_adapter=b.tip()
                adapter_log=logdir/'adapter-B.log'
                with adapter_log.open('w') as f:
                    adapter=subprocess.Popen([sys.executable,str(ROOT/'scripts/epb-zmq-observer.py'),'--socket',str(observers['B'].socket),'--port',str(b.zport),'--poll-seconds','120'],stdout=f,stderr=subprocess.STDOUT)
                def adapter_rows():
                    rows=[]
                    for line in adapter_log.read_text().splitlines():
                        try:rows.append(json.loads(line))
                        except ValueError:continue
                    return rows
                wait(lambda:any(r.get('tip') and bytes(r['tip']).hex()==tip_before_adapter for r in adapter_rows()),'B real adapter initial refresh')
                time.sleep(1.0)
                adapter_start=time.monotonic()
                replacement=pay([s[1]],ml87,272,fee=30000)
                mixed=pay([m[0],s[2],outpoint(child,0,253),o[0]],ml87,272,fee=40000)
                send(c,replacement);send(c,mixed);wait(lambda:all(pool(n,replacement) and pool(n,mixed) for n in (a,b)),'C-B-A valid payments')
                c.mine(1,ordinary);sync((a,b,c),'C mines and relays with observer stopped')
                assert all(n.utxo(outpoint(replacement,0,272)) is not None and n.utxo(outpoint(mixed,0,272)) is not None for n in (a,b,c))
                assert all(n.call('getrawmempool')==[] for n in (a,b,c))
                expect_events('last_block',(a,b,c),[(b.tip(),'C')],b.tip())
                # No manual B refresh until the actual adapter reports the
                # new tip. Deadline precedes its 120-second polling fallback.
                def changed_by_event():
                    for row in adapter_rows():
                        if row.get('changed') and row.get('tip') and bytes(row['tip']).hex()==b.tip() and row.get('previous_tip') and bytes(row['previous_tip']).hex()==tip_before_adapter:
                            assert row['known_ancestor']==271
                            return row
                    return None
                while not changed_by_event():
                    assert adapter.poll() is None
                    if time.monotonic()-adapter_start>=100:raise RuntimeError('adapter did not refresh within notification-only window')
                    time.sleep(.15)
                elapsed=time.monotonic()-adapter_start
                assert elapsed<100
                details['native_adapter']={'result':changed_by_event(),'elapsed_since_before_payment_seconds':elapsed,'fallback_seconds':120}
                adapter.terminate();adapter.wait(timeout=10)
                passed('real_zmq_adapter_triggers_unix_refresh_before_poll_fallback')
                observers['C']=Lookout(c)
                finalroot=same_root(observe('after_observer_restart',ancestors={'A':271,'B':272,'C':272}))
                assert finalroot!=win2
                assert [n.proc.pid for n in (a,b,c)]==initial_pids and [p.pid for p in bridges]==bridge_pids
                passed('three_suite_mixed_payment_miner_C_no_observer_dependency_then_observer_catches_up')
                # Exact, independent ledger from every canonical block.
                totals=audit_chain(b)
                assert totals['fees']==10000+20000+30000+40000
                assert snapshot(a)==snapshot(b)==snapshot(c)
                passed('canonical_full_chain_monetary_audit_every_reward_fee_and_utxo_amount')
                # Network identity: independent stock Bitcoin regtest with
                # no peers, never connect to EPB; exchange only block bytes
                # through local RPC to prove incompatible genesis history.
                d=Node(tmp,'D-stock-bitcoin-offline',args.bitcoin_dir);nodes.append(d)
                d.start()
                dg=d.tip();assert dg!=GENESIS and d.call('getconnectioncount')==0
                db1=d.mine(1,ordinary)[0];dh=d.tip();eh=a.tip()
                dr=d.call('submitblock',a.call('getblock',a.call('getblockhash',1,raw=True),0,raw=True),raw=True)
                er=a.call('submitblock',d.call('getblock',db1,0,raw=True),raw=True)
                assert dr and er and d.tip()==dh and a.tip()==eh and d.call('getconnectioncount')==0
                d.stop()
                details['separate_network']={'stock_genesis':dg,'epb_genesis':GENESIS,'stock_reject_epb_block':dr,'epb_reject_stock_block':er}
                passed('original_bitcoin_private_regtest_distinct_genesis_and_bidirectional_block_rejection')
                # Verify independent Merkle proofs for multiple retained
                # heights and local journal chains, not consensus authority.
                for n in (a,b,c):
                    for h in (0,1,249,250,268,269,270,272):
                        p=observers[n.name].query('proof',height=h)
                        assert obsref.verify_proof(p)==finalroot
                        assert bytes(p['header']['hash']).hex()==n.call('getblockhash',h,raw=True)
                    st=observers[n.name].query('status');assert st['consensus_authority'] is False
                journal_details={}
                for n in (a,b,c):
                    w=observers[n.name];w.stop();jp=w.folder/'observations.jsonl'
                    journal_details[n.name]=obsref.verify_journal(jp,GENESIS,n.tip(),finalroot)
                    shutil.copy2(jp,logdir/f'audit-{n.name}.jsonl')
                assert all(n.call('verifychain',4,0) for n in (a,b,c))
                assert topology() and d.proc.poll() is not None
                final=snapshot(a);assert final==snapshot(b)==snapshot(c)
                details.update({'retirement_reorg':{'ancestor':268,'losing_tip':orphan2,'winning_tip':next(x['tip'] for step in observations if step['label']=='after_retirement_reorg' for x in step['nodes'] if x['node']=='A')},'final_height':a.height(),'final_tip':a.tip(),'utxo_hash':final[1],'utxos':final[2],'utxo_amount_polym':final[3],'observer_root':finalroot,'journal_details':journal_details,'proof_count_final':24,'monetary_totals_polym':totals,'live_nodes':3,'authenticated_link_pairs':2,'no_public_peers':True,'node_and_bridge_pids_unchanged':True,'observer_transport':'native UNIX IPC, ZMQ TCP and UNIX, real notification adapter'})
                passed('independent_final_proofs_journals_and_verifychain_all_three_nodes')
                for n in reversed(nodes):n.stop()
                assert all(p.poll() is not None for p in [n.proc for n in nodes])
                assert all(w.proc.poll() is not None for w in observers.values())
                for proc in bridges:
                    if proc.poll() is None:
                        proc.terminate();proc.wait(timeout=10)
                assert all(proc.poll() is not None for proc in bridges)
                passed('clean_shutdown_all_nodes_observers_and_no_external_peers')
            finally:
                if adapter is not None and adapter.poll() is None:
                    adapter.terminate()
                    try:adapter.wait(timeout=5)
                    except subprocess.TimeoutExpired:adapter.kill();adapter.wait()
                if notifications is not None:notifications.close()
                for w in observers.values():
                    try:w.stop()
                    except Exception:pass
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
