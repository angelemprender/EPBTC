#!/usr/bin/env python3
"""Finite private EPB phase-3B4 regtest, local machine only.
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
    ap.add_argument('--rust-dir',type=pathlib.Path,default=ROOT/'.build/epb-sidecar-target/release')
    ap.add_argument('--out',type=pathlib.Path,default=ROOT/'evidence/phase3b4/regtest-final')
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
    nodes=[];bridges=[];signer=None;netthread=None;testpeer=None;os.umask(0o077)
    try:
        with tempfile.TemporaryDirectory(prefix='epb-pq-b4-') as tmp:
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
            def start_bridges():
                for name,cmd in [
                    ('responder',[str(tunnel),'accept-loop',str(keys/'b.key'),str(keys/'a.json'),GENESIS,'42'*32,'1',str(remote),str(b.p2p)]),
                    ('initiator',[str(tunnel),'connect-loop',str(keys/'a.key'),str(keys/'b.json'),GENESIS,'42'*32,'1',str(front),str(remote)])
                ]:
                    log=logdir/f'bridge-{name}.log'
                    with log.open('w') as f:proc=subprocess.Popen(cmd,stdout=f,stderr=subprocess.STDOUT)
                    bridges.append(proc)
                    wait(lambda:'bridge ready on loopback' in log.read_text(),name+' ready')
            def connected():
                x=a.call('getpeerinfo');y=b.call('getpeerinfo')
                return len(x)==len(y)==1 and x[0]['version']>0 and y[0]['version']>0
            def sync(label):wait(lambda:a.tip()==b.tip(),label)
            def reconnect():
                b.call('setnetworkactive','true');a.call('setnetworkactive','true')
                wait(connected,'automatic reconnect')
                assert all(p.poll() is None for p in bridges)
                assert a.call('getpeerinfo')[0]['addr']==f'127.0.0.1:{front}'
            def partition():
                a.call('setnetworkactive','false');b.call('setnetworkactive','false')
                wait(lambda:a.call('getconnectioncount')==b.call('getconnectioncount')==0,'network partition')
                assert all(p.poll() is None for p in bridges)
            try:
                pub=json.loads(signer.stdout.readline());ml=bytes.fromhex(pub['ml']);slh=bytes.fromhex(pub['slh'])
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
                        if c['script'] not in (ml,slh):continue
                        r={'genesis':bytes.fromhex(GENESIS),'height':height,'version':2,'lock':0,'selected':i,'inputs':facts,'outputs':outputs,'witness':[b'',b'',b'',b'']}
                        signer.stdin.write(wire.pack(r).hex()+'\n');signer.stdin.flush()
                        ans=json.loads(signer.stdout.readline());assert 'witness'in ans,ans
                        tx.wit.vtxinwit[i].scriptWitness.stack=[bytes.fromhex(x) for x in ans['witness']]
                    return tx
                def pay(sources,dest,height,fee=10000):
                    return sign(sources,[(sum(c['amount'] for c in sources)-fee,dest)],height)
                b.start();start_bridges();a.start();wait(connected,'initial authenticated P2P handshake')
                pids=[p.pid for p in bridges]
                assert a.call('getpeerinfo')[0]['addr']==f'127.0.0.1:{front}'
                assert a.tip()==b.tip()==GENESIS
                initial=a.block(script=ordinary,extra=[(ml,2000000) for _ in range(74)]+[(unknown,100000)])
                a.accept(initial)
                cb=a.call('getblock',initial.hash_hex,2)['tx'][0]
                coins=[{'txid':cb['txid'],'vout':o['n'],'amount':to_polym(o['value']),'script':ml,'created':1} for o in cb['vout'] if o['scriptPubKey']['hex']==ml.hex()]
                assert len(coins)==74
                plain=a.coinbase(initial.hash_hex,ordinary);other=a.coinbase(initial.hash_hex,unknown)
                a.mine(117,ordinary);sync('strict initial chain')
                assert a.height()==b.height()==118
                passed('strict_policy_two_nodes_sync_protected_chain_via_persistent_tunnels')
                parent=pay([coins[0]],slh,120);child=pay([outpoint(parent,0,120)],ordinary,120,fee=20000)
                reject(a,parent,'bad-epb-pq-creation')
                a.mine(1,ordinary);sync('activation next height')
                assert a.height()==119
                # Strict unknown witness still rejected, including mixed ordinary.
                bad_unknown=pay([coins[1],other],ordinary,120)
                reject(a,bad_unknown,'bad-txns-nonstandard-inputs')
                bad=copy.deepcopy(parent);w=bad.wit.vtxinwit[0].scriptWitness.stack;w[-1]=w[-1][:-1]+bytes([w[-1][-1]^1])
                reject(a,bad,'bad-epb-pq-authorization')
                passed('strict_ordinary_unknown_witness_and_bad_protected_signature_rejected')
                reject(a,child,'missing-inputs')
                packtest=a.call('testmempoolaccept',json.dumps([parent.serialize().hex(),child.serialize().hex()]))
                assert len(packtest)==2 and all(x['allowed'] for x in packtest),packtest
                package(a,[parent,child]);wait(lambda:pool(b,parent) and pool(b,child),'strict parent child relay')
                passed('strict_submitpackage_admits_and_relays_unconfirmed_protected_child')
                # Both are in A/B pool. Partition, A mines both, B makes a
                # competing ordinary branch. A later loses its worker.
                partition()
                original=a.mine(1,ordinary)[0]
                assert a.utxo(outpoint(child,0,120)) is not None and not pool(a,parent) and not pool(a,child)
                pending=pay([coins[1]],ordinary,121)
                send(a,pending)
                b.accept(b.block(script=alternate));b.accept(b.block(script=alternate))
                assert a.height()==120 and b.height()==121
                amanifest.write_text('00'*32+'\n')
                try:
                    reconnect();sync('reorg while worker integrity unavailable')
                    assert a.height()==121 and a.proc.poll() is None
                    assert not pool(a,parent) and not pool(a,child) and not pool(a,pending)
                    assert a.utxo(coins[0]) is not None and a.utxo(outpoint(child,0,120)) is None
                    log=(logdir/'A-1.log').read_text()
                    assert 'EPB pool reorg revalidation' in log and 'epb-pq-verifier-unavailable' in log
                    assert [p.pid for p in bridges]==pids
                    assert a.call('getblockhash',120,raw=True)!=original
                    passed('automatic_reconnect_same_bridge_processes_natural_reorg_worker_error_local_only')
                finally:amanifest.write_text(hashfile(abin/'epb-policy-verify-lab')+'\n')
                # A's local worker restored, same signatures and package now
                # submitted at a later candidate height without changing them.
                package(a,[parent,child]);send(a,pending)
                wait(lambda:all(pool(b,x) for x in [parent,child,pending]),'recovery relay')
                a.mine(1,ordinary);sync('recovered package confirms')
                assert a.height()==122 and all(not pool(a,x) and not pool(b,x) for x in [parent,child,pending])
                assert a.utxo(outpoint(child,0,122)) is not None and b.utxo(outpoint(child,0,122)) is not None
                passed('same_protected_package_recovers_after_worker_restore_and_confirms_after_height_change')
                # Real P2P orphan: connect synthetic test peer only to B's
                # loopback listener; send child by wtxid inventory before parent.
                MAGIC_BYTES['regtest']=bytes.fromhex('e7504202')
                netthread=NetworkThread();netthread.start()
                wait(lambda:NetworkThread.network_event_loop is not None,'P2P test thread')
                testpeer=P2PInterface()
                testpeer.peer_connect(dstaddr='127.0.0.1',dstport=b.p2p,net='regtest',timeout_factor=1,supports_v2_p2p=False,send_version=True)()
                testpeer.wait_for_connect(timeout=20)
                testpeer.wait_for_verack(timeout=20)
                orphan_parent=pay([coins[2]],slh,123)
                orphan=pay([outpoint(orphan_parent,0,123)],ordinary,123,fee=20000)
                testpeer.send_and_ping(msg_inv([CInv(t=MSG_WTX,h=orphan.wtxid_int)]))
                testpeer.wait_for_getdata([orphan.wtxid_int],timeout=30)
                testpeer.send_and_ping(msg_tx(orphan))
                wait(lambda:any(x['wtxid']==orphan.wtxid_hex for x in b.call('getorphantxs',1)),'child recorded as orphan')
                testpeer.wait_for_getdata([orphan_parent.txid_int],timeout=30)
                testpeer.send_and_ping(msg_tx(orphan_parent))
                wait(lambda:pool(b,orphan_parent) and pool(b,orphan),'orphan reconsidered with parent')
                assert not any(x['wtxid']==orphan.wtxid_hex for x in b.call('getorphantxs',1))
                testpeer.peer_disconnect();wait(lambda:b.call('getconnectioncount')==1,'test peer disconnected')
                netthread.close(timeout=10);netthread=None;testpeer=None
                wait(lambda:pool(a,orphan_parent) and pool(a,orphan),'orphan package relay back A')
                a.mine(1,ordinary);sync('orphan package confirmation')
                assert a.height()==123 and a.utxo(outpoint(orphan,0,123)) is not None
                passed('real_p2p_orphan_reconsidered_and_confirmed_under_strict_policy')
                # Distinct fixture: normal confirmed P2WSH input mixed with
                # a protected unconfirmed parent, no bypass of ordinary script.
                mixture_parent=pay([coins[3]],slh,124)
                send(a,mixture_parent)
                mixture_child=pay([outpoint(mixture_parent,0,124),plain],ordinary,124,fee=30000)
                wrong=copy.deepcopy(mixture_child);wrong.wit.vtxinwit[1].scriptWitness.stack=[b'\x52']
                reject(a,wrong,'script-verify-flag-failed')
                send(a,mixture_child);wait(lambda:pool(b,mixture_child),'mixed valid child relay')
                a.mine(1,ordinary);sync('mixed input confirmation')
                assert a.height()==124 and a.utxo(plain) is None
                passed('protected_unconfirmed_input_mixed_with_ordinary_script_validated')
                # At next height 139, one entire package expires. Another
                # parent gets confirmed at 139 so its child remains eligible.
                a.mine(14,ordinary);sync('height 138')
                assert a.height()==138
                expire_parent=pay([coins[4]],ml,139)
                expire_child=pay([outpoint(expire_parent,0,139)],slh,139,fee=20000)
                keep_parent=pay([coins[5]],ml,139)
                keep_child=pay([outpoint(keep_parent,0,139)],slh,139,fee=20000)
                package(a,[expire_parent,expire_child]);package(a,[keep_parent,keep_child])
                wait(lambda:all(pool(b,x) for x in [expire_parent,expire_child,keep_parent,keep_child]),'two retirement packages')
                a.accept(a.block([keep_parent],script=ordinary));sync('retirement transition')
                assert a.height()==139
                for n in (a,b):
                    assert not pool(n,expire_parent) and not pool(n,expire_child) and not pool(n,keep_parent)
                    assert pool(n,keep_child)
                    reject(n,expire_parent,'bad-epb-pq-creation')
                passed('retired_unconfirmed_parent_and_descendant_evicted_but_confirmed_parent_child_remains')
                a.mine(1,ordinary);sync('historical parent child confirmation')
                assert a.height()==140 and a.utxo(outpoint(keep_child,0,140)) is not None
                passed('child_signature_survives_parent_confirmation_and_suite_retirement')
                # Work-limit case: 64 confirmed source coins + one additional
                # protected spend from unconfirmed parent -> 65 actual checks.
                cap=coins[6:70];assert len(cap)==64
                cap_parent=pay([cap[0]],slh,141,fee=100000)
                cap_child=pay([outpoint(cap_parent,0,141),*cap[1:15]],ordinary,141,fee=100000)
                groups=[pay(cap[i:i+16],ordinary,141,fee=150000) for i in (15,31,47)]
                tail=pay([cap[63]],ordinary,141,fee=2000)
                txs=[cap_parent,cap_child,*groups,tail]
                assert sum(len(x.vin) for x in txs)==65
                r0=rss(a);begin=time.perf_counter_ns()
                package(a,[cap_parent,cap_child])
                for tx in [*groups,tail]:send(a,tx)
                admission_ms=(time.perf_counter_ns()-begin)/1e6
                wait(lambda:all(pool(b,x) for x in txs),'full protected dependency workload relayed')
                begin=time.perf_counter_ns();tpl=template(a);template_ms=(time.perf_counter_ns()-begin)/1e6
                ids={x['txid'] for x in tpl['transactions']}
                selected=sum(len(x.vin) for x in txs if x.txid_hex in ids)
                assert selected==64 and cap_parent.txid_hex in ids and cap_child.txid_hex in ids and tail.txid_hex not in ids,(selected,ids)
                details['workload']={'protected_inputs_admitted':65,'template_inputs':selected,'admission_ms_single_run':admission_ms,'template_ms_single_run':template_ms,'node_rss_before_KiB':r0,'node_rss_after_KiB':rss(a)}
                passed('template_counts_unconfirmed_parent_input_in_64_of_65_limit')
                a.mine(1,ordinary);sync('64-input block')
                assert a.height()==141 and pool(a,tail) and pool(b,tail)
                assert all(a.utxo(c) is None for c in cap[:63]) and a.utxo(cap[63]) is not None
                a.mine(1,ordinary);sync('remaining input')
                assert a.height()==142 and a.call('getrawmempool')==b.call('getrawmempool')==[]
                assert all(a.utxo(c) is None and b.utxo(c) is None for c in cap)
                passed('65_protected_inputs_confirmed_over_two_blocks_without_overshooting_cap')
                # Node B restarted while A and the two listener processes
                # stay alive. A's configured persistent peer reconnects.
                b.stop();wait(lambda:a.call('getconnectioncount')==0,'backend stopped')
                assert [p.pid for p in bridges]==pids and all(p.poll() is None for p in bridges)
                b.start();wait(connected,'node restart automatic peer recovery');sync('after restart')
                a.mine(1,ordinary);sync('post-restart new block')
                assert a.height()==b.height()==143
                assert [p.pid for p in bridges]==pids
                sessions=[(logdir/f'bridge-{name}.log').read_text().count('authenticated session established') for name in ('responder','initiator')]
                assert min(sessions)>=3,sessions
                passed('backend_restart_recovers_connection_same_bridge_pids_and_new_authenticated_sessions',sessions=sessions)
                aa=a.call('gettxoutsetinfo');bb=b.call('gettxoutsetinfo')
                assert aa['hash_serialized_3']==bb['hash_serialized_3'] and aa['bestblock']==bb['bestblock'] and aa['txouts']==bb['txouts']
                details.update({'final_height':a.height(),'final_tip':a.tip(),'utxo_hash':aa['hash_serialized_3'],'utxos':aa['txouts'],'no_public_peers':True,'strict_relay':True,'bridge_pids_unchanged':True,'bridge_sessions':sessions,'network':'loopback private regtest; both persistent bridges + isolated synthetic orphan peer'})
                for n in reversed(nodes):n.stop()
                passed('independent_utxo_commitments_match_and_clean_shutdown')
            finally:
                if testpeer is not None:testpeer.peer_disconnect()
                if netthread is not None:
                    try:netthread.close(timeout=10)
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
