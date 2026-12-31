#!/usr/bin/env python3
"""Finite replay of locally prepared EPB blocks; loopback only; never generates blocks."""
import argparse, hashlib, json, pathlib, socket, struct, subprocess, tempfile, time, sys, os
from datetime import datetime, timezone

RPC_ALLOWED={'getblockchaininfo','getblockhash','getbestblockhash','getblockcount','getblockheader','getpeerinfo','getconnectioncount','getzmqnotifications','submitblock','getchaintips','getblock','stop'}
POLICY='42'*32
def digest(domain,*parts):
    return hashlib.sha256(b''.join(len(x).to_bytes(8,'big')+x for x in (domain,*parts))).digest()
def header_commit(h):
    return digest(b'EPB/observed-header/v1',h['height'].to_bytes(4,'big'),bytes(h['hash']),bytes(h['parent']),bytes(h['tx_root']))
def verify_proof(p):
    proof=p['proof'];i=proof['index'];n=proof['count'];count=n
    assert 0<=i<n<=2048
    cur=digest(b'EPB/observer/leaf/v1',i.to_bytes(8,'big'),header_commit(p['header']))
    k=0
    while n>1:
        s=bytes(proof['siblings'][k])
        if i%2==0 and i+1==n:assert s==cur
        cur=digest(b'EPB/observer/node/v1',cur,s) if i%2==0 else digest(b'EPB/observer/node/v1',s,cur)
        i//=2;n=(n+1)//2;k+=1
    assert k==len(proof['siblings'])
    tree=digest(b'EPB/observer/root/v1',count.to_bytes(8,'big'),cur)
    assert tree==bytes(p['tree_root'])
    root=digest(b'EPB/observation/v1',bytes(p['genesis']),p['first_height'].to_bytes(4,'big'),tree)
    assert root==bytes(p['observation_root'])
    return root.hex()
def verify_journal(path,genesis,finaltip,root):
    previous=bytes(32);entries=[json.loads(x) for x in path.read_text().splitlines()]
    assert len(entries)>=5
    for i,e in enumerate(entries,1):
        assert e['seq']==i and bytes(e['previous'])==previous and bytes(e['genesis']).hex()==genesis
        previous=digest(b'EPB/local-audit/v1',i.to_bytes(8,'big'),previous,bytes(e['genesis']),e['height'].to_bytes(4,'big'),bytes(e['tip']),bytes(e['root']))
        assert previous==bytes(e['hash'])
    assert bytes(entries[-1]['tip']).hex()==finaltip and bytes(entries[-1]['root']).hex()==root
    return {'entries':len(entries),'journal_head':previous.hex()}
def verify_fixture(f):
    assert f['format']==1 and f['network']=='EPB-private-regtest' and f['local_fixture_only']
    assert len(f['main'])==len(f['fork'])==3
    assert [b['height'] for b in f['main']]==[1,2,3] and [b['height'] for b in f['fork']]==[2,3,4]
    assert f['expected_ancestor']==1
    seen=set()
    for parent,seq in ((f['genesis'],f['main']),(f['main'][0]['hash'],f['fork'])):
        for b in seq:
            raw=bytes.fromhex(b['raw'])
            assert 80<len(raw)<100_000
            assert hashlib.sha256(hashlib.sha256(raw[:80]).digest()).digest()[::-1].hex()==b['hash']
            assert raw[4:36][::-1].hex()==parent==b['parent']
            assert b['hash'] not in seen
            seen.add(b['hash']);parent=b['hash']
    assert f['fork'][-1]['hash']==f['expected_final_tip']
    return len(seen)
def free_ports(n):
    ss=[socket.socket() for _ in range(n)]
    try:
        for s in ss:s.bind(('127.0.0.1',0))
        return [s.getsockname()[1] for s in ss]
    finally:
        for s in ss:s.close()
def wait(predicate,label,timeout=45):
    end=time.monotonic()+timeout;last=None
    while time.monotonic()<end:
        try:
            v=predicate()
            if v:return v
        except (RuntimeError,subprocess.SubprocessError,ValueError,OSError) as e:last=str(e)
        time.sleep(.15)
    raise RuntimeError(f'{label} timed out: {last}')
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ('bin-dir','fixture','adapter','output-dir'):p.add_argument('--'+arg,required=True,type=pathlib.Path)
    p.add_argument('--fixture-only',action='store_true')
    a=p.parse_args();f=json.loads(a.fixture.read_text());count=verify_fixture(f)
    if a.fixture_only:
        print('Fixture structural verification PASS:',count);return
    import zmq
    a.output_dir.mkdir(parents=True,exist_ok=False)
    out=a.output_dir.resolve();tests=[];processes=[];subscriptions=[];ctx=None;nodes={};sockets={};events=[];changes={}
    result={'status':'FAIL','tests':tests,'fixture_sha256':hashlib.sha256(a.fixture.read_bytes()).hexdigest(),'no_block_generation':True,'network':'private loopback only','not_production':True,'utc':datetime.now(timezone.utc).isoformat()}
    def passed(name,detail=None):
        row={'test':name,'status':'PASS','detail':detail};tests.append(row);print(json.dumps(row),flush=True)
    def spawn(name,cmd):
        log=out/f'{name}.log'
        with log.open('w') as h:proc=subprocess.Popen(list(map(str,cmd)),stdout=h,stderr=subprocess.STDOUT)
        processes.append((name,proc,log));return proc
    def call(name,method,*args,raw=False):
        assert method in RPC_ALLOWED
        d,rpc=nodes[name]
        r=subprocess.run([str(cli),'-regtest',f'-datadir={d}',f'-rpcport={rpc}','-rpcconnect=127.0.0.1','-rpcclienttimeout=4',method,*map(str,args)],capture_output=True,text=True,timeout=10)
        if r.returncode:raise RuntimeError(f'{name} {method}: {r.stderr.strip()}')
        x=r.stdout.strip();return x if raw else (json.loads(x) if x else None)
    def query(name,kind,*rest):
        r=subprocess.run([str(side),'query',str(sockets[name]),kind,*map(str,rest)],capture_output=True,text=True,timeout=40)
        if r.returncode:raise RuntimeError(f'{name} {kind}: {r.stderr.strip()}')
        value=json.loads(r.stdout);assert value['ok'] and value['version']==1
        return value['result']
    def current(name,tip):
        st=query(name,'status')
        return st if bytes(st['tip']['hash']).hex()==tip else None
    def receive_until(name,expect,timeout=15):
        s=dict(subscriptions)[name];end=time.monotonic()+timeout;seen=[]
        while time.monotonic()<end:
            if not s.poll(max(1,int((end-time.monotonic())*1000))):break
            topic,payload,seq=s.recv_multipart();assert len(seq)==4
            assert topic in (b'hashblock',b'sequence')
            e={'node':name,'topic':topic.decode(),'hash':payload[:32].hex(),'sequence':struct.unpack('<I',seq)[0]}
            if topic==b'sequence':
                assert len(payload)==33 and payload[32:] in (b'C',b'D')
                e['kind']=payload[32:].decode()
            else:assert len(payload)==32
            events.append(e);seen.append(e)
            if expect(seen):return seen
        raise RuntimeError(f'ZMQ messages not observed on {name}: {seen}')
    def replay(name,b,side_branch=False):
        reply=call(name,'submitblock',b['raw'],raw=True)
        print('SUBMIT',name,b['height'],b['hash'],repr(reply),flush=True)
        assert reply in (('','null','inconclusive') if side_branch else ('','null')),(name,b['hash'],reply)
        assert call(name,'getblock',b['hash'],0,raw=True)==b['raw']
        assert call(name,'getblockheader',b['hash'])['hash']==b['hash']
    cli=(a.bin_dir/'bitcoin-cli').resolve();node=(a.bin_dir/'bitcoind').resolve();side=(a.bin_dir/'epb-sidecar').resolve();tunnel=(a.bin_dir/'epb-tunnel-lab').resolve()
    try:
        with tempfile.TemporaryDirectory(prefix='epb-replay-') as temp:
            root=pathlib.Path(temp);root.chmod(0o700)
            rpa,rpb,backend,remote,front,zpa,zpb=free_ports(7)
            genesis=f['genesis'];passed('fixed_local_fixture_verified',{'blocks':count,'common_ancestor':1})
            keydir=root/'keys';keydir.mkdir(mode=0o700)
            for name in ('A','B'):
                key=keydir/f'{name}.key';pub=keydir/f'{name}.json'
                pub.write_text(subprocess.check_output([str(tunnel),'keygen',str(key)],text=True,timeout=10));assert key.stat().st_mode&0o077==0
            def flags(name,rpc,zport):
                d=root/f'node-{name}';d.mkdir(mode=0o700);nodes[name]=(d,rpc)
                return [node,'-regtest',f'-datadir={d}',f'-rpcport={rpc}','-rpcbind=127.0.0.1','-rpcallowip=127.0.0.1','-dnsseed=0','-fixedseeds=0','-listenonion=0','-discover=0','-natpmp=0','-disablewallet=1','-server=1','-printtoconsole=1','-onlynet=ipv4',f'-zmqpubhashblock=tcp://127.0.0.1:{zport}',f'-zmqpubsequence=tcp://127.0.0.1:{zport}']
            try:
                spawn('node-B',flags('B',rpb,zpb)+['-connect=0','-listen=1',f'-bind=127.0.0.1:{backend}',f'-port={backend}'])
                wait(lambda:call('B','getblockchaininfo'),'B genesis')
                spawn('bridge-B',[tunnel,'accept',keydir/'B.key',keydir/'A.json',genesis,POLICY,1,remote,backend])
                spawn('bridge-A',[tunnel,'connect',keydir/'A.key',keydir/'B.json',genesis,POLICY,1,front,remote])
                wait(lambda:all('bridge ready on loopback' in log.read_text() for name,proc,log in processes if name.startswith('bridge-')),'bridges')
                spawn('node-A',flags('A',rpa,zpa)+['-listen=0',f'-connect=127.0.0.1:{front}'])
                wait(lambda:call('A','getblockchaininfo'),'A genesis')
                for name in ('A','B'):
                    assert call(name,'getblockhash',0,raw=True)==genesis and call(name,'getblockcount')==0
                wait(lambda:all(len(call(n,'getpeerinfo'))==1 and call(n,'getpeerinfo')[0]['version']>0 for n in ('A','B')),'peer handshake')
                assert call('A','getpeerinfo')[0]['addr']==f'127.0.0.1:{front}'
                assert all(proc.poll() is None for _,proc,_ in processes)
                passed('two_nodes_single_authenticated_loopback_tunnel',{'A_peers':1,'B_peers':1})
                ctx=zmq.Context()
                for name,z in (('A',zpa),('B',zpb)):
                    d,rpc=nodes[name];sd=root/f'side-{name}';sd.mkdir(mode=0o700);sock=sd/'control.sock';sockets[name]=sock
                    spawn(f'sidecar-{name}',[side,'serve',cli,d,rpc,genesis,sock])
                    wait(lambda:sock.exists(),f'{name} IPC socket')
                    assert sock.stat().st_mode&0o777==0o600
                    assert current(name,genesis)
                    sub=ctx.socket(zmq.SUB);sub.setsockopt(zmq.LINGER,0)
                    for topic in (b'hashblock',b'sequence'):sub.setsockopt(zmq.SUBSCRIBE,topic)
                    sub.connect(f'tcp://127.0.0.1:{z}');subscriptions.append((name,sub))
                    spawn(f'adapter-{name}',[sys.executable,a.adapter.resolve(),'--socket',sock,'--port',z,'--poll-seconds','120'])
                    wait(lambda:(out/f'adapter-{name}.log').stat().st_size>0,f'{name} adapter initial refresh')
                time.sleep(.7)
                passed('real_IPC_and_ZMQ_adapters_both_nodes_active')
                for b in f['main']:
                    replay('A',b)
                    wait(lambda:call('B','getbestblockhash',raw=True)==b['hash'],'A→B propagation')
                    for name in ('A','B'):
                        receive_until(name,lambda es:any(x['topic']=='hashblock' and x['hash']==b['hash'] for x in es) and any(x['kind']=='C' and x['hash']==b['hash'] for x in es if 'kind' in x))
                        wait(lambda:current(name,b['hash']),f'{name} actual notification-driven refresh')
                passed('three_preproduced_blocks_propagated_A_to_B_and_notified',{'height':3})
                old={n:current(n,f['main'][-1]['hash']) for n in ('A','B')}
                oldroot=verify_proof(query('A','proof',3))
                assert all(bytes(old[n]['root']).hex()==oldroot for n in ('A','B'))
                passed('independent_merkle_proof_and_identical_old_root',oldroot)
                for b in f['fork'][:-1]:replay('B',b,side_branch=True)
                assert call('A','getbestblockhash',raw=True)==f['main'][-1]['hash'] and call('B','getbestblockhash',raw=True)==f['main'][-1]['hash']
                passed('short_or_equal_side_branch_does_not_replace_active_chain')
                final=f['fork'][-1]['hash'];replay('B',f['fork'][-1]);wait(lambda:call('A','getbestblockhash',raw=True)==final,'B→A reorganization')
                assert call('A','getblockcount')==call('B','getblockcount')==4
                passed('longer_branch_propagated_B_to_A_real_reorganization',{'tip':final,'height':4})
                required=[(f['main'][2]['hash'],'D'),(f['main'][1]['hash'],'D')]+[(b['hash'],'C') for b in f['fork']]
                for name in ('A','B'):
                    def found(es):
                        seq=[(x['hash'],x['kind']) for x in es if x['topic']=='sequence']
                        return seq==required and any(x['topic']=='hashblock' and x['hash']==final for x in es)
                    receive_until(name,found)
                    wait(lambda:current(name,final),f'{name} adapter reorg refresh')
                    rows=[]
                    for line in (out/f'adapter-{name}.log').read_text().splitlines():
                        try:rows.append(json.loads(line))
                        except ValueError:continue
                    matches=[r for r in rows if 'tip' in r and bytes(r['tip']).hex()==final and r.get('changed')]
                    assert matches and matches[-1]['known_ancestor']==1 and bytes(matches[-1]['previous_tip']).hex()==f['main'][-1]['hash']
                    changes[name]=matches[-1]
                passed('actual_ZMQ_disconnect_connect_order_and_BPQA_ancestor_both_nodes',{'disconnect':2,'connect':3,'ancestor':1})
                newroot=verify_proof(query('A','proof',4))
                assert newroot!=oldroot and verify_proof(query('B','proof',4))==newroot
                assert all(bytes(query(n,'status')['root']).hex()==newroot for n in ('A','B'))
                passed('independent_merkle_proof_after_reorg_and_new_equal_root',newroot)
                journals={}
                for n in ('A','B'):
                    path=sockets[n].parent/'observations.jsonl'
                    journals[n]=verify_journal(path,genesis,final,newroot)
                    (out/f'audit-{n}.jsonl').write_text(path.read_text())
                passed('both_local_audit_hash_chains_independently_verified',journals)
                assert all(proc.poll() is None for _,proc,_ in processes)
                assert all(len(call(n,'getpeerinfo'))==1 and call(n,'getblockcount')==4 for n in ('A','B'))
                passed('final_state_identical_and_no_external_peers_or_new_blocks',{'height':4,'tip':final})
                result['status']='PASS'
            finally:
                if ctx:
                    for _,s in subscriptions:s.close()
                    ctx.term()
                for n in nodes:
                    try:call(n,'stop',raw=True)
                    except Exception:pass
                for name,proc,_ in reversed(processes):
                    if proc.poll() is None:
                        try:proc.wait(timeout=1)
                        except subprocess.TimeoutExpired:
                            proc.terminate()
                            try:proc.wait(timeout=10)
                            except subprocess.TimeoutExpired:proc.kill();proc.wait()
                result['processes_stopped']=all(proc.poll() is not None for _,proc,_ in processes)
    except Exception as exc:
        tests.append({'test':'suite','status':'FAIL','detail':str(exc)})
        raise
    finally:
        (out/'results.json').write_text(json.dumps(result,indent=2)+'\n')
        (out/'zmq-events.json').write_text(json.dumps(events,indent=2)+'\n')
        (out/'reorg-changes.json').write_text(json.dumps(changes,indent=2)+'\n')
if __name__=='__main__':main()
