#!/usr/bin/env python3
"""CP22 private two-node test. No external peers; public test keys, no value."""
import copy,hashlib,importlib.util,json,os,pathlib,shutil,subprocess,tempfile,time
R=pathlib.Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('prev',R/'scripts/test-phase4b3b-regtest.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
from test_framework.segwit_addr import encode_segwit_address
E=pathlib.Path(os.environ.get('EPB_PHASE4C_EVIDENCE',str(R/'evidence/phase4c')));B=R/'.build/phase4c/bin'
gp=json.loads((E/'genesis.json').read_text());G=gp['genesis'];PH=gp['profile']
profile=json.loads((R/'spec/phase4c-testnet-profile.json').read_text());oldgen=m.GEN;oldS=m.S
m.E=E;m.BIN=B;m.GEN=G;m.FIX=json.loads((E/'initial-public.json').read_text());m.INITIAL=bytes.fromhex(m.FIX['state']);m.S=[bytes.fromhex(x) for x in m.FIX['scripts']]
check=m.passed
def command(args,**kw):return subprocess.run([str(x) for x in args],capture_output=True,text=True,timeout=10,**kw)
def decode(b):
 n=int(b,16);return (n&0x7fffff)<<(8*((n>>24)-3))
def encode(n):
 s=(n.bit_length()+7)//8
 w=n>>(8*(s-3)) if s>=3 else n<<(8*(3-s))
 if w&0x800000:w>>=8;s+=1
 return f'{(s<<24)|w:08x}'
def main():
 ns=[];ps=[];fs=[]
 try:
  proof=json.loads((E/'genesis-possession.json').read_text());f=B/'epb-4b3b-fixture'
  assert hashlib.sha256((R/'spec/phase4c-testnet-profile.json').read_bytes().rstrip(b'\n')).hexdigest()==PH
  assert profile['economics']==json.loads((R/'spec/phase4-economic-ratification.json').read_text())['economic']
  assert json.loads(command([f],input='',check=True).stdout)==m.FIX and all(x!=y for x,y in zip(oldS,m.S))
  check('perfil exacto y economia ratificada; credenciales distintas CP21',profile=PH)
  assert command([f,'verify-genesis'],input=json.dumps(proof),check=True).stdout.strip()=='VALID'
  for idx,field in [(0,'pq_sig'),(1,'classical_sig')]:
   bad=copy.deepcopy(proof);v=bad['proofs'][idx][field];bad['proofs'][idx][field]=('0' if v[0]!='0' else '1')+v[1:]
   assert command([f,'verify-genesis'],input=json.dumps(bad)).returncode!=0
  bad=copy.deepcopy(proof);bad['profile']='00'*32
  assert command([f,'verify-genesis'],input=json.dumps(bad)).returncode!=0
  check('tres pruebas de posesion hibrida; alteraciones y perfil ajeno rechazados')
  with __import__('contextlib').nullcontext(tempfile.mkdtemp(prefix='epb22-private-')) as tmp:
   d=pathlib.Path(tmp)
   a=m.Node(d,'A');b=m.Node(d,'B');ns.extend([a,b]);a.start();b.start()
   assert a.tip()==b.tip()==G!=oldgen
   assert a.state()==b.state()==m.INITIAL
   h=a.call('getblockheader',G);assert h['bits']=='207fffff' and h['merkleroot']==gp['merkle'] and h['time']==gp['time']
   assert a.call('getblock',G,2)['tx'][0]['vout'][0]['value']==0
   assert (a.dir/profile['network_parameters']['datadir']).is_dir()
   check('génesis nativo dos nodos, raiz, estado, directorio, sin emision',genesis=G,merkle=h['merkleroot'])
   address=encode_segwit_address('epbtest',2,list(m.S[0][2:]))
   wrong=encode_segwit_address('epb21lab',2,list(m.S[0][2:]))
   assert a.call('validateaddress',address)['isvalid'] and not a.call('validateaddress',wrong)['isvalid']
   check('prefijo bech32m separado',hrp='epbtest')
   # Foreign chain formed by actual CP21 executable. No connection to public network.
   m.BIN=R/'.build/phase4b3b/bin';m.BIN=m.BIN if m.BIN.is_dir() else R/'artifacts/cp21-private-regtest-linux-x86_64';old=m.Node(d,'OLD');ns.append(old);old.start();assert old.tip()==oldgen
   foreign=old.mine(1)[0];raw=old.call('getblock',foreign,0,raw=True)
   result=a.call('submitblock',raw,raw=True)
   assert result and a.tip()==G,(result,a.tip())
   check('bloque de la cadena CP21 no conecta a CP22',response=result)
   old.stop();m.BIN=B
   # Probe forbidden overrides independently, in isolated fresh datadirs.
   for i,opt in enumerate(('-testactivationheight=bip34@100','-vbparams=testdummy:0:9999999999','-test=bip94','-fastprune=1')):
    n=m.Node(d,'OVERRIDE'+str(i));ns.append(n);assert not n.start((opt,),expect_fail=True)
    assert 'candidate consensus profile cannot be overridden' in (E/f'{n.name}-1.log').read_text()
   check('cuatro opciones locales de consenso prohibidas')
   # Pinned test-only hybrid bridge; private credentials remain temporary.
   t=B/'epb-tunnel-lab'
   for name in ('a','b'):
    r=command([t,'keygen',d/(name+'.key')],check=True);(d/(name+'.json')).write_text(r.stdout)
   remote,front=m.freeport(),m.freeport()
   for g,p,e in [(oldgen,PH,'1'),(G,'00'*32,'1'),(G,PH,'2')]:
    r=command([t,'accept-loop',d/'a.key',d/'b.json',g,p,e,remote,a.p2p])
    assert r.returncode!=0 and 'incompatible protocol version, network or policy' in r.stderr.lower(),r.stderr
   check('transporte rechaza génesis, perfil y época ajenos antes de escuchar')
   for label,args in [('responder',['accept-loop',d/'a.key',d/'b.json',G,PH,'1',remote,a.p2p]),('initiator',['connect-loop',d/'b.key',d/'a.json',G,PH,'1',front,remote])]:
    log=(E/f'tunnel-{label}.log').open('w');fs.append(log)
    proc=subprocess.Popen([str(t),*[str(x) for x in args]],stdout=log,stderr=subprocess.STDOUT);ps.append(proc)
    m.wait(lambda:'bridge ready' in (E/f'tunnel-{label}.log').read_text(),limit=10)
   a.call('setmocktime',gp['time']+600);b.call('setmocktime',gp['time']+600)
   b.call('addnode',f'127.0.0.1:{front}','add')
   m.wait(lambda:a.call('getconnectioncount')==b.call('getconnectioncount')==1,limit=25)
   check('dos nodos conectados únicamente mediante el puente de laboratorio')
   # First real issuance; use mock time for a short retarget period, no claim about real timing.
   a.call('setmocktime',gp['time']+600);first=a.mine(1)[0]
   assert a.coin(first,m.S[0])['amount']==m.rwd(1)[1]
   assert a.coin(first,m.S[1])['amount']==m.rwd(1)[2]
   assert a.state()==m.INITIAL
   m.wait(lambda:b.tip()==first,limit=25)
   check('primer bloque propagado; asignación y pagos exactos',creator_polym=m.rwd(1)[1],custodian_polym=m.rwd(1)[2])
   # A valid hybrid custody designation with the NEW profile bound into its signature.
   action=f'action {a.tip()} {a.height()} {a.state().hex()} designate 3 4'
   lines=command([f],input=action+'\n',check=True).stdout.splitlines()
   ar=json.loads(lines[1]);assert 'error' not in ar,ar
   state=bytes.fromhex(ar['state']);act=bytes.fromhex(ar['action'])
   q=a.block(after=state,action=act);a.accept(q)
   m.wait(lambda:b.tip()==q.hash_hex,limit=25)
   assert a.state()==b.state()==state
   check('designación híbrida vinculada al nuevo perfil validada por ambos nodos')
   a.call('setmocktime',gp['time']+1200);b.call('setmocktime',gp['time']+1200)
   a.mine(98);assert a.height()==100
   coin=a.coin(first,m.S[0])
   req={'genesis':bytes.fromhex(G),'height':101,'version':2,'lock':0,'selected':0,'inputs':[(bytes.fromhex(coin['txid']),coin['vout'],0xffffffff,coin['amount'],coin['height'],coin['script'])],'outputs':[(coin['amount']-10000,m.S[0])],'witness':[b'']*4}
   w=json.loads(command([f],input='spend '+m.wire.pack(req).hex()+'\n',check=True).stdout.splitlines()[1])['witness']
   raw=m.wire.bitcoin_tx(req,witness=[bytes.fromhex(x) for x in w]).hex()
   assert a.call('testmempoolaccept',json.dumps([raw]))[0]['allowed']
   a.call('sendrawtransaction',raw,raw=True);a.mine(1);assert a.utxo(coin) is None
   check('gasto híbrido real de asignación madura con el nuevo génesis',height=101)
   # Run actual retarget in native C++ rather than a simulated algorithm.
   for start in range(101,2015,100):
    a.call('setmocktime',gp['time']+1200+start*4);b.call('setmocktime',gp['time']+1200+start*4)
    a.mine(min(100,2015-start))
    if (start-101)%500==0:print(f'height {a.height()}',flush=True)
   assert a.height()==2015
   prev=a.call('getblockheader',a.tip());firstbits=prev['bits'];assert firstbits=='207fffff'
   observed=prev['time']-gp['time'];clamped=max(302400,min(4838400,observed))
   expectation=encode(min(decode(firstbits)*clamped//1209600,int(profile['consensus']['pow_limit'],16)))
   m.wait(lambda:b.height()==2015,limit=120)
   a.call('setmocktime',gp['time']+10000);b.call('setmocktime',gp['time']+10000);new=a.mine(1)[0];got=a.call('getblockheader',new)['bits']
   assert got==expectation and decode(got)<decode(firstbits),(got,expectation)
   check('retarget nativo altura 2016 cotejado con cálculo independiente',observed_seconds=observed,clamp_seconds=clamped,bits_before=firstbits,bits_after=got)
   a.call('setmocktime',gp['time']+16000);b.call('setmocktime',gp['time']+16000);nextblock=a.mine(1)[0]
   assert a.call('getblockheader',nextblock)['bits']==got
   check('sin excepción de dificultad mínima al aumentar el tiempo',height=2017,bits=got)
   # A large mocktime leap may make the existing session stale. Establish
   # a fresh authenticated connection on the SAME tunnel, never direct P2P.
   time.sleep(1)
   if b.tip()!=nextblock:
    if b.call('getconnectioncount'):
     b.call('disconnectnode',f'127.0.0.1:{front}',fail=True)
     m.wait(lambda:b.call('getconnectioncount')==0,limit=10)
    b.call('addnode',f'127.0.0.1:{front}','onetry')
    m.wait(lambda:b.tip()==nextblock,limit=60)
   assert a.state()==b.state()==state and a.height()==b.height()==2017
   aa=a.call('gettxoutsetinfo');bb=b.call('gettxoutsetinfo');assert aa['hash_serialized_3']==bb['hash_serialized_3'] and aa['txouts']==bb['txouts']
   check('sincronización 2017 y estado monetario coincidente',height=2017,tip=nextblock)
   b.stop();b.start();assert b.tip()==nextblock and b.state()==state
   check('persistencia de la identidad y estado tras reinicio')
 finally:
  for n in reversed(ns):n.stop()
  for p in ps:
   if p.poll() is None:p.terminate()
   try:p.wait(timeout=5)
   except subprocess.TimeoutExpired:p.kill();p.wait()
  for f in fs:f.close()
  if 'd' in locals():shutil.rmtree(d,ignore_errors=True)
  (E/'results.json').write_text(json.dumps(m.rows,indent=2)+'\n')
if __name__=='__main__':main()
