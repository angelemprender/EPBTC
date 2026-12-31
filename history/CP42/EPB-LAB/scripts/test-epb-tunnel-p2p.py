#!/usr/bin/env python3
"""Two independent EPB lab nodes through two BPQA bridge processes, loopback only."""
import argparse,json,os,pathlib,socket,subprocess,tempfile,time
ROOT=pathlib.Path(__file__).resolve().parents[1]
GENESIS=json.loads((ROOT/'evidence/epb-lab-genesis-vector.json').read_text())['genesis']
POLICY='42'*32 # lab-only pinned scope, not a consensus policy identifier

def port():
 with socket.socket() as s:s.bind(('127.0.0.1',0));return s.getsockname()[1]

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--bin-dir',type=pathlib.Path,default=ROOT/'.build/epb-core-lab/bin');p.add_argument('--tunnel',type=pathlib.Path,default=ROOT/'.build/epb-sidecar-target/release/epb-tunnel-lab');p.add_argument('--output',type=pathlib.Path,default=ROOT/'evidence/epb-lab-tunnel-p2p.json');a=p.parse_args();node=(a.bin_dir/'bitcoind').resolve();cli=(a.bin_dir/'bitcoin-cli').resolve();tunnel=a.tunnel.resolve();processes=[];tests=[]
 def pass_test(name,detail=None):
  x={'test':name,'status':'PASS','detail':detail};tests.append(x);print(json.dumps(x),flush=True)
 def wait_until(predicate,timeout=30):
  end=time.monotonic()+timeout;last=None
  while time.monotonic()<end:
   try:
    val=predicate()
    if val:return val
   except (subprocess.CalledProcessError,subprocess.TimeoutExpired,RuntimeError,ValueError) as e:last=str(e)
   time.sleep(.2)
  raise RuntimeError('timeout: '+str(last))
 try:
  with tempfile.TemporaryDirectory(prefix='epb-tunnel-test-') as tmp:
   root=pathlib.Path(tmp);root.chmod(0o700);rpc1,rpc2,backend,remote,front=[port() for _ in range(5)];assert len({rpc1,rpc2,backend,remote,front})==5
   keydir=root/'keys';keydir.mkdir(mode=0o700);k1=keydir/'a.key';k2=keydir/'b.key';p1=keydir/'a.json';p2=keydir/'b.json'
   for k,pub in [(k1,p1),(k2,p2)]:pub.write_text(subprocess.check_output([str(tunnel),'keygen',str(k)],text=True,timeout=10));assert k.stat().st_mode&0o077==0
   def spawn(name,cmd):
    path=root/f'{name}.log'
    with path.open('w') as f:proc=subprocess.Popen(list(map(str,cmd)),stdout=f,stderr=subprocess.STDOUT)
    processes.append((name,proc,path));return proc
   d1=root/'node_A';d2=root/'node_B';d1.mkdir(mode=0o700);d2.mkdir(mode=0o700)
   def flags(d,rpc):return [node,'-regtest',f'-datadir={d}',f'-rpcport={rpc}','-rpcbind=127.0.0.1','-rpcallowip=127.0.0.1','-dnsseed=0','-fixedseeds=0','-listenonion=0','-discover=0','-natpmp=0','-server=1','-printtoconsole=1','-onlynet=ipv4']
   def call(d,rpc,method,*args,raw=False):
    r=subprocess.run([str(cli),'-regtest',f'-datadir={d}',f'-rpcport={rpc}','-rpcconnect=127.0.0.1','-rpcclienttimeout=3',method,*map(str,args)],capture_output=True,text=True,timeout=10)
    if r.returncode:raise RuntimeError(r.stderr.strip())
    s=r.stdout.strip();return s if raw else (json.loads(s) if s else None)
   def A(m,*args,**kw):return call(d1,rpc1,m,*args,**kw)
   def B(m,*args,**kw):return call(d2,rpc2,m,*args,**kw)
   try:
    nb=spawn('node-B',flags(d2,rpc2)+['-connect=0','-listen=1',f'-bind=127.0.0.1:{backend}',f'-port={backend}']);wait_until(lambda:B('getblockchaininfo'))
    assert B('getblockhash',0,raw=True)==GENESIS
    tr=spawn('bridge-responder',[tunnel,'accept',k2,p1,GENESIS,POLICY,1,remote,backend]);ti=spawn('bridge-initiator',[tunnel,'connect',k1,p2,GENESIS,POLICY,1,front,remote])
    wait_until(lambda:all('bridge ready on loopback' in path.read_text() for name,proc,path in processes if name.startswith('bridge')))
    na=spawn('node-A',flags(d1,rpc1)+['-listen=0',f'-connect=127.0.0.1:{front}']);wait_until(lambda:A('getblockchaininfo'))
    assert A('getblockhash',0,raw=True)==GENESIS
    wait_until(lambda:len(A('getpeerinfo'))==len(B('getpeerinfo'))==1 and A('getpeerinfo')[0]['version']>0 and B('getpeerinfo')[0]['version']>0)
    assert ti.poll() is None and tr.poll() is None
    assert A('getpeerinfo')[0]['addr']==f'127.0.0.1:{front}' # only outbound path is bridge
    pass_test('two_node_handshake_through_two_hybrid_bridge_processes',{'node_a_peers':1,'node_b_peers':1,'scope':'loopback private chain'})
    desc=A('getdescriptorinfo','raw(51)')['descriptor'];b1=A('generatetodescriptor',1,desc)[0];wait_until(lambda:B('getbestblockhash',raw=True)==b1)
    pass_test('block_propagated_A_to_B',b1)
    desc2=B('getdescriptorinfo','raw(52)')['descriptor'];b2=B('generatetodescriptor',2,desc2)[-1];wait_until(lambda:A('getbestblockhash',raw=True)==b2)
    pass_test('blocks_propagated_B_to_A',b2)
    assert A('getblockcount')==B('getblockcount')==3;assert ti.poll() is None and tr.poll() is None;pass_test('same_chain_tip',3)
   finally:
    for fn in (A,B):
     try:fn('stop',raw=True)
     except Exception:pass
    for name,proc,path in reversed(processes):
     if proc.poll() is None:
      proc.terminate()
      try:proc.wait(timeout=10)
      except subprocess.TimeoutExpired:proc.kill();proc.wait()
     a.output.parent.mkdir(parents=True,exist_ok=True);(a.output.parent/f'epb-tunnel-{name}.log').write_text(path.read_text())
 except Exception as e:
  tests.append({'test':'suite','status':'FAIL','detail':str(e)});raise
 finally:
  a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(json.dumps({'status':'PASS' if tests and all(x['status']=='PASS' for x in tests) else 'FAIL','tests':tests,'not_production':True},indent=2)+'\n')
if __name__=='__main__':main()
