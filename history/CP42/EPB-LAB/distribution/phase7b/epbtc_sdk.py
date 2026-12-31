"""Reference SDK v0.1, EPBTC rehearsal only; no production value/custody.
Integer Polym, confirmed single-identity inputs, explicit destination/fee.
The Rust signer is a separate binary; no secrets in RPC or command arguments.
"""
import decimal,hashlib,json,os,pathlib,re,struct,subprocess,tempfile
from segwit_addr import encode_segwit_address,decode_segwit_address
GEN='4151cf472324d641ce1b33e1ceb727384dbc839f7c53d62f5d20b612d7f47bb4'
PROFILE='05b4e77242089d448573a272a9651e7dfb9030fe6067292933fd3b1da27c5fa3'
NETWORK='epbtc-candidate';HRP='epbrehearsal'
MAX=2100000000000000;MIN=1000;MAX_FEE=100000000;SEQ=0xffffffff
SUITES={1:('ml-dsa-65',1952,3309),2:('slh-dsa-shake-128f',32,17088),3:('ml-dsa-87',2592,4627)}
ROOT=pathlib.Path(__file__).resolve().parents[1]
SIGNER=ROOT/'wallet/bin/epb-wallet-rehearsal'
def need(ok,msg):
    if not ok:raise ValueError(msg)
def integer(v,lo=0,hi=MAX):
    need(type(v) is int and lo<=v<=hi,'integer out of range');return v
def polym(v):
    d=decimal.Decimal(str(v))*100000000
    need(d.is_finite() and d==d.to_integral_value(),'invalid amount');return integer(int(d))
def hx(v,n):return isinstance(v,str) and len(v)==n*2 and re.fullmatch('[0-9a-f]+',v) is not None
def script_valid(v):
    return isinstance(v,bytes) and len(v)==35 and v[:2]==b'\x52\x21' and v[2] in SUITES
def address(script):
    need(script_valid(script),'unsupported protected script')
    a=encode_segwit_address(HRP,2,list(script[2:]));need(bool(a),'address encoding');return a
def decode_address(a):
    need(isinstance(a,str) and a==a.lower() and len(a)<=90,'canonical rehearsal address required')
    v,b=decode_segwit_address(HRP,a)
    need(v==2 and b is not None and len(b)==33,'not an EPBTC protected rehearsal address')
    s=b'\x52\x21'+bytes(b);need(script_valid(s) and address(s)==a,'invalid suite or encoding');return s
def digest(domain,parts):
    # Same length framing as epb-sidecar::digest (verified via Rust public keys).
    h=hashlib.sha256()
    h.update(struct.pack('>Q',len(domain)));h.update(domain)
    for p in parts:h.update(struct.pack('>Q',len(p)));h.update(p)
    return h.digest()
def public_script(doc):
    role=doc.get('format')=='epbtc-role-public-v1'
    if role:need(doc.get('role') in (1,2) and doc.get('suite')==3,'only economic role wallets')
    else:need(doc.get('format')=='epbtc-wallet-public-v1' and doc.get('genesis')==GEN and doc.get('profile')==PROFILE,'wrong wallet identity')
    s=doc.get('reward_script' if role else 'script');suite=doc.get('suite')
    need(suite in SUITES and hx(s,35) and hx(doc.get('classical_public'),32) and hx(doc.get('pq_public'),SUITES[suite][1]),'bad public wallet')
    script=bytes.fromhex(s)
    need(script_valid(script) and script[2]==suite,'script suite mismatch')
    # Public script is compared against key commitment by Rust on unlock;
    # independently derive it here too from the published key material.
    algo,pk,sig=SUITES[suite]
    policy=digest(b'EPB/phase3/suite/v1',[bytes([suite]),b'ed25519',algo.encode(),u32(32),u32(64),u32(pk),u32(sig)])
    ident=digest(b'EPB/phase3/identity/v1',[policy,bytes.fromhex(doc['classical_public']),bytes.fromhex(doc['pq_public'])])
    need(script==b'\x52\x21'+bytes([suite])+ident,'key/script commitment mismatch')
    return script
def u32(n):return struct.pack('>I',n)
def blob(b):return u32(len(b))+b
def compact(n):
    if n<253:return bytes([n])
    if n<=65535:return b'\xfd'+struct.pack('<H',n)
    if n<=0xffffffff:return b'\xfe'+struct.pack('<I',n)
    return b'\xff'+struct.pack('<Q',n)
def vb(b):return compact(len(b))+b
def validate_plan(plan):
    need(set(plan)=={'genesis','profile','height','source','destination','amount_polym','fee_polym','change_polym','inputs','outputs'},'unexpected plan fields')
    need(plan['genesis']==GEN and plan['profile']==PROFILE,'wrong chain')
    integer(plan['height'],1,0x7fffffff);source=decode_address(plan['source']);dest=decode_address(plan['destination'])
    amount=integer(plan['amount_polym'],MIN);fee=integer(plan['fee_polym'],1,MAX_FEE);change=integer(plan['change_polym'])
    need(change==0 or change>=MIN,'dust change not allowed')
    need(isinstance(plan['inputs'],list) and 1<=len(plan['inputs'])<=16,'input count')
    seen=set();s=0
    for i in plan['inputs']:
        need(set(i)=={'txid','vout','amount_polym','created','script','coinbase'},'bad input')
        need(hx(i['txid'],32) and i['script']==source.hex() and type(i['coinbase']) is bool,'wrong input ownership')
        key=(i['txid'],integer(i['vout'],0,0xffffffff));need(key not in seen,'duplicate input');seen.add(key)
        s+=integer(i['amount_polym'],1);integer(i['created'],1,plan['height']-1)
        need(not i['coinbase'] or plan['height']-i['created']>=100,'immature coinbase')
    need(s<=MAX and s==amount+fee+change,'amount conservation')
    outputs=[{'amount_polym':amount,'script':dest.hex()}]+([{'amount_polym':change,'script':source.hex()}] if change else [])
    need(plan['outputs']==outputs,'output mismatch')
    return plan
def plan_from_coins(doc,coins,dest,amount,fee,height):
    source=public_script(doc);to=decode_address(dest);integer(amount,MIN);integer(fee,1,MAX_FEE);integer(height,1,0x7fffffff)
    picks=[];s=0
    for i in sorted(coins,key=lambda x:(-x['amount_polym'],x['txid'],x['vout'])):
        if i['script']!=source.hex() or i['created']>=height or i['coinbase'] and height-i['created']<100:continue
        picks.append(dict(i));s+=i['amount_polym']
        if s>=amount+fee and (s==amount+fee or s-amount-fee>=MIN):break
        if len(picks)>=16:break
    need(s>=amount+fee,'insufficient confirmed, mature funds')
    change=s-amount-fee
    out=[{'amount_polym':amount,'script':to.hex()}]+([{'amount_polym':change,'script':source.hex()}] if change else [])
    return validate_plan({'genesis':GEN,'profile':PROFILE,'height':height,'source':address(source),'destination':dest,'amount_polym':amount,'fee_polym':fee,'change_polym':change,'inputs':picks,'outputs':out})
def request(plan,selected,witness=()):
    validate_plan(plan);integer(selected,0,len(plan['inputs'])-1)
    w=list(witness) if witness else [b'']*4;need(len(w)==4,'bad witness')
    return (b'EPB3\x01'+bytes.fromhex(GEN)+u32(plan['height'])+struct.pack('>i',2)+u32(0)+u32(selected)+u32(len(plan['inputs']))+
      b''.join(bytes.fromhex(i['txid'])+u32(i['vout'])+u32(SEQ)+struct.pack('>q',i['amount_polym'])+u32(i['created'])+blob(bytes.fromhex(i['script'])) for i in plan['inputs'])+
      u32(len(plan['outputs']))+b''.join(struct.pack('>q',o['amount_polym'])+blob(bytes.fromhex(o['script'])) for o in plan['outputs'])+b''.join(blob(x) for x in w))
def serialize(plan,witnesses=None):
    validate_plan(plan)
    inp=compact(len(plan['inputs']))+b''.join(bytes.fromhex(i['txid'])[::-1]+struct.pack('<I',i['vout'])+b'\x00'+struct.pack('<I',SEQ) for i in plan['inputs'])
    out=compact(len(plan['outputs']))+b''.join(struct.pack('<q',o['amount_polym'])+vb(bytes.fromhex(o['script'])) for o in plan['outputs'])
    if witnesses is None:return struct.pack('<i',2)+inp+out+struct.pack('<I',0)
    suite=decode_address(plan['source'])[2];pk,sig=SUITES[suite][1:]
    need(len(witnesses)==len(plan['inputs']),'witness count')
    for w in witnesses:need(len(w)==4 and [len(x) for x in w]==[32,pk,64,sig],'witness shape')
    return struct.pack('<i',2)+b'\x00\x01'+inp+out+b''.join(compact(4)+b''.join(vb(x) for x in w) for w in witnesses)+struct.pack('<I',0)
def txid(plan):
    return hashlib.sha256(hashlib.sha256(serialize(plan)).digest()).digest()[::-1].hex()
def sign_plan(plan,sign_callback):
    """Callback receives one canonical request at a time; returns four witness bytes.
    No key material crosses the SDK interface. The callback must enforce user authorization."""
    validate_plan(plan)
    witnesses=[sign_callback(request(plan,i)) for i in range(len(plan['inputs']))]
    raw=serialize(plan,witnesses)
    base=len(serialize(plan));total_bytes=len(raw);vsize=(3*base+total_bytes+3)//4
    return {'txid':txid(plan),'raw':raw.hex(),'vsize':vsize,'fee_polym':plan['fee_polym']}
class Node:
    """Local operator-owned CP34/35 rehearsal node. No arbitrary RPC, no remote secrets."""
    ALLOWED={'getblockchaininfo','getblockhash','getblock','scantxoutset','gettxout','getdescriptorinfo','testmempoolaccept','sendrawtransaction','generatetodescriptor'}
    def __init__(self,path,root=ROOT):
        self.node=pathlib.Path(path).expanduser().resolve();self.root=pathlib.Path(root)
        cfg=json.loads((self.node/'node.json').read_text());self.port=integer(cfg['rpc_port'],1024,65535)
        need(not (self.node/'empty.conf').read_bytes(),'node configuration mismatch')
        self.check()
    def raw(self,method,*args,timeout=45):
        need(method in self.ALLOWED,'RPC method forbidden')
        q=subprocess.run([str(self.root/'node/bin/bitcoin-cli'),'-chain='+NETWORK,'-conf='+str(self.node/'empty.conf'),'-datadir='+str(self.node/'data'),'-rpcconnect=127.0.0.1','-rpcport='+str(self.port),'-rpcclienttimeout=30','-stdin',method],input=''.join(str(x)+'\n' for x in args),capture_output=True,text=True,timeout=timeout)
        if q.returncode:raise RuntimeError('local Core RPC rejected: '+method)
        return q.stdout.strip()
    def call(self,method,*args,timeout=45):
        raw=self.raw(method,*args,timeout=timeout);return json.loads(raw,parse_float=decimal.Decimal) if raw else None
    def check(self):
        inf=self.call('getblockchaininfo')
        need(inf['chain']==NETWORK and self.raw('getblockhash',0)==GEN,'wrong chain')
        return inf
    def coins(self,doc):
        src=public_script(doc);before=self.check()
        r=self.call('scantxoutset','start',json.dumps(['raw('+src.hex()+')']),timeout=120)
        need(r['success'] and r['bestblock']==before['bestblockhash'],'UTXO scan changed tip; retry')
        coins=[]
        for x in r['unspents']:
            out=self.call('gettxout',x['txid'],x['vout'],'true')
            if out is None:continue
            need(out['bestblock']==r['bestblock'] and out['scriptPubKey']['hex']==src.hex() and x['scriptPubKey']==src.hex() and polym(out['value'])==polym(x['amount']),'UTXO changed')
            h=integer(x['height'],1,before['blocks']);need(out['confirmations']==before['blocks']-h+1,'UTXO height changed')
            coins.append({'txid':x['txid'],'vout':x['vout'],'amount_polym':polym(out['value']),'created':h,'script':src.hex(),'coinbase':bool(out['coinbase'])})
        need(self.check()['bestblockhash']==r['bestblock'],'chain changed; retry')
        return before['blocks']+1,coins
    def balance(self,doc):
        h,c=self.coins(doc)
        return {'address':address(public_script(doc)),'snapshot_next_height':h,'confirmed_unspent_polym':sum(x['amount_polym'] for x in c),'spendable_polym':sum(x['amount_polym'] for x in c if not x['coinbase'] or h-x['created']>=100),'coins':c}
    def plan(self,doc,dest,amount,fee):
        h,c=self.coins(doc);return plan_from_coins(doc,c,dest,amount,fee,h)
    def recheck(self,plan):
        validate_plan(plan);info=self.check();need(info['blocks']+1==plan['height'],'height changed; create fresh plan')
        for i in plan['inputs']:
            o=self.call('gettxout',i['txid'],i['vout'],'true')
            need(o is not None and o['bestblock']==info['bestblockhash'] and polym(o['value'])==i['amount_polym'] and o['scriptPubKey']['hex']==i['script'] and o['coinbase']==i['coinbase'] and o['confirmations']==plan['height']-i['created'],'coin spent or changed')
        need(self.check()['bestblockhash']==info['bestblockhash'],'chain changed')
    def test(self,plan,signed):
        self.recheck(plan);need(signed['txid']==txid(plan) and signed['fee_polym']==plan['fee_polym'],'signed result mismatch')
        r=self.call('testmempoolaccept',json.dumps([signed['raw']]))[0]
        need(r.get('allowed') is True and r['txid']==signed['txid'] and polym(r['fees']['base'])==plan['fee_polym'],'Core rejected transaction or fee mismatch')
        return r
    def broadcast(self,plan,signed,*,approved=False):
        need(approved is True,'explicit broadcast approval required');self.test(plan,signed)
        # Core checks again at acceptance. RPC max default fee rate still applies.
        t=self.raw('sendrawtransaction',signed['raw']);need(t==signed['txid'],'txid mismatch');return t
    def mine(self,dest,count):
        # REHEARSAL only, dedicated protected reward destination.
        self.check();script=decode_address(dest);integer(count,1,150)
        desc=self.call('getdescriptorinfo','raw('+script.hex()+')')['descriptor']
        return self.call('generatetodescriptor',count,desc,timeout=120)
