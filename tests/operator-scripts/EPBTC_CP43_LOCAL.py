#!/usr/bin/env python3
"""CP43: nodo local aislado, custodia local y minería SHA256d usando el candidato CP42 ya compilado.
No altera el runtime CP42, el génesis, las credenciales originales ni el consenso.
"""
import argparse, contextlib, datetime, decimal, fcntl, getpass, hashlib, importlib.util, json, os, pathlib, re, secrets, shutil, signal, stat, struct, subprocess, sys, time
sys.dont_write_bytecode=True
os.umask(0o077)
HOME=pathlib.Path.home()
GEN='00000000d2cdbb180eaa2dacdf93f769665ad42c17f95dab995c72e07405cdea'
PROFILE='0364042391f42071b82e4aab02bdba5c8a0ce943031f0d3d02d705b6680d8347'
WORK=HOME/'EPBTC_LOCAL_CP43'
KIT=HOME/'epbtc-cp42-kit'/'EPB-LAB'/'distribution'/'phase5b'
SOURCE=HOME/'EPBTC_CP41_CREDENCIALES'
BACKUP=HOME/'EPBTC_CP41_RESPALDO'
MBACKUP=HOME/'EPBTC_CP43_MINERO_RESPALDO'
ROLES={'creator':'01','custodian':'02','miner':None}

def need(ok,msg):
    if not ok: raise RuntimeError(msg)
def sha(x):return hashlib.sha256(x).digest()
def h256(x):return sha(sha(x))
def load(p):return json.loads(p.read_bytes())
def safe_path(p):
    p=pathlib.Path(p).expanduser().absolute();need(p==p.resolve(),'Ruta con enlace simbólico no permitida');return p
def private(p,directory=False):
    p=safe_path(p);s=p.lstat();need((stat.S_ISDIR(s.st_mode) if directory else stat.S_ISREG(s.st_mode)) and s.st_uid==os.getuid() and not s.st_mode&0o077,'Ruta no privada: '+p.name);return p
def disjoint(a,b):need(a!=b and a not in b.parents and b not in a.parents,'Las rutas privadas deben estar separadas.')
def put(p,data):
    with p.open('xb') as f:f.write(data);f.flush();os.fsync(f.fileno())
def put_json(p,d):put(p,(json.dumps(d,sort_keys=True,indent=2)+'\n').encode())
def command(args,**kw):return subprocess.run(list(map(str,args)),check=True,**kw)
def mark(r,n,**x):
    r['checks'].append({'check':n,'status':'PASS',**x});print('PASS:',n,flush=True)
def report(op):return {'schema':'epbtc-cp43-local-v1','operation':op,'status':'FAIL','genesis':GEN,'profile':PROFILE,'public_launch':False,'checks':[]}
def export_report(r):
    out=HOME/('EPBTC_CP43_'+r['operation'].upper()+'_'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S')+'-'+secrets.token_hex(3)+'.json');put_json(out,r)
    print('ENVÍA ÚNICAMENTE EL INFORME:',out,flush=True)
def read_secret(msg,confirm=False):
    need(sys.stdin.isatty(),'Se requiere una terminal local interactiva.')
    p=getpass.getpass(msg);need(16<=len(p.encode())<=1024 and not any(c in p for c in '\r\n'),'Contraseña de 16–1024 bytes, sin saltos de línea.')
    if confirm:need(p==getpass.getpass('Repite la contraseña del minero: '),'Las contraseñas no coinciden.')
    return p

def runtime_auto():
    choices=[]
    for p in HOME.glob('epb42-build-*/runtime-candidate'):
        try:
            x=load(p/'node/public/genesis.json')
            if x['genesis']==GEN and x['profile']==PROFILE:choices.append(p)
        except (OSError,ValueError,KeyError):pass
    need(len(choices)==1,'No se encontró exactamente un runtime CP42 de este génesis; usa --runtime /ruta/runtime-candidate.')
    return choices[0]

def context(runtime,kit):
    runtime=private(runtime,True);kit=safe_path(kit)
    # Verify immutable package before loading any of its Python modules / binary tools.
    command([runtime/'epbtc','verify'],timeout=120,stdout=subprocess.DEVNULL)
    command(['sha256sum','-c','--quiet','CP42_GENESIS_SHA256SUMS'],cwd=kit.parents[1],timeout=60)
    sys.path.insert(0,str(kit));import genesis as G;import prepare_credentials as P
    G.check_hashes();p,g=G.verify_directory(runtime/'node/public')
    need(g['genesis']==GEN and g['profile']==PROFILE and p['purpose']=='deployment-candidate' and p['public_launch'] is False and p['value'] is False and g['bits']=='1d00ffff','Identidad de candidato incorrecta.')
    native=command([runtime/'node/bin/epb-profile-probe'],capture_output=True,text=True,timeout=60).stdout
    n=dict(s.split('=',1) for s in native.splitlines() if '=' in s)
    for k,v in {'hash':GEN,'profile':PROFILE,'block':g['block_hex'],'merkle':g['merkle'],'bits':'1d00ffff','pow_valid':'1','mockable':'0','no_retarget':'0','reward_1':'4895100000,49950000,49950000,1050000000000','dns_seeds':'0','fixed_seeds':'0'}.items():need(n.get(k)==v,'El binario no corresponde al candidato: '+k)
    spec=importlib.util.spec_from_file_location('epb_cp43_node_runtime',runtime/'node/epb-node.py');N=importlib.util.module_from_spec(spec);spec.loader.exec_module(N);N.verify()
    sys.path.insert(0,str(runtime/'wallet'));import epbtc_sdk as S;import wallet as W
    need(S.GEN==GEN and S.PROFILE==PROFILE and S.HRP=='epb','SDK distinto del génesis.')
    return runtime,kit,G,P,N,S,W,p,g

def exact_configuration(N,node):
    d=N.config(node);need(d['peers']==[] and d['public_rehearsal'] is False and not (node/'empty.conf').read_bytes(),'Solo se admite el nodo local sin pares ni configuraciones adicionales.')
    return d

def identity(ctx,work):
    runtime,kit,G,P,N,S,W,p,g=ctx
    roles=load(runtime/'node/public/reward-addresses.json')['reward_addresses']
    result={}
    for name,r in ROLES.items():
        wallet=work/'wallets'/name;doc=W.pub(wallet);W.private(wallet/'vault.gpg');script=S.public_script(doc);a=S.address(script)
        if r:need(G.canonical(G.load(wallet/'public.json'))==G.canonical(G.load(runtime/'node/public'/('role-'+r+'.json'))) and a==roles[r]['address'] and script.hex()==roles[r]['script_pubkey'],'Dirección de rol no coincide con el génesis.')
        else:need(doc.get('role') is None and doc['suite']==3,'Se requiere la billetera independiente del minero, suite 3.')
        result[name]={'address':a,'script':script.hex()}
    need(len({v['address'] for v in result.values()})==3,'Las tres direcciones deben ser distintas.')
    return result

def miner_backup(ctx,work,dst,password=None,create=False):
    W=ctx[6];src=work/'wallets/miner';dst=safe_path(dst);disjoint(work,dst)
    if not dst.exists():
        need(create and password is not None,'Respaldo cifrado del minero ausente.')
        dst.mkdir(mode=0o700)
        for name in ('public.json','vault.gpg'):put(dst/name,(src/name).read_bytes())
    private(dst,True);need({p.name for p in dst.iterdir()}=={'public.json','vault.gpg'},'Respaldo de minero inesperado.')
    for name in ('public.json','vault.gpg'):
        private(dst/name);need((dst/name).read_bytes()==(src/name).read_bytes(),'Respaldo del minero no coincide.')
    if password is not None:W.unlock(dst,password)

def load_work(work):
    work=private(work,True);s=load(private(work/'local.json'));need(s.get('genesis')==GEN and s.get('profile')==PROFILE,'Configuración de otra red.')
    ctx=context(pathlib.Path(s['runtime']),pathlib.Path(s['kit']));N=ctx[4];node=N.path(work/'node');exact_configuration(N,node)
    ids=identity(ctx,work);miner_backup(ctx,work,pathlib.Path(s['miner_backup']))
    return ctx,work,node,ids

def setup(a,r):
    work=safe_path(a.work);runtime=safe_path(a.runtime or runtime_auto());kit=safe_path(a.kit);source=private(a.source,True);backup=private(a.backup,True);mb=safe_path(a.miner_backup)
    for x in (source,backup,mb,runtime,kit):disjoint(work,x)
    for x in (source,backup,runtime,kit):disjoint(mb,x)
    ctx=context(runtime,kit);runtime,kit,G,P,N,S,W,p,g=ctx
    mark(r,'candidate_runtime_and_native_genesis_verified')
    P.verify_source(source,P.CANDIDATE);need(P.role_files(source,P.ROLES)==P.role_files(backup,P.ROLES),'Respaldo CP41 distinto del original.')
    for role in ('01','02'):need(G.canonical(G.load(source/'public'/('role-'+role+'.json')))==G.canonical(G.load(runtime/'node/public'/('role-'+role+'.json'))),'Credencial original no corresponde al génesis.')
    mark(r,'original_creator_and_custodian_public_documents_match_genesis')
    if not work.exists():work.mkdir(mode=0o700)
    private(work,True); wallets=work/'wallets';wallets.mkdir(mode=0o700,exist_ok=True);private(wallets,True)
    state={'genesis':GEN,'profile':PROFILE,'runtime':str(runtime),'kit':str(kit),'miner_backup':str(mb)}
    if (work/'local.json').exists():need(load(private(work/'local.json'))==state,'Configuración anterior no coincide; no se sobrescribe.')
    else:put_json(work/'local.json',state)
    for name,role in (('creator','01'),('custodian','02')):
        dest=wallets/name;pub=source/'public'/('role-'+role+'.json');vault=source/'vaults'/('role-'+role+'.gpg')
        password=read_secret('Contraseña original de '+('CREADOR' if role=='01' else 'CUSTODIO')+': ')
        if dest.exists():
            W.pub(dest);need(G.canonical(G.load(dest/'public.json'))==G.canonical(G.load(pub)) and (dest/'vault.gpg').read_bytes()==vault.read_bytes(),'Billetera existente distinta; no se sobrescribe.');W.unlock(dest,password)
        else:W.import_role(dest,pub,vault,password)
        del password;mark(r,name+'_encrypted_wallet_verified')
    miner=wallets/'miner'
    need(miner.exists() or not mb.exists(),'Existe un respaldo del minero sin billetera; no se crea otra identidad.')
    if miner.exists():password=read_secret('Contraseña existente del MINERO: ');W.unlock(miner,password)
    else:password=read_secret('Elige NUEVA contraseña del MINERO (16+ caracteres): ',True);W.create(miner,3,password)
    miner_backup(ctx,work,mb,password,True);del password
    ids=identity(ctx,work);mark(r,'distinct_miner_wallet_and_encrypted_backup_reopened',addresses={k:v['address'] for k,v in ids.items()})
    node=N.path(work/'node')
    if not node.exists():N.init(node,p['network_parameters']['rpc_port'],False)
    exact_configuration(N,node)
    # A real isolated start, no block generation. Keep intact data; close the child after checks.
    mine_lock=work/'mine.lock'
    with lock(mine_lock):
        q=subprocess.Popen([sys.executable,'-B',str(pathlib.Path(__file__).resolve()),'run','--work',str(work)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,start_new_session=True)
        try:
            deadline=time.monotonic()+90
            d=exact_configuration(N,node)
            while True:
                need(q.poll() is None,'El supervisor terminó; revisa localmente node/logs.')
                try:
                    if N.rpc(node,d,'getblockhash',0)==GEN:break
                except (OSError,subprocess.SubprocessError):pass
                need(time.monotonic()<deadline,'No inició el nodo en 90 segundos.');time.sleep(.3)
            info=load_rpc(N,node,d,'getblockchaininfo');peers=load_rpc(N,node,d,'getpeerinfo')
            need(info['chain']=='epbtc-candidate' and info['blocks']==0 and info['bestblockhash']==GEN and peers==[],'No es un nodo nuevo aislado en altura 0.')
            mark(r,'native_node_started_at_real_genesis_no_peers',height=0)
            node_sdk=S.Node(node)
            for name in ROLES:
                balance=node_sdk.balance(W.pub(wallets/name));need(balance['confirmed_unspent_polym']==balance['spendable_polym']==0,'Saldo inesperado en altura 0.')
            mark(r,'all_three_wallets_live_zero_balance')
        finally:
            if q.poll() is None:
                q.terminate()
                try:q.wait(45)
                except subprocess.TimeoutExpired:os.killpg(q.pid,signal.SIGKILL);q.wait()
    need(q.returncode==0,'El nodo no se cerró limpiamente; revisa los logs locales antes de minar.')
    print('Nodo detenido limpiamente. No se ha minado el bloque 1. Respaldo cifrado del minero:',mb,flush=True)
    r['stage']='local_prepared_at_genesis';r['status']='PASS'

@contextlib.contextmanager
def lock(p):
    fd=os.open(p,os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
    try:fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB);yield
    finally:os.close(fd)
def load_rpc(N,node,d,m,*args,timeout=35):
    raw=N.rpc(node,d,m,*args,timeout=timeout)
    return json.loads(raw,parse_float=decimal.Decimal) if raw else None
def run_local(a):
    ctx,work,node,ids=load_work(a.work);N=ctx[4]
    d=exact_configuration(N,node);orig=N.core_args
    # Core never exposes a raw P2P listener; no peers, DNS, discovery, or Internet.
    def args_local(*a,**k):
        args=orig(*a,**k);need('-listen=0' in args and '-connect=0' in args and '-dnsseed=0' in args and '-fixedseeds=0' in args,'Política local incompleta.');return args
    N.core_args=args_local
    print('NODO EPBTC LOCAL · GÉNESIS DEFINITIVO CANDIDATO · SIN PARES / SIN PUBLICACIÓN. Ctrl+C para detener.',flush=True)
    N.run(node)

def cv(n):
    need(type(n) is int and 0<=n<=0xffffffff,'CompactSize inválido')
    if n<253:return bytes([n])
    if n<=0xffff:return b'\xfd'+struct.pack('<H',n)
    return b'\xfe'+struct.pack('<I',n)
def vbytes(x):return cv(len(x))+x
def height_push(h):
    need(1<=h<2**31,'Altura inválida')
    if h<=16:return bytes([0x50+h])
    v=h.to_bytes((h.bit_length()+7)//8,'little');v+=b'\0' if v[-1]&0x80 else b''
    return bytes([len(v)])+v
def payout(height):
    nominal=0 if height//210000>=64 else 5_000_000_000>>(height//210000)
    ordinary=nominal-(5_000_000 if height<=210000 else 0)
    c=ordinary//100 if height<262801 else 0;u=ordinary//100 if height<420481 else 0
    return {'creator':c+(1_050_000_000_000 if height==1 else 0),'custodian':u,'miner':ordinary-c-u}
def make_block(t,ids,extra,G):
    # Only empty local blocks. Never omit or discard pending transactions silently.
    need(t['transactions']==[],'El minero local de arranque solo admite plantillas sin transacciones. No se mina.')
    h=t['height'];need(1<=h<=100,'Esta herramienta de arranque se limita a las primeras 100 alturas.')
    exp=payout(h);required={o['scriptPubKey']:o['value'] for o in t['epblab_required_outputs']}
    need(len(t['epblab_required_outputs'])==len(required) and required=={ids[k]['script']:exp[k] for k in ('creator','custodian') if exp[k]},'La plantilla no tiene el reparto obligatorio exacto.')
    need(t['coinbasevalue']==exp['miner'],'La plantilla no tiene la recompensa exacta del minero.')
    commit=bytes.fromhex(t['default_witness_commitment']);need(commit==bytes.fromhex('6a24aa21a9ed')+h256(bytes(64)),'Compromiso SegWit inesperado para bloque vacío.')
    sig=height_push(h)+bytes([len(extra)])+extra;need(2<=len(sig)<=100,'scriptSig coinbase inválido.')
    inp=b'\x01'+bytes(32)+b'\xff'*4+vbytes(sig)+struct.pack('<I',0xfffffffe)
    outs=[(exp['miner'],bytes.fromhex(ids['miner']['script']))]+[(exp[k],bytes.fromhex(ids[k]['script'])) for k in ('creator','custodian') if exp[k]]+[(0,commit)]
    output=cv(len(outs))+b''.join(struct.pack('<q',n)+vbytes(s) for n,s in outs)
    vers=struct.pack('<i',2);locktime=struct.pack('<I',h-1);stripped=vers+inp+output+locktime
    tx=vers+b'\x00\x01'+inp+output+b'\x01\x20'+bytes(32)+locktime
    bits=int(t['bits'],16);target=G.compact_target(bits);need(int(t['target'],16)==target and t['noncerange']=='00000000ffffffff','Objetivo/rango de la plantilla distinto.')
    prefix=struct.pack('<I',t['version']&0xffffffff)+bytes.fromhex(t['previousblockhash'])[::-1]+h256(stripped)+struct.pack('<II',t['curtime'],bits)
    return prefix,b'\x01'+tx,target,exp

def find_nonce(miner,prefix,target,start,count,threads):
    answer=command([miner,prefix.hex(),f'{target:064x}',start,count,threads],capture_output=True,text=True).stdout.strip()
    if answer=='NONE':return None
    n=int(answer);need(start<=n<start+count and int.from_bytes(h256(prefix+struct.pack('<I',n)),'little')<=target,'Nonce minero inválido.');return n

def mine(a,r):
    need(a.confirm_mining,'Se requiere --confirm-mining.');ctx,work,node,ids=load_work(a.work);runtime,kit,G,P,N,S,W,p,g=ctx
    d=exact_configuration(N,node);need(load_rpc(N,node,d,'getpeerinfo')==[],'Nodo ya tiene pares.')
    start=load_rpc(N,node,d,'getblockchaininfo')['blocks'];need(0<=start<=a.to_height<=100,'Altura destino entre altura actual y 100.')
    need(a.to_height>start,'La altura solicitada ya está minada; usa status.')
    miner=kit/'bin/epb-genesis-mine';G.check_hashes();r['initial_height']=start;r['blocks']=[]
    with lock(work/'mine.lock'):
        while True:
            info=load_rpc(N,node,d,'getblockchaininfo');h=info['blocks']+1
            if h>a.to_height:break
            need(info['chain']=='epbtc-candidate' and N.rpc(node,d,'getblockhash',0)==GEN,'Nodo equivocado.')
            t=load_rpc(N,node,d,'getblocktemplate',json.dumps({'rules':['segwit','taproot']}));need(t['height']==h and t['previousblockhash']==info['bestblockhash'] and t['bits']=='1d00ffff','Plantilla cambió o dificultad inicial distinta; no se mina.')
            prefix,body,target,exp=make_block(t,ids,secrets.token_bytes(8),G)
            # BIP22 proposal is checked by the real Core before spending time hashing. PoW is checked again on submit.
            proposal=load_rpc(N,node,d,'getblocktemplate',json.dumps({'mode':'proposal','data':(prefix+bytes(4)+body).hex()}))
            need(proposal is None,'Core rechazó propuesta: '+str(proposal)[:100]);print(f'Bloque {h}: plantilla y pagos exactos aceptados. Buscando PoW con {a.threads} hilos.',flush=True)
            n=None
            for pos in range(0,2**32,100_000_000):
                count=min(100_000_000,2**32-pos);n=find_nonce(miner,prefix,target,pos,count,a.threads)
                if n is not None:break
                print(f'Bloque {h}: {(pos+count)*100/2**32:.1f}% de esta plantilla',flush=True)
            if n is None:print('Rango completo agotado; nueva plantilla con extraNonce distinto.',flush=True);continue
            header=prefix+struct.pack('<I',n);bh=h256(header)[::-1].hex();need(N.rpc(node,d,'getblockhash',h-1)==t['previousblockhash'],'Padre cambió; no se envía.')
            # Bitcoin CLI returns an empty string for a JSON null value.
            s=N.rpc(node,d,'submitblock',(header+body).hex(),timeout=60);need(s in ('','null'),'Core rechazó bloque: '+s[:120]);need(N.rpc(node,d,'getblockhash',h)==bh,'Bloque no aceptado en la cadena activa.')
            block=load_rpc(N,node,d,'getblock',bh,2);outputs=block['tx'][0]['vout']; paid={k:sum(int(decimal.Decimal(str(o['value']))*100_000_000) for o in outputs if o['scriptPubKey']['hex']==v['script']) for k,v in ids.items()};need(paid==exp,'Pago confirmado no coincide con el contrato.')
            r['blocks'].append({'height':h,'hash':bh,'nonce':n,'paid_polym':paid});print('BLOQUE ACEPTADO:',h,bh,flush=True)
        r['balances']={name:{k:v for k,v in S.Node(node).balance(W.pub(work/'wallets'/name)).items() if k!='coins'} for name in ROLES}
        r['final_height']=load_rpc(N,node,d,'getblockchaininfo')['blocks'];mark(r,'real_pow_block_rewards_and_wallet_balances_verified',height=r['final_height']);r['status']='PASS'

def status(a,r):
    ctx,work,node,ids=load_work(a.work);N,S,W=ctx[4:7];d=exact_configuration(N,node)
    info=load_rpc(N,node,d,'getblockchaininfo');r['height']=info['blocks'];r['bestblockhash']=info['bestblockhash'];r['addresses']={k:v['address'] for k,v in ids.items()}
    r['balances']={name:{k:v for k,v in S.Node(node).balance(W.pub(work/'wallets'/name)).items() if k!='coins'} for name in ROLES};print(json.dumps(r['balances'],indent=2),flush=True);r['status']='PASS'

def wallet_gui(a):
    ctx,work,node,ids=load_work(a.work);runtime=ctx[0]
    print('Abriendo wallet CP42 real de candidato local. La interfaz mantiene textos de ensayo heredados; no confundir con la cadena de ensayo. No enviar hasta completar el arranque.',flush=True)
    command([sys.executable,'-B',runtime/'wallet/wallet_gui.py','--wallet',work/'wallets'/a.role,'--node',node])

def main():
    ap=argparse.ArgumentParser(description=__doc__);sub=ap.add_subparsers(dest='op',required=True)
    for op in ('prepare','run','mine','status','wallet'):
        q=sub.add_parser(op);q.add_argument('--work',type=pathlib.Path,default=WORK)
        if op=='prepare':
            q.add_argument('--runtime',type=pathlib.Path);q.add_argument('--kit',type=pathlib.Path,default=KIT);q.add_argument('--source',type=pathlib.Path,default=SOURCE);q.add_argument('--backup',type=pathlib.Path,default=BACKUP);q.add_argument('--miner-backup',type=pathlib.Path,default=MBACKUP)
        if op=='mine':q.add_argument('--to-height',type=int,choices=range(1,101),default=1);q.add_argument('--threads',type=int,choices=range(1,33),default=8);q.add_argument('--confirm-mining',action='store_true')
        if op=='wallet':q.add_argument('--role',choices=ROLES,required=True)
    a=ap.parse_args();need(os.getuid()!=0,'Ejecuta sin sudo.')
    if a.op=='run':run_local(a);return 0
    if a.op=='wallet':wallet_gui(a);return 0
    r=report(a.op)
    try:{'prepare':setup,'mine':mine,'status':status}[a.op](a,r)
    except (Exception,KeyboardInterrupt) as e:
        r['error_type']=type(e).__name__;r['error']=str(e).replace(str(HOME),'<HOME>')[:250];print('OPERACIÓN INCOMPLETA:',r['error'],flush=True)
    finally:export_report(r)
    return 0 if r['status']=='PASS' else 1
if __name__=='__main__':
    try:sys.exit(main())
    except (Exception,KeyboardInterrupt) as e:print('EPBTC local:',type(e).__name__,str(e),file=sys.stderr);sys.exit(1)
