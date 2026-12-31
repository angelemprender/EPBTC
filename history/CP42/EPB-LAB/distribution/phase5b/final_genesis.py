#!/usr/bin/env python3
"""Ceremonia CP42: perfil firmado localmente, PoW pública reanudable, sin arranque."""
import argparse, contextlib, datetime, fcntl, json, os, pathlib, sys, tempfile, time
import genesis as G
import ceremony as C
import prepare_credentials as P
os.umask(0o077)
PLAN_FILES=G.PUBLIC_FILES-{'genesis.json'}
MAX=2**32
def need(ok,msg):
    if not ok:raise ValueError(msg)
def proof_paths(out):return [out/('role-'+r+'.json') for r in G.ROLES]
def match_candidate(p):
    need(p['purpose']=='deployment-candidate' and p['network']=='EPBTC-MAINNET-CANDIDATE' and
         p['public_launch'] is False and p['value'] is False and p['consensus']['genesis_bits']==G.INITIAL_BITS and
         p['consensus']['pow_limit_bits']==G.INITIAL_BITS and int(p['consensus']['pow_limit'],16)==G.BITCOIN_POW_LIMIT and
         p['network_parameters']['bech32_hrp']=='epb' and p['core_chain_selector']=='epbtc-candidate' and
         p['genesis']['reward_polym']==0 and not p['network_parameters']['dns_seeds'] and not p['network_parameters']['fixed_seeds'],
         'Perfil de candidato incorrecto; no se acepta ensayo ni dificultad fácil.')
def verify_plan(out):
    P.private(out,True)
    need({p.name for p in out.iterdir()}==PLAN_FILES,'Archivos de plan inesperados.')
    for n in PLAN_FILES:P.private(out/n)
    docs=[G.load(p,32*1024) for p in proof_paths(out)]
    p=G.load(out/'profile.json',64*1024);match_candidate(p)
    state=bytes.fromhex(G.call('genesis-state',*proof_paths(out)).decode().strip())
    need(state==G.state_independent(docs),'Estado de roles inconsistente.')
    G.verify_profile(p,docs,state)
    G.call('genesis-verify',out/'profile.json',*proof_paths(out),out/'genesis-possession.json')
    need(G.load(out/'reward-addresses.json')==G.addresses(p,docs),'Direcciones de recompensa alteradas.')
    return p,G.h(G.canonical(p)),state
def make_plan(source,backup,work,stamp,passwords,scope=P.CANDIDATE):
    P.disjoint(source,backup,work)
    meta,docs,state=P.verify_source(source,scope)
    rep={'checks':[]}
    mb,files=P.verify_group(backup,P.ECONOMIC,scope,lambda r:passwords[r],rep)
    need(mb==meta and files==P.role_files(source,P.ROLES),'El respaldo no corresponde exactamente a las credenciales originales.')
    p=G.profile(docs,state,'deployment-candidate',G.INITIAL_BITS,G.INITIAL_BITS,stamp);match_candidate(p)
    P.private_new(work)
    plan=work/'plan';plan.mkdir(mode=0o700)
    for r,d in zip(G.ROLES,docs):G.write(plan/('role-'+r+'.json'),d)
    G.write(plan/'profile.json',p)
    ph=G.h(G.canonical(p))
    with C.gpg_home() as home:
        proofs=[G.sign_role(source,r,passwords[r],home,plan/'profile.json',proof_paths(plan)) for r in G.ROLES]
    G.write(plan/'genesis-possession.json',{'profile':ph,'state':state.hex(),'proofs':proofs})
    G.write(plan/'reward-addresses.json',G.addresses(p,docs))
    verify_plan(plan)
    G.write(work/'progress.json',{'profile':ph,'next_nonce':0})
    print('PERFIL FIRMADO:',ph,flush=True)
    print('No se ha minado, creado fondos, ni iniciado el nodo. Guarda este directorio.',flush=True)
    return p,ph,state
@contextlib.contextmanager
def lock(work):
    path=work/'search.lock'
    fd=os.open(path,os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
    try:
        fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        yield
    finally:os.close(fd)
def progress_write(work,p):
    fd,tmp=tempfile.mkstemp(prefix='.progress-',dir=work)
    try:
        with os.fdopen(fd,'wb') as f:f.write(G.canonical(p)+b'\n');f.flush();os.fsync(f.fileno())
        os.replace(tmp,work/'progress.json')
    finally:
        with contextlib.suppress(FileNotFoundError):os.unlink(tmp)
def inspect_mined(work):
    pub=work/'public'
    p,g=G.verify_directory(pub);match_candidate(p)
    _,ph,_=verify_plan(work/'plan')
    need(g['profile']==ph and all((pub/n).read_bytes()==(work/'plan'/n).read_bytes() for n in PLAN_FILES),'Génesis no corresponde al plan firmado.')
    return p,g
def publish(work,g):
    with tempfile.TemporaryDirectory(prefix='.finish-',dir=work) as t:
        pub=pathlib.Path(t)/'public';pub.mkdir(mode=0o700)
        for n in PLAN_FILES:P.put(pub/n,(work/'plan'/n).read_bytes())
        G.write(pub/'genesis.json',g)
        p,gg=G.verify_directory(pub);match_candidate(p)
        need(not (work/'public').exists(),'Salida pública existente; no se reemplaza.')
        pub.rename(work/'public')
    inspect_mined(work)
def export(work):
    p,g=inspect_mined(work)
    dest=work/('EPBTC_GENESIS_PUBLICO_'+g['genesis'][:16]+'.zip')
    if not dest.exists():G.public_zip(work/'public',dest)
    else:
        import zipfile
        with zipfile.ZipFile(dest) as z:
            need(set(z.namelist())==G.PUBLIC_FILES|{'SHA256SUMS'} and len(z.namelist())==len(G.PUBLIC_FILES)+1,'ZIP público previo incorrecto.')
            expected=''.join(G.h((work/'public'/n).read_bytes())+'  '+n+'\n' for n in sorted(G.PUBLIC_FILES))
            need(z.read('SHA256SUMS').decode()==expected and all(z.read(n)==(work/'public'/n).read_bytes() for n in G.PUBLIC_FILES),'ZIP público previo alterado.')
    print('GÉNESIS VÁLIDO:',g['genesis'])
    print('Merkle:',g['merkle'],'nonce:',g['nonce'],'bits:',g['bits'])
    print('ENVÍA ÚNICAMENTE EL ZIP PÚBLICO:',dest,flush=True)
def search(work,threads,chunk):
    P.private(work,True)
    with lock(work):
        p,ph,state=verify_plan(work/'plan')
        if (work/'public').exists():export(work);return 0
        j=P.json_read(work/'progress.json')
        need(j.keys()=={'profile','next_nonce'} and j['profile']==ph and type(j['next_nonce']) is int and 0<=j['next_nonce']<=MAX,'Progreso no corresponde al perfil.')
        n=j['next_nonce']
        print('Dificultad 1. Búsqueda local, sin red. Hilos:',threads,flush=True)
        while n<MAX:
            count=min(chunk,MAX-n);t=time.monotonic()
            print(f'Buscando nonce {n:,}–{n+count-1:,} ({100*n/MAX:.2f}% del espacio) ...',flush=True)
            try:g=G.mine_native(p,ph,state,count,n,threads)
            except RuntimeError as e:
                if not str(e).startswith('Rango agotado sin nonce.'):raise
                n+=count;progress_write(work,{'profile':ph,'next_nonce':n})
                elapsed=max(.000001,time.monotonic()-t)
                print(f'Rango completado. {count/elapsed:,.0f} hashes/s. Progreso {100*n/MAX:.2f}%.',flush=True)
                continue
            publish(work,g);export(work);return 0
        print('Se agotó el espacio de 32 bits sin solución. No se cambia automáticamente el timestamp ni se generan credenciales nuevas. Conserva el plan y prepara explícitamente otro directorio para un nuevo perfil firmado.',flush=True)
        return 2
def selftest():
    import secrets,copy
    with tempfile.TemporaryDirectory(prefix='epb42-test-') as t:
        b=pathlib.Path(t);src=b/'s';backup=b/'b';work=b/'w';pw={r:secrets.token_urlsafe(32) for r in G.ROLES}
        C.create(src,pw);P.put_json(src/P.META,P.scope_meta(src,P.ROLES,P.TEST));P.export_group(src,backup,P.ECONOMIC,P.TEST)
        p,ph,state=make_plan(src,backup,work,int(time.time()),pw,scope=P.TEST)
        need(verify_plan(work/'plan')==(p,ph,state),'Perfil no reproducible')
        print('PASS: pruebas de posesión reales de dos credenciales desechables, candidato sin minería.')
        try:P.verify_source(src,P.CANDIDATE)
        except (ValueError,RuntimeError):print('PASS: credencial de ensayo rechazada en fase real.')
        else:raise RuntimeError('scope accepted')
        pp=copy.deepcopy(p);pp['consensus']['genesis_bits']='207fffff'
        try:match_candidate(pp)
        except ValueError:print('PASS: dificultad fácil rechazada.')
        else:raise RuntimeError('difficulty accepted')
        g=G.block_at(p,ph,state,0)
        if int(g['genesis'],16)<=G.compact_target(int(g['bits'],16)):g=G.block_at(p,ph,state,1)
        try:G.verify_block(p,ph,state,g)
        except ValueError:print('PASS: bloque candidato sin PoW suficiente rechazado.')
        else:raise RuntimeError('invalid PoW accepted')
        f=work/'plan/profile.json';original=f.read_bytes();changed=copy.deepcopy(p);changed['genesis']['time']+=1
        f.write_bytes(G.canonical(changed)+b'\n')
        try:verify_plan(work/'plan')
        except (RuntimeError,ValueError):print('PASS: perfil alterado no supera firmas.')
        else:raise RuntimeError('profile accepted')
        f.write_bytes(original);need(verify_plan(work/'plan')[1]==ph,'profile restore')
        progress_write(work,{'profile':ph,'next_nonce':123});need(P.json_read(work/'progress.json')['next_nonce']==123,'resume')
        print('PASS: progreso atómico reanudable. No se minó un candidato real.')
def main():
    a=argparse.ArgumentParser(description=__doc__);s=a.add_subparsers(dest='op',required=True)
    x=s.add_parser('prepare');x.add_argument('--source',type=pathlib.Path,default=pathlib.Path.home()/'EPBTC_CP41_CREDENCIALES');x.add_argument('--backup',type=pathlib.Path,default=pathlib.Path.home()/'EPBTC_CP41_RESPALDO');x.add_argument('--work',type=pathlib.Path,required=True);x.add_argument('--confirm',action='store_true')
    y=s.add_parser('mine');y.add_argument('--work',type=pathlib.Path,required=True);y.add_argument('--threads',type=int,choices=range(1,33),default=8);y.add_argument('--chunk',type=int,default=20_000_000);y.add_argument('--confirm-mining',action='store_true')
    v=s.add_parser('verify');v.add_argument('--work',type=pathlib.Path,required=True)
    s.add_parser('self-test')
    z=a.parse_args();G.check_hashes();need(os.getuid()!=0 and sys.platform=='linux','Linux: usuario normal, no sudo.')
    if z.op=='self-test':selftest();return 0
    work=P.clean(z.work)
    if z.op=='prepare':
        need(z.confirm and sys.stdin.isatty(),'Requiere --confirm en tu propia terminal.')
        source,backup=P.clean(z.source),P.clean(z.backup)
        need(not work.exists(),'La ruta de trabajo ya existe; no se reemplaza. Usa mine para continuar el plan firmado.')
        P.verify_source(source,P.CANDIDATE)
        pw={}
        try:
            for r in G.ROLES:pw[r]=P.password(r)
            make_plan(source,backup,work,int(time.time()),pw)
        finally:pw.clear()
        return 0
    if z.op=='verify':P.private(work,True);export(work);return 0
    need(z.confirm_mining and 1<=z.chunk<=100_000_000,'Requiere --confirm-mining y rango válido.')
    return search(work,z.threads,z.chunk)
if __name__=='__main__':
    try:sys.exit(main())
    except KeyboardInterrupt:print('\nInterrumpido. El último rango completamente buscado queda guardado.',file=sys.stderr);sys.exit(130)
    except (ValueError,RuntimeError,OSError,KeyError) as e:print('NO COMPLETADO:',str(e)[:300],file=sys.stderr);sys.exit(1)
