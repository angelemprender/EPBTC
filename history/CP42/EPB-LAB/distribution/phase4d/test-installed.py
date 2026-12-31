#!/usr/bin/env python3
"""Finite three-node CP23 test. Strict release by default. Lab-only substitution is separate."""
import argparse,hashlib,importlib.util,json,os,pathlib,shutil,socket,stat,subprocess,sys,tempfile,time,traceback
R=pathlib.Path(__file__).resolve().parent
sp=importlib.util.spec_from_file_location('launcher',R/'epb-node.py');m=importlib.util.module_from_spec(sp);sp.loader.exec_module(m)
p=argparse.ArgumentParser();p.add_argument('--results',type=pathlib.Path,required=True);p.add_argument('--lab-only-core',type=pathlib.Path);p.add_argument('--lab-only-proxy',type=pathlib.Path);a=p.parse_args()
assert bool(a.lab_only_core)==bool(a.lab_only_proxy)
LAB=bool(a.lab_only_core);CORE=a.lab_only_core.resolve() if LAB else m.B;PROXY=a.lab_only_proxy.resolve() if LAB else m.B/'epb-peer-lab'
E=a.results.absolute();E.mkdir(parents=True,exist_ok=False);rows=[];ps=[];fs=[];tmp=pathlib.Path(tempfile.mkdtemp(prefix='epb23-'));ports=set()
def ck(s,**kw):rows.append({'check':s,'status':'PASS',**kw});print(json.dumps(rows[-1]),flush=True)
def port():
    while True:
        with socket.socket() as s:s.bind(('127.0.0.1',0));n=s.getsockname()[1]
        if n not in ports:ports.add(n);return n
def call(n,cmd,*args):return m.rpc(n,m.config(n),cmd,*args,bin=CORE)
def tip(n):return call(n,'getbestblockhash')
def cnt(n):return len([p for p in json.loads(call(n,'getpeerinfo')) if p['version']>0])
def wait(fn,t=45):
    end=time.monotonic()+t;last=None
    while time.monotonic()<end:
        try:
            if fn():return
        except (OSError,subprocess.SubprocessError,ValueError) as e:last=e
        time.sleep(.2)
    raise RuntimeError('timeout: '+str(last))
def spawn(args,name):
    f=(E/(name+'.log')).open('w');fs.append(f);q=subprocess.Popen([str(x) for x in args],stdout=f,stderr=subprocess.STDOUT);ps.append(q);return q
def stop(q):
    if q.poll() is None:q.terminate()
    try:q.wait(15)
    except subprocess.TimeoutExpired:q.kill();q.wait()
def mine(n,k):return json.loads(call(n,'generatetodescriptor',k,json.loads(call(n,'getdescriptorinfo','raw(51)'))['descriptor']))
def attempt_proxy(n,label,pn=29644):
    s=socket.socket(socket.AF_INET if LAB else socket.AF_UNIX,socket.SOCK_STREAM);s.settimeout(5)
    with s:
        s.connect(('127.0.0.1',local[n]) if LAB else str(n/'p.sock'));s.sendall(b'\x05\x01\x00');assert s.recv(2)==b'\x05\x00'
        name=label.encode();s.sendall(b'\x05\x01\x00\x03'+bytes([len(name)])+name+pn.to_bytes(2,'big'))
        return s.recv(10)[1]
def no_listen(p):
    with socket.socket() as s:s.settimeout(.2);return s.connect_ex(('127.0.0.1',p))!=0
def start(n,tag):
    d=m.config(n)
    if not LAB:
        q=spawn([sys.executable,R/'epb-node.py','run',n],tag+'-supervisor')
        wait(lambda:q.poll() is None and call(n,'getblockhash',0)==m.GEN,35)
        return [q]
    data={'socket':str(n/'p.sock'),'local_key':str(n/'peer.key'),'private_lan':False,'peers':d['peers'],'local_tcp_port':local[n]}
    m.dump(n/'proxy-test.json',data)
    q=spawn([PROXY,n/'proxy-test.json'],tag+'-proxy')
    wait(lambda:q.poll() is None and 'proxy ready' in (E/(tag+'-proxy.log')).read_text(),10)
    c=spawn(m.core_args(n,d,bin=CORE,proxy='127.0.0.1:'+str(local[n]))+['-port='+str(p2p[n])],tag+'-core')
    wait(lambda:c.poll() is None and call(n,'getblockhash',0)==m.GEN,30)
    return [q,c]
def shutdown(n,children):
    if LAB:
        try:call(n,'stop')
        except subprocess.SubprocessError:pass
        for q in reversed(children):stop(q)
    else:stop(children[0])
def main():
    m.verify();ck('release binary integrity')
    # Actual CP23 startup restrictions checked even in the substitution.
    bad=tmp/'bad';bad.mkdir(mode=0o700)
    for opts,msg in [(['-proxy=0'],'one absolute Unix socket'),(['-proxy=127.0.0.1:1'],'one absolute Unix socket'),(['-proxy=unix:'+str(bad/'x.sock'),'-listen=1'],'closed P2P')]:
        r=subprocess.run([m.B/'bitcoind','-regtest','-datadir='+str(bad),*opts],capture_output=True,text=True,timeout=10)
        assert r.returncode!=0 and msg in r.stderr,r.stderr
    ck('compiled CP23 refuses missing/ TCP proxy and direct P2P listener')
    if not LAB:
        try:
            with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as s:s.bind(str(tmp/'probe.sock'));s.listen()
            (tmp/'probe.sock').unlink()
        except OSError as ex:raise RuntimeError('AF_UNIX unavailable: '+str(ex))
    for n in nodes:m.init(n,port(),False)
    assert len({hashlib.sha256((n/'peer.pub.json').read_bytes()).digest() for n in nodes})==3
    assert all(stat.S_IMODE(n.stat().st_mode)==0o700 and stat.S_IMODE((n/'peer.key').stat().st_mode)==0o600 for n in nodes)
    ck('three local independent private credentials')
    ab,bc=port(),port()
    for n,l,peer,mode,pn in [(A,'b',B,Cdial,ab),(B,'a',A,'accept',ab),(B,'c',C,Cdial,bc),(C,'b',B,'accept',bc)]:m.add(n,l,peer/'peer.pub.json',mode,'127.0.0.1:'+str(pn))
    for l,endpoint in [('other','8.8.8.8:12345'),('b','127.0.0.1:'+str(ab))]:
        try:m.add(A,l,C/'peer.pub.json','dial',endpoint)
        except ValueError:pass
        else:raise AssertionError('unexpected pin acceptance')
    ck('manual pin registry rejects public destination and replacement')
    cc=start(C,'C1');bb=start(B,'B1');aa=start(A,'A1')
    for n in nodes:call(n,'setmocktime',1766707802)
    wait(lambda:cnt(A)==1 and cnt(B)==2 and cnt(C)==1,90)
    assert all(all(not p['inbound'] for p in json.loads(call(n,'getpeerinfo'))) for n in nodes)
    if LAB:assert all(no_listen(p2p[n]) for n in nodes)
    else:
        assert all(stat.S_IMODE((n/'p.sock').stat().st_mode)==0o600 for n in nodes)
        assert no_listen(29644), 'P2P port 29644 must be unused on this private test machine'
        assert all(any(x['name']=='ipv4' and x['proxy'].startswith('unix:') for x in json.loads(call(n,'getnetworkinfo'))['networks']) for n in nodes)
    ck('three Core nodes and two pinned hybrid links',boundary='TCP substitute' if LAB else 'Unix')
    assert attempt_proxy(A,'epb-unknown.invalid')!=0 and attempt_proxy(A,'epb-b.invalid',29645)!=0 and attempt_proxy(A,'127.0.0.1')!=0
    ck('SOCKS refuses unknown label, wrong port and numeric destination')
    ids=mine(A,3);wait(lambda:all(tip(n)==ids[-1] for n in nodes))
    assert json.loads(call(C,'getblock',ids[-1],2))['height']==3
    ck('forward relay across two hops and independent block reader',height=3)
    ids=mine(C,2);wait(lambda:all(tip(n)==ids[-1] for n in nodes))
    h=[json.loads(call(n,'gettxoutsetinfo'))['hash_serialized_3'] for n in nodes];assert len(set(h))==1
    ck('reverse relay and UTXO hash match',height=5,utxo=h[0])
    shutdown(B,bb);wait(lambda:cnt(A)==0 and cnt(C)==0,25)
    more=mine(A,2);assert call(C,'getblockcount')=='5'
    ck('intermediate peer outage; independent state retained; no route fallback')
    bb=start(B,'B2');call(B,'setmocktime',1766707802)
    wait(lambda:cnt(A)==1 and cnt(B)==2 and cnt(C)==1,90)
    wait(lambda:all(tip(n)==more[-1] for n in nodes),60)
    ck('reconnection through fresh authenticated links and catch-up',height=7)
    for n,ch in [(A,aa),(B,bb),(C,cc)]:shutdown(n,ch)
    cc=start(C,'C2');assert tip(C)==more[-1];shutdown(C,cc)
    ck('persistent chain after shutdown and restart')
    ck('all test processes stopped')
A,B,C=[tmp/x for x in 'abc'];nodes=[A,B,C];local={n:port() for n in nodes};p2p={n:port() for n in nodes};Cdial='dial'
status='FAIL'
try:main();status='PASS'
finally:
    for q in reversed(ps):stop(q)
    for f in fs:f.close()
    for n in nodes:
        if (n/'logs').is_dir():
            for f in (n/'logs').glob('*.log'):shutil.copyfile(f,E/(n.name+'-'+f.name))
    shutil.rmtree(tmp)
    (E/'results.json').write_text(json.dumps({'status':status,'local_boundary':'loopback substitute, CP22 Core' if LAB else 'native UNIX, CP23 Core','checks':rows},indent=2)+'\n')
