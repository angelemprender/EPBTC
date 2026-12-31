#!/usr/bin/env python3
"""Private EPB lab-node integration. No production funds or public peers.
--full additionally validates actual UNIX IPC and ZMQ on an ordinary Linux lab.
"""
import argparse,copy,json,os,pathlib,socket,subprocess,sys,tempfile,time
from decimal import Decimal
ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'upstream/bitcoin-core/test/functional'))
sys.path.insert(0,str(ROOT/'reference'))
from test_framework.messages import CBlock
from io import BytesIO
from monetary import allocate
GENESIS=json.loads((ROOT/'evidence/epb-lab-genesis-vector.json').read_text())['genesis']

def free_port():
 with socket.socket() as s:s.bind(('127.0.0.1',0));return s.getsockname()[1]

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--bin-dir',type=pathlib.Path,default=ROOT/'.build/epb-core-lab/bin');p.add_argument('--sidecar',type=pathlib.Path,default=ROOT/'.build/epb-sidecar-target/release/epb-sidecar');p.add_argument('--full',action='store_true');p.add_argument('--output',type=pathlib.Path,default=ROOT/'evidence/epb-lab-regtest-results.json');a=p.parse_args()
 daemon=(a.bin_dir/'bitcoind').resolve();cli=(a.bin_dir/'bitcoin-cli').resolve();side=a.sidecar.resolve()
 assert daemon.is_file() and cli.is_file() and side.is_file()
 results=[];details={};node=None;observer=None;publisher=None
 def passed(name,detail=None):
  row={'test':name,'status':'PASS'}
  if detail is not None:row['detail']=detail
  results.append(row);print(json.dumps(row),flush=True)
 def call(method,*args,raw=False):
  r=subprocess.run([str(cli),'-regtest',f'-datadir={datadir}',f'-rpcport={rpcport}','-rpcconnect=127.0.0.1','-rpcclienttimeout=10',method,*map(str,args)],capture_output=True,text=True,timeout=30)
  if r.returncode:raise RuntimeError(f'{method}: {r.stderr.strip()}')
  out=r.stdout.strip()
  if raw:return out
  return json.loads(out,parse_float=Decimal) if out else None
 def obs_once():
  r=subprocess.run([str(side),'observe-once',str(cli),str(datadir),str(rpcport),GENESIS],capture_output=True,text=True,timeout=60,check=True)
  return json.loads(r.stdout)
 def role(i):return '07'+b'EPBLAB'.hex()+f'{i:02x}'+'7551'
 def check_rewards(blockid,height):
  cb=call('getblock',blockid,2)['tx'][0]['vout'];balance={}
  for x in cb:
   script=x['scriptPubKey']['hex'];value=int(Decimal(x['value'])*100_000_000);balance[script]=balance.get(script,0)+value
  r=allocate(height)
  for i,expected in enumerate((r.creator_periodic,r.custodian,r.creator_initial),1):assert balance.get(role(i),0)==expected,(height,i,balance,expected)
  assert balance['51']==r.miner_subsidy and sum(balance.values())==r.issuance,(balance,r)
  passed(f'coinbase_exact_height_{height}',{'miner_polym':r.miner_subsidy,'creator_polym':r.creator_periodic,'custodian_polym':r.custodian,'initial_polym':r.creator_initial})
 def alter(raw,case):
  b=CBlock();b.deserialize(BytesIO(bytes.fromhex(raw)));v=b.vtx[0].vout
  ix=next(i for i,o in enumerate(v) if o.scriptPubKey.hex()==role(1))
  if case=='missing':v[0].nValue+=v[ix].nValue;del v[ix]
  elif case=='wrong_value':v[0].nValue+=1;v[ix].nValue-=1
  elif case=='duplicate':v[0].nValue-=v[ix].nValue;v.append(copy.deepcopy(v[ix]))
  elif case=='overissue':v[0].nValue+=1
  else:raise ValueError(case)
  b.hashMerkleRoot=b.calc_merkle_root();b.nNonce=0;b.solve();return b.serialize().hex()
 try:
  with tempfile.TemporaryDirectory(prefix='epb-private-regtest-') as tmp:
   datadir=pathlib.Path(tmp)/'node';datadir.mkdir(mode=0o700);rpcport=free_port();zmqport=free_port();log=pathlib.Path(tmp)/'node.log'
   flags=['-regtest',f'-datadir={datadir}',f'-rpcport={rpcport}','-rpcbind=127.0.0.1','-rpcallowip=127.0.0.1','-connect=0','-listen=0','-dnsseed=0','-fixedseeds=0','-listenonion=0','-natpmp=0','-discover=0','-server=1','-printtoconsole=1']
   if a.full:flags.append(f'-zmqpubhashblock=tcp://127.0.0.1:{zmqport}')
   with log.open('w') as f:node=subprocess.Popen([str(daemon),*flags],stdout=f,stderr=subprocess.STDOUT)
   try:
    for _ in range(100):
     if node.poll() is not None:raise RuntimeError('node exited: '+log.read_text()[-4000:])
     try:info=call('getblockchaininfo');break
     except (RuntimeError,subprocess.TimeoutExpired):time.sleep(.2)
    else:raise RuntimeError('node start timeout')
    assert info['blocks']==0 and call('getblockhash',0,raw=True)==GENESIS;passed('independent_genesis',GENESIS)
    template=call('getblocktemplate','{"rules":["segwit"]}');assert template['height']==1;assert template['coinbasevalue']==allocate(1).miner_subsidy;assert len(template['epblab_required_outputs'])==3;assert template.get('default_witness_commitment','').startswith('6a24aa21a9ed');passed('miner_template_required_outputs')
    d=call('getdescriptorinfo','raw(51)')['descriptor'];b1=call('generatetodescriptor',1,d)[0];check_rewards(b1,1);b2=call('generatetodescriptor',1,d)[0];check_rewards(b2,2)
    before=obs_once();assert bytes(before['headers'][-1]['hash']).hex()==b2;passed('rust_real_node_read_only_observation',bytes(before['root']).hex())
    if a.full:
     import zmq
     sockdir=pathlib.Path(tmp)/'sidecar';sockdir.mkdir(mode=0o700);sock=sockdir/'control.sock'
     observer=subprocess.Popen([str(side),'serve',str(cli),str(datadir),str(rpcport),GENESIS,str(sock)],stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,text=True)
     for _ in range(100):
      if sock.exists():break
      if observer.poll() is not None:raise RuntimeError(observer.stderr.read())
      time.sleep(.1)
     else:raise RuntimeError('socket startup timeout')
     def query(*args):return json.loads(subprocess.check_output([str(side),'query',str(sock),*map(str,args)],timeout=40,text=True))['result']
     assert bytes(query('status')['tip']['hash']).hex()==b2;assert query('proof',2)['proof']['index']==2;passed('actual_unix_ipc')
     ctx=zmq.Context();publisher=ctx.socket(zmq.SUB);publisher.setsockopt(zmq.LINGER,0);publisher.setsockopt(zmq.SUBSCRIBE,b'hashblock');publisher.setsockopt(zmq.RCVTIMEO,5000);publisher.connect(f'tcp://127.0.0.1:{zmqport}');time.sleep(.5)
     b3=call('generatetodescriptor',1,d)[0];topic,data,seq=publisher.recv_multipart();assert topic==b'hashblock' and data.hex()==b3 and len(seq)==4
     refresh=subprocess.check_output([sys.executable,str(ROOT/'scripts/epb-zmq-observer.py'),'--socket',str(sock),'--port',str(zmqport),'--once'],text=True,timeout=45);assert bytes(json.loads(refresh)['tip']).hex()==b3;assert bytes(query('status')['tip']['hash']).hex()==b3;passed('actual_zmq_notification_and_observer_refresh')
     call('invalidateblock',b3);query('refresh');publisher.close();publisher=None;ctx.term()
    raw=call('getblock',b2,0,raw=True);call('invalidateblock',b2);assert call('getblockcount')==1
    for case in ('missing','wrong_value','duplicate','overissue'):
     reason=call('submitblock',alter(raw,case),raw=True)
     expected='bad-cb-amount' if case=='overissue' else 'bad-cb-epb-payout';assert expected in reason,(case,reason);passed('consensus_reject_'+case,reason)
    alternative=call('getdescriptorinfo','raw(52)')['descriptor'];bnew=call('generatetodescriptor',1,alternative)[0];assert bnew!=b2;after=obs_once();assert bytes(after['headers'][-1]['hash']).hex()==bnew and before['root']!=after['root'];passed('regtest_reorganization_and_commitment_change')
    if a.full:
     r=query('refresh');assert r['changed'] and bytes(r['tip']).hex()==bnew;assert (sockdir/'observations.jsonl').stat().st_size>0;passed('actual_ipc_reorg_audit')
    details={'genesis':GENESIS,'full_local_interfaces':a.full}
   finally:
    if publisher is not None:publisher.close()
    if observer is not None:observer.terminate();observer.wait(timeout=10)
    if node is not None and node.poll() is None:
     try:call('stop',raw=True);node.wait(timeout=20)
     except Exception:node.terminate();node.wait(timeout=10)
    a.output.parent.mkdir(parents=True,exist_ok=True);a.output.with_suffix('.node.log').write_text(log.read_text())
 except Exception as exc:
  results.append({'test':'suite','status':'FAIL','detail':str(exc)});raise
 finally:
  a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(json.dumps({'status':'PASS' if results and all(x['status']=='PASS' for x in results) else 'FAIL','details':details,'tests':results,'not_production':True},indent=2)+'\n')
if __name__=='__main__':main()
