#!/usr/bin/env python3
"""CP44: local candidate tools. Real SHA256d work, no automatic public exposure."""
import argparse, contextlib, decimal, fcntl, hashlib, importlib.util, json, os, pathlib, secrets, struct, subprocess, sys, time
ROOT=pathlib.Path(__file__).resolve().parent
GEN='00000000d2cdbb180eaa2dacdf93f769665ad42c17f95dab995c72e07405cdea'
PROFILE='0364042391f42071b82e4aab02bdba5c8a0ce943031f0d3d02d705b6680d8347'
CHECKPOINT='00000000f6a0630bb8887a465c19f71dbb0d0d86cf9c535cb7c48d113ee70173'
def require(b,m):
    if not b:raise ValueError(m)
def h256(b):return hashlib.sha256(hashlib.sha256(b).digest()).digest()
def cv(n):
    require(type(n) is int and 0<=n<=0xffffffff,'CompactSize')
    return bytes([n]) if n<253 else b'\xfd'+struct.pack('<H',n) if n<=65535 else b'\xfe'+struct.pack('<I',n)
def vb(b):return cv(len(b))+b
def height_push(h):
    require(1<=h<2**31,'height')
    if h<=16:return bytes([0x50+h])
    b=h.to_bytes((h.bit_length()+7)//8,'little')
    if b[-1]&128:b+=b'\0'
    return vb(b)
def merkle(xs):
    require(bool(xs) and all(len(x)==32 for x in xs),'Merkle leaves')
    while len(xs)>1:
        if len(xs)%2:xs=xs+[xs[-1]]
        xs=[h256(xs[i]+xs[i+1]) for i in range(0,len(xs),2)]
    return xs[0]
def target(bits):
    n=int(bits,16) if isinstance(bits,str) else bits
    e=n>>24;m=n&0x7fffff
    require(not n&0x800000 and m>0,'compact target')
    v=m<<(8*(e-3)) if e>=3 else m>>(8*(3-e))
    require(0<v<2**256,'target overflow')
    return v
def payout(h):
    nominal=0 if h//210000>=64 else 5_000_000_000>>(h//210000)
    ordinary=nominal-(5_000_000 if h<=210000 else 0)
    c=ordinary//100 if h<262801 else 0
    u=ordinary//100 if h<420481 else 0
    return c+(1_050_000_000_000 if h==1 else 0),u,ordinary-c-u
def make_block(t,scripts,extra,verify_payout=True):
    h=t['height'];c,u,m=payout(h)
    fees=sum(x['fee'] for x in t['transactions'])
    if verify_payout:
        required=t['epblab_required_outputs']
        want={scripts[k].hex():v for k,v in [('creator',c),('custodian',u)] if v}
        require(len(required)==len(want) and {x['scriptPubKey']:x['value'] for x in required}==want,'reparto fijo incorrecto')
        require(t['coinbasevalue']==m+fees,'recompensa del minero incorrecta')
    else: # only used by the independent baseline test, not CLI
        c=u=0;m=t['coinbasevalue']-fees
    txs=t['transactions']
    txids=[bytes.fromhex(x['txid'])[::-1] for x in txs]
    wtxids=[bytes.fromhex(x['hash'])[::-1] for x in txs]
    txdata=[bytes.fromhex(x['data']) for x in txs]
    require(all(h256(raw)==wid for raw,wid in zip(txdata,wtxids)),'wtxid inconsistent')
    commitment=bytes.fromhex('6a24aa21a9ed')+h256(merkle([bytes(32)]+wtxids)+bytes(32))
    require(commitment.hex()==t['default_witness_commitment'],'compromiso witness incorrecto')
    sign=height_push(h)+vb(extra);require(2<=len(sign)<=100,'coinbase script')
    inp=b'\x01'+bytes(32)+b'\xff'*4+vb(sign)+struct.pack('<I',0xfffffffe)
    outs=[(m+fees,scripts['miner'])]+[(v,scripts[k]) for k,v in [('creator',c),('custodian',u)] if v]+[(0,commitment)]
    out=cv(len(outs))+b''.join(struct.pack('<q',a)+vb(s) for a,s in outs)
    v=struct.pack('<i',2);lt=struct.pack('<I',h-1)
    stripped=v+inp+out+lt
    coinbase=v+b'\0\x01'+inp+out+b'\x01\x20'+bytes(32)+lt
    bits=int(t['bits'],16);goal=target(bits)
    require(goal==int(t['target'],16) and t['noncerange']=='00000000ffffffff','target inconsistent')
    prefix=struct.pack('<I',t['version']&0xffffffff)+bytes.fromhex(t['previousblockhash'])[::-1]+merkle([h256(stripped)]+txids)+struct.pack('<II',t['curtime'],bits)
    return prefix,cv(len(txs)+1)+coinbase+b''.join(txdata),goal
def run_nonce(prefix,goal,start,count,threads,miner=None):
    miner=miner or ROOT/'miner-bin/epb-genesis-mine'
    r=subprocess.run([str(miner),prefix.hex(),f'{goal:064x}',str(start),str(count),str(threads)],check=True,capture_output=True,text=True).stdout.strip()
    if r=='NONE':return None
    n=int(r);require(start<=n<start+count and int.from_bytes(h256(prefix+struct.pack('<I',n)),'little')<=goal,'nonce incorrecto')
    return n
def node_module():
    sp=importlib.util.spec_from_file_location('epb_node',ROOT/'node/epb-node.py');m=importlib.util.module_from_spec(sp);sp.loader.exec_module(m);m.verify();return m
class RPC:
    def __init__(self,p):
        self.N=node_module();self.p=self.N.path(p)
        require(self.p.resolve()==self.p and self.p!=ROOT and ROOT not in self.p.parents and self.p not in ROOT.parents,'directorio del nodo externo a instalación requerido')
        self.d=self.N.config(self.p)
        require(not (self.p/'empty.conf').read_bytes(),'config no vacía')
        require(self.raw('getblockhash',0)==GEN and self.call('getblockchaininfo')['chain']=='epbtc-candidate','red incorrecta')
    def raw(self,m,*args):
        c=[ROOT/'node/bin/bitcoin-cli','-chain=epbtc-candidate','-conf='+str(self.p/'empty.conf'),'-datadir='+str(self.p/'data'),'-rpcconnect=127.0.0.1','-rpcport='+str(self.d['rpc_port']),'-rpcclienttimeout=120','-stdin',m]
        r=subprocess.run(c,input=''.join(str(x)+'\n' for x in args),text=True,capture_output=True,timeout=150)
        if r.returncode:raise RuntimeError('RPC '+m+': '+r.stderr.strip()[:300])
        return r.stdout.strip()
    def call(self,m,*a):
        x=self.raw(m,*a);return json.loads(x,parse_float=decimal.Decimal) if x else None
    def info(self):return self.call('getblockchaininfo')
def mine(a,r):
    require(a.confirm_mining,'requiere --confirm-mining')
    sys.path.insert(0,str(ROOT/'wallet'));import epbtc_sdk as S
    roles=json.loads((ROOT/'node/public/reward-addresses.json').read_text())['reward_addresses']
    scripts={'creator':bytes.fromhex(roles['01']['script_pubkey']),'custodian':bytes.fromhex(roles['02']['script_pubkey']),'miner':S.decode_address(a.address)}
    require(len(set(scripts.values()))==3,'dirección minera debe ser distinta')
    initial=r.info()['blocks'];end=a.to_height if a.to_height is not None else initial+a.blocks
    require(initial<end<=initial+10000,'altura destino inválida')
    fd=os.open(r.p/'mine.lock',os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
    try:
        fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        while True:
            inf=r.info();h=inf['blocks']+1
            if h>end:break
            t=r.call('getblocktemplate',json.dumps({'rules':['segwit','taproot']}))
            if t['height']!=h or t['previousblockhash']!=inf['bestblockhash']:continue
            prefix,body,goal=make_block(t,scripts,secrets.token_bytes(8))
            proposal=r.call('getblocktemplate',json.dumps({'mode':'proposal','data':(prefix+bytes(4)+body).hex()}))
            if r.info()['bestblockhash']!=t['previousblockhash']:continue
            require(proposal is None,'propuesta rechazada: '+str(proposal))
            print(f'Bloque {h}, {len(t["transactions"])} transacciones, minería real con {a.threads} hilos',flush=True)
            for start in range(0,2**32,50_000_000):
                if r.info()['bestblockhash']!=t['previousblockhash']:break
                n=run_nonce(prefix,goal,start,min(50_000_000,2**32-start),a.threads)
                if n is None:continue
                if r.info()['bestblockhash']!=t['previousblockhash']:break
                header=prefix+struct.pack('<I',n);bh=h256(header)[::-1].hex()
                reply=r.raw('submitblock',(header+body).hex())
                if reply not in ('','null','duplicate'):
                    if r.info()['bestblockhash']!=t['previousblockhash']:break
                    raise ValueError('bloque rechazado: '+reply)
                info=r.info()
                if info['blocks']>=h and r.raw('getblockhash',h)==bh:
                    print('BLOQUE ACEPTADO:',h,bh,flush=True)
                else:print('Bloque no activo; actualizando plantilla.',flush=True)
                break
    finally:os.close(fd)
def export_chain(r,out):
    info=r.info();height=info['blocks'];require(height>=100,'altura inferior a 100')
    require(r.raw('getblockhash',100)==CHECKPOINT,'la cadena no conserva el bloque 100 verificado')
    # JSON Lines, public blocks only. Exclusive temp; no private data, no wallet reads.
    out=out.expanduser().absolute();require(not out.exists(),'archivo ya existe')
    tmp=out.with_name(out.name+'.partial-'+secrets.token_hex(4))
    try:
        with tmp.open('x') as f:
            f.write(json.dumps({'schema':'epbtc-cp44-blocks-v1','genesis':GEN,'profile':PROFILE,'height':height,'tip':info['bestblockhash']})+'\n')
            prev=GEN
            for h in range(1,height+1):
                bh=r.raw('getblockhash',h);raw=r.raw('getblock',bh,0);b=bytes.fromhex(raw);require(len(b)>80 and h256(b[:80])[::-1].hex()==bh and b[4:36][::-1].hex()==prev and int.from_bytes(h256(b[:80]),'little')<=target(struct.unpack('<I',b[72:76])[0]),'bloque inconsistente')
                f.write(json.dumps({'height':h,'hash':bh,'block':raw},separators=(',',':'))+'\n');prev=bh
            require(prev==info['bestblockhash'] and r.info()['bestblockhash']==prev,'cadena cambió durante la exportación')
            f.flush();os.fsync(f.fileno())
        os.link(tmp,out);print('CADENA PÚBLICA EXPORTADA:',out,flush=True)
    finally:tmp.unlink(missing_ok=True)
def import_chain(r,src):
    with src.open() as f:
        hd=json.loads(f.readline());require(hd['schema']=='epbtc-cp44-blocks-v1' and hd['genesis']==GEN and hd['profile']==PROFILE and type(hd['height']) is int and hd['height']>=100,'archivo de otra red')
        prev=GEN
        for h in range(1,hd['height']+1):
            x=json.loads(f.readline());b=bytes.fromhex(x['block']);bh=h256(b[:80])[::-1].hex()
            require(x['height']==h and x['hash']==bh and b[4:36][::-1].hex()==prev and len(b)>80,'cadena exportada inconsistente')
            if h==100:require(bh==CHECKPOINT,'bloque 100 distinto')
            if r.info()['blocks']>=h:require(r.raw('getblockhash',h)==bh,'cadena existente distinta')
            else:
                ans=r.raw('submitblock',x['block']);require(ans in ('','null','duplicate') and r.raw('getblockhash',h)==bh,'bloque rechazado: '+ans)
            prev=bh
        require(not f.read().strip() and prev==hd['tip'] and r.raw('getblockhash',hd['height'])==prev,'fin de exportación incorrecto')
    print('CADENA VERIFICADA POR CORE:',hd['height'],prev,flush=True)
def main():
    os.umask(0o077)
    p=argparse.ArgumentParser();s=p.add_subparsers(dest='cmd',required=True)
    m=s.add_parser('mine');m.add_argument('node');m.add_argument('--address',required=True);g=m.add_mutually_exclusive_group(required=True);g.add_argument('--blocks',type=int);g.add_argument('--to-height',type=int);m.add_argument('--threads',type=int,choices=range(1,33),default=8);m.add_argument('--confirm-mining',action='store_true')
    for k in ('export-chain','import-chain'):
        q=s.add_parser(k);q.add_argument('node');q.add_argument('file',type=pathlib.Path)
    a=p.parse_args();r=RPC(a.node)
    if a.cmd=='mine':mine(a,r)
    elif a.cmd=='export-chain':export_chain(r,a.file)
    else:import_chain(r,a.file)
if __name__=='__main__':
    try:main()
    except (Exception,KeyboardInterrupt) as e:print('CP44:',e,file=sys.stderr);sys.exit(1)
