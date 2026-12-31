#!/usr/bin/env python3
"""Finite isolated private CP21 nodes; all keys public and all coins valueless."""
import copy,hashlib,importlib.util,json,os,pathlib,shutil,socket,struct,subprocess,sys,tempfile,time
from decimal import Decimal
ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'upstream/bitcoin-core/test/functional'))
from test_framework.blocktools import create_block,create_coinbase,add_witness_commitment
from test_framework.messages import CTransaction,CTxOut
from test_framework.script import CScript
from io import BytesIO
spec=importlib.util.spec_from_file_location('wire',ROOT/'scripts/test-phase3-policy.py');wire=importlib.util.module_from_spec(spec);spec.loader.exec_module(wire)
E=ROOT/'evidence/phase4b3b';BIN=ROOT/'.build/phase4b3b/bin'
GEN=json.loads((E/'genesis.json').read_text())['genesis'];FIX=json.loads((E/'initial-public.json').read_text())
INITIAL=bytes.fromhex(FIX['state']);S=[bytes.fromhex(x) for x in FIX['scripts']]
rows=[]
def passed(name,**kw):
 rows.append({'check':name,'status':'PASS',**kw});print(json.dumps(rows[-1]),flush=True)
def freeport():
 with socket.socket() as s:s.bind(('127.0.0.1',0));return s.getsockname()[1]
def state_script(s):
 n=len(s);push=bytes([n]) if n<=75 else b'\x4c'+bytes([n]) if n<=255 else b'\x4d'+struct.pack('<H',n)
 return b'\x6a'+push+s
def chunks(a):
 count=(len(a)+2047)//2048
 for i in range(count):yield state_script(b'EPBC\x01'+struct.pack('>HHI',i,count,len(a))+a[i*2048:(i+1)*2048])
def rwd(h):
 nominal=5_000_000_000>>(h//210000);normal=nominal-(5_000_000 if h<=210000 else 0)
 p=normal//100 if h<262801 else 0;c=normal//100 if h<420481 else 0
 return normal-p-c,p+(1_050_000_000_000 if h==1 else 0),c
class Node:
 def __init__(self,root,name):
  self.name=name;self.dir=root/name;self.dir.mkdir();self.bin=root/(name+'bin');shutil.copytree(BIN,self.bin);self.rpc=freeport();self.p2p=freeport();self.starts=0;self.p=None
 def call(self,method,*args,raw=False,fail=False):
  p=subprocess.run([str(self.bin/'bitcoin-cli'),'-regtest',f'-datadir={self.dir}',f'-rpcport={self.rpc}','-rpcconnect=127.0.0.1','-rpcclienttimeout=15','-stdin',method],input=''.join(str(x)+'\n' for x in args),text=True,capture_output=True,timeout=25)
  if p.returncode:
   if fail:return {'error':p.stderr.strip(),'exit':p.returncode}
   raise RuntimeError(f'{self.name} {method}: {p.stderr.strip()}')
  out=p.stdout.strip()
  return out if raw else json.loads(out,parse_float=Decimal) if out else None
 def start(self,extra=(),expect_fail=False):
  self.starts+=1
  self.log=(E/f'{self.name}-{self.starts}.log').open('w')
  self.p=subprocess.Popen([str(self.bin/'bitcoind'),'-regtest',f'-datadir={self.dir}',f'-rpcport={self.rpc}',f'-port={self.p2p}','-rpcbind=127.0.0.1','-rpcallowip=127.0.0.1','-connect=0','-listen=1',f'-bind=127.0.0.1:{self.p2p}','-onlynet=ipv4','-discover=0','-dnsseed=0','-fixedseeds=0','-listenonion=0','-natpmp=0','-server=1','-par=2','-assumevalid=0','-persistmempool=0','-acceptnonstdtxn=0','-printtoconsole=1',*extra],stdout=self.log,stderr=subprocess.STDOUT)
  for _ in range(150):
   if self.p.poll() is not None:
    self.log.close()
    if expect_fail:return False
    raise RuntimeError(f'{self.name} exited {self.p.returncode}')
   try:self.call('getblockchaininfo');return True
   except Exception:time.sleep(.1)
  raise RuntimeError('start timeout')
 def stop(self):
  if self.p and self.p.poll() is None:
   try:self.call('stop',fail=True);self.p.wait(timeout=15)
   except Exception:self.p.terminate();self.p.wait(timeout=10)
  if getattr(self,'log',None) and not self.log.closed:self.log.close()
 def tip(self):return self.call('getbestblockhash',raw=True)
 def height(self):return self.call('getblockcount')
 def mine(self,n):
  d=self.call('getdescriptorinfo','raw(51)')['descriptor'];return self.call('generatetodescriptor',n,d)
 def coin(self,block,script):
  b=self.call('getblock',block,2);tx=b['tx'][0]
  for o in tx['vout']:
   if o['scriptPubKey']['hex']==script.hex():return {'txid':tx['txid'],'vout':o['n'],'amount':int(o['value']*100_000_000),'height':b['height'],'script':script}
  raise AssertionError('missing coin '+script.hex())
 def state(self,block=None):
  b=self.call('getblock',block or self.tip(),2);v=b['tx'][0]['vout'][0 if b['height']==0 else 1]['scriptPubKey']['hex'];x=bytes.fromhex(v)
  assert x[:4]==b'\x6a\x4d\x90\x01';return x[4:]
 def utxo(self,c):return self.call('gettxout',c['txid'],c['vout'],'false')
 def block(self,*,after=None,action=b'',pay=None,txs=(),fee=0,carrier=True):
  tmpl=self.call('getblocktemplate',json.dumps({'rules':['segwit']}));h=tmpl['height'];p=self.state();after=p if after is None else after
  if pay is None:pay=bytes([0x52,0x21,p[142]])+p[239:271] # fixed descriptor: 13 +129 + 1+96
  # use exact offsets from 400 byte state descriptors (role 0/1).
  personal=bytes([0x52,0x21,p[13]])+p[110:142]
  m,x,y=rwd(h);cb=create_coinbase(h,nValue=0,script_pubkey=CScript(b'\x51'));cb.vout[0].nValue=m+fee
  if carrier:
   cb.vout.append(CTxOut(0,CScript(state_script(after))))
   for ch in chunks(action):cb.vout.append(CTxOut(0,CScript(ch)))
  if x:cb.vout.append(CTxOut(x,CScript(personal)))
  if y:cb.vout.append(CTxOut(y,CScript(pay)))
  b=create_block(tmpl=tmpl,coinbase=cb,txlist=list(txs));add_witness_commitment(b);b.hashMerkleRoot=b.calc_merkle_root();b.solve();return b
 def submit(self,b,fail=False):return self.call('submitblock',b.serialize().hex(),raw=True,fail=fail)
 def accept(self,b):
  assert self.submit(b)=='';assert self.tip()==b.hash_hex
 def reject(self,b,reason):
  tip=self.tip();v=self.submit(b);assert reason in v,(v,reason);assert self.tip()==tip
 def receive(self,other,ids):
  for b in ids:
   raw=other.call('getblock',b,0,raw=True);r=self.call('submitblock',raw,raw=True);assert r in ('','duplicate','inconclusive'),r
def wait(pred,limit=40):
 end=time.monotonic()+limit
 while time.monotonic()<end:
  if pred():return
  time.sleep(.15)
 raise AssertionError('timeout')
def main():
 nodes=[];signer=None
 try:
  with tempfile.TemporaryDirectory(prefix='epb21-private-') as d:
   d=pathlib.Path(d);a=Node(d,'A');b=Node(d,'B');nodes.extend([a,b])
   signer=subprocess.Popen([BIN/'epb-4b3b-fixture'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True)
   assert json.loads(signer.stdout.readline())==FIX
   def sign(cmd):
    signer.stdin.write(cmd+'\n');signer.stdin.flush();r=json.loads(signer.stdout.readline());assert 'error' not in r,r;return r
   def action(node,kind,auth,new):
    r=sign(f'action {node.tip()} {node.height()} {node.state().hex()} {kind} {auth} {new}')
    return bytes.fromhex(r['action']),bytes.fromhex(r['state'])
   def spend(coin,h,dest,fee=10000):
    req={'genesis':bytes.fromhex(GEN),'height':h,'version':2,'lock':0,'selected':0,'inputs':[(bytes.fromhex(coin['txid']),coin['vout'],0xffffffff,coin['amount'],coin['height'],coin['script'])],'outputs':[(coin['amount']-fee,dest)],'witness':[b'']*4}
    w=sign('spend '+wire.pack(req).hex())['witness'];raw=wire.bitcoin_tx(req,witness=[bytes.fromhex(x) for x in w]);tx=CTransaction();tx.deserialize(BytesIO(raw));return tx
   assert a.start() and b.start()
   assert a.tip()==b.tip()==GEN and a.state()==b.state()==INITIAL;passed('new_genesis_both_nodes',genesis=GEN)
   h1=a.mine(1)[0];b.receive(a,[h1]);old=a.coin(h1,S[1]);personal=a.coin(h1,S[0])
   assert old['amount']==49_950_000 and personal['amount']==1_050_049_950_000 and a.coin(h1,b'\x51')['amount']==4_895_100_000
   assert a.state()==INITIAL;passed('first_mined_coinbase_exact_initial_and_roles',height=1)
   early=spend(old,2,S[0]);a.reject(a.block(txs=[early],fee=10000),'premature-spend-of-coinbase');passed('immature_coinbase_rejected_by_consensus')
   act,new=action(a,'designate',3,4)
   a.reject(a.block(after=new),'bad-cb-epb-state');a.reject(a.block(after=new,action=act,pay=S[3]),'bad-cb-epb-state')
   bad=bytearray(act);bad[-1]^=1;a.reject(a.block(after=new,action=bad),'bad-cb-epb-state')
   a.reject(a.block(carrier=False),'bad-cb-epb-state');passed('invalid_transition_payment_signature_missing_carrier_rejected')
   valid=a.block(after=new,action=act)
   # Simulate an operational worker failure then recover same block.
   worker=a.bin/'epb-succession-verify-lab';worker.rename(worker.with_suffix('.held'))
   res=a.submit(valid,fail=True)
   wait(lambda:a.p.poll() is not None)
   worker.with_suffix('.held').rename(worker)
   a.stop();assert a.start()
   if a.tip()!=valid.hash_hex:a.accept(valid)
   assert a.state()==new and a.coin(valid.hash_hex,S[1])['amount']==49_950_000
   passed('worker_absence_stops_node_then_same_valid_block_recovers',rpc_result=str(res)[:300])
   h3=a.mine(1)[0];assert a.coin(h3,S[3])['amount']==49_950_000;passed('next_mined_block_new_custodian')
   fork=b.mine(3);a.receive(b,fork);assert a.tip()==b.tip() and a.height()==4 and a.state()==INITIAL;passed('natural_more_work_reorg_restores_old_custodian',height=4)
   a.reject(a.block(after=new,action=act),'bad-cb-epb-state');passed('orphaned_action_replay_wrong_parent_rejected')
   act2,new2=action(a,'designate',3,4);z=a.block(after=new2,action=act2);a.accept(z)
   h6=a.mine(1)[0];coin_new=a.coin(h6,S[3]);assert a.state()==new2;passed('new_branch_designation_and_new_reward')
   rot,rs=action(a,'rotate',3,5);q=a.block(after=rs,action=rot);a.accept(q)
   assert a.coin(q.hash_hex,S[3])['amount']==49_950_000;passed('authority_rotation_preserves_reward')
   act3,st3=action(a,'designate',5,2);q2=a.block(after=st3,action=act3);a.accept(q2)
   assert a.state()==st3 and a.coin(q2.hash_hex,S[3])['amount']==49_950_000;passed('rotated_authority_can_designate')
   a.mine(99-a.height())
   early99=spend(old,100,S[0]);a.reject(a.block(txs=[early99],fee=10000),'premature-spend-of-coinbase')
   a.mine(1);assert a.height()==100
   for c in [old,personal]:
    tx=spend(c,101,S[0]);raw=tx.serialize().hex()
    result=a.call('testmempoolaccept',json.dumps([raw]))[0];assert result['allowed'],result
    a.call('sendrawtransaction',raw,raw=True)
   a.mine(1);assert a.utxo(old) is None and a.utxo(personal) is None;passed('mature_old_custodian_and_creator_initial_spent',height=101)
   a.mine(105-a.height());tx=spend(coin_new,106,S[0]);raw=tx.serialize().hex()
   assert a.call('testmempoolaccept',json.dumps([raw]))[0]['allowed'];a.call('sendrawtransaction',raw,raw=True);a.mine(1)
   assert a.utxo(coin_new) is None;passed('former_new_custodian_mature_coin_remains_spendable',height=106)
   tip=a.tip();a.stop();assert a.start();assert a.tip()==tip and a.state()==st3
   assert a.call('verifychain',4,0);passed('restart_and_verifychain_level4',height=a.height())
   # Actual loopback peer synchronization after fork. -connect=0 blocks automatic peers.
   b.call('addnode',f'127.0.0.1:{a.p2p}','onetry')
   wait(lambda:b.tip()==a.tip(),60)
   aa=a.call('gettxoutsetinfo');bb=b.call('gettxoutsetinfo')
   assert aa['hash_serialized_3']==bb['hash_serialized_3'] and aa['txouts']==bb['txouts']
   assert b.state()==a.state();passed('two_real_nodes_p2p_sync_same_utxo_and_state',height=a.height(),utxos=aa['txouts'],commitment=aa['hash_serialized_3'])
   for n in nodes:n.stop()
   (E/'results.json').write_text(json.dumps({'status':'PASS','checks':rows,'genesis':GEN,'tip':tip},indent=2)+'\n')
 except Exception as e:
  (E/'results.json').write_text(json.dumps({'status':'FAIL','checks':rows,'error':repr(e)},indent=2)+'\n');raise
 finally:
  for n in nodes:n.stop()
  if signer:
   signer.stdin.close();signer.wait(timeout=10)
if __name__=='__main__':main()
