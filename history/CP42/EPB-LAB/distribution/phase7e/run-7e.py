#!/usr/bin/env python3
"""EPBTC fresh final lifecycle rehearsal. Only rehearsal scope; no real credentials or launch."""
import argparse, datetime, getpass, hashlib, json, os, pathlib, platform, re, secrets, shutil, signal, subprocess, sys, time, zipfile
ROOT=pathlib.Path(__file__).resolve().parents[2]
D=ROOT/'distribution/phase7e'
sys.path.insert(0,str(ROOT/'distribution/phase5b'))
import genesis as G
import ceremony as C
os.umask(0o077)
OLD_GEN='4151cf472324d641ce1b33e1ceb727384dbc839f7c53d62f5d20b612d7f47bb4'
OLD_PROFILE='05b4e77242089d448573a272a9651e7dfb9030fe6067292933fd3b1da27c5fa3'
BINS=['epb-peer-lab','epb-tunnel-lab','epb-policy-verify-lab','epb-wallet-rehearsal','epb-peer-public-rehearsal','epb-discovery-public-rehearsal','epb-crypto-benchmark-rehearsal']
PATCHES=['epb-core-lab','epb-core-cp21-overlay','epb-core-cp22-overlay','epb-core-cp23-overlay','epb-core-cp28-overlay','epb-core-cp41-fixed-payouts']
def need(ok,msg):
    if not ok:raise RuntimeError(msg)
def h(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
def mark(report,check,**v):
    row={'check':check,'status':'PASS',**v};report['checks'].append(row);print(json.dumps(row),flush=True)
def read_manifest(root, filename):
    p=root/filename
    seen=set()
    for line in p.read_text().splitlines():
        digest,name=line.split(maxsplit=1);name=name.removeprefix('./');rel=pathlib.PurePosixPath(name)
        need(re.fullmatch('[0-9a-f]{64}',digest) and str(rel)==name and not rel.is_absolute() and '..' not in rel.parts and name not in seen,'invalid manifest')
        f=root/rel;need(f.is_file() and not f.is_symlink() and h(f)==digest,'checksum mismatch: '+name);seen.add(name)
    return seen
def run(cmd,*,cwd=None,env=None,log=None,timeout=None,stdin=None):
    cmd=list(map(str,cmd))
    print('Ejecutando:',pathlib.Path(cmd[0]).name,' '.join(cmd[1:3]),flush=True)
    if log:
        with log.open('ab') as f:
            q=subprocess.run(cmd,cwd=cwd,env=env,stdout=f,stderr=subprocess.STDOUT,stdin=stdin,timeout=timeout)
        need(q.returncode==0,'command failed: '+pathlib.Path(cmd[0]).name+'; review local build log')
    else:
        q=subprocess.run(cmd,cwd=cwd,env=env,stdin=stdin,timeout=timeout,check=True)
def cp(src,dest,ex=False):
    dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(src,dest);dest.chmod(0o700 if ex else 0o600)
def manifest(root):
    files=sorted(p for p in root.rglob('*') if p.is_file() and p!=root/'SHA256SUMS')
    (root/'SHA256SUMS').write_text(''.join(h(p)+'  '+p.relative_to(root).as_posix()+'\n' for p in files))
def transform(src,dest,gen,ph,hrp):
    text=src.read_text()
    text=text.replace(OLD_GEN,gen).replace(OLD_PROFILE,ph).replace('epbrehearsal',hrp)
    need((gen==OLD_GEN or OLD_GEN not in text) and (ph==OLD_PROFILE or OLD_PROFILE not in text),'stale checkpoint identity')
    dest.parent.mkdir(parents=True,exist_ok=True);dest.write_text(text);dest.chmod(0o600)
    if dest.suffix=='.py' or dest.name=='epbtc':compile(text,str(dest),'exec')
def new_workspace(path):
    p=path.expanduser().absolute();need(p==p.resolve() and not p.exists() and p!=ROOT and ROOT not in p.parents and p not in ROOT.parents,'choose new workspace separate from kit')
    need(len(os.fsencode(p/'node/p.sock'))<=95,'short workspace path required for Unix socket')
    p.parent.mkdir(parents=True,exist_ok=True);p.mkdir(mode=0o700);return p
def preflight(args):
    need(os.getuid()!=0,'run as normal user, not sudo')
    need(sys.platform=='linux' and platform.machine()=='x86_64','Linux x86_64 required')
    tools=['python3','gpg','gpgconf','cmake','ninja','make','patch','tar','unzip','c++','cargo','rustc','pkg-config']
    missing=[x for x in tools if shutil.which(x) is None]
    need(not missing,'Missing tools: '+', '.join(missing))
    if not args.depends_toolchain:need(args.build_depends,'provide --depends-toolchain or allow --build-depends')
    import tkinter as tk
    t=tk.Tk();t.withdraw();t.destroy()
    tool=subprocess.run(['rustc','--version'],cwd=ROOT/'epb-sidecar',capture_output=True,text=True,timeout=25,check=True).stdout
    need(tool.startswith('rustc 1.100.1 '),'Rust 1.100.1 required: '+tool.strip())
    need(shutil.disk_usage(args.workspace.expanduser().absolute().parent if args.workspace.expanduser().absolute().parent.exists() else pathlib.Path.home()).free>=15*1024**3,'15 GiB free disk required for full fresh build')
    return {'python':platform.python_version(),'rust':tool.strip(),'architecture':platform.machine(),'jobs':args.jobs}
def prepare_sources(w,pub,log,*,candidate=False):
    src=w/'bitcoin';src.mkdir()
    run(['tar','-xzf',ROOT/'sources/bitcoin-core-v32.1.tar.gz','--strip-components=1','-C',src],log=log)
    for p in PATCHES+(['epb-core-cp42-candidate'] if candidate else []):
        with (ROOT/'patches'/ (p+'.patch')).open('rb') as f:
            run(['patch','--batch','--fuzz=0','--forward','-p1'],cwd=src,log=log,stdin=f)
    shutil.copytree(ROOT/'epb-sidecar',w/'epb-sidecar')
    shutil.copytree(ROOT/'reference',w/'reference')
    u=w/'upstream';u.mkdir()
    run(['unzip','-q',ROOT/'sources/bpqa-project-v0.2.0.zip','-d',u],log=log)
    (u/'bpqa-project').rename(u/'bpqa')
    run([sys.executable,'-B',ROOT/'scripts'/('prepare-cp42-candidate.py' if candidate else 'prepare-phase5c-rehearsal.py'),'--public',pub,'--cpp',src/'src/epb/regtest_identity.hpp','--rust',w/'reference'/('phase6-candidate' if candidate else 'phase5')],log=log)
    # New generated identity stays in a disposable build tree; original checkpoint unchanged.
    return src
def compile_all(w,src,args,log,*,candidate=False):
    build=w/'build-cpp';target=w/'build-rust';cache=w/'cargo-cache'
    shutil.copytree(D/'cargo-cache',cache)
    if args.depends_toolchain:
        tc=args.depends_toolchain.expanduser().resolve();need(tc.is_file(),'depends toolchain missing')
    else:
        print('Preparando dependencias Bitcoin fijadas; esta operación puede descargar sus fuentes.',flush=True)
        run(['make','-C',src/'depends','-j'+str(args.jobs),'NO_QT=1','NO_USDT=1','LOG=1'],log=log)
        candidates=list((src/'depends').glob('*/toolchain.cmake'))
        need(len(candidates)==1,'depends toolchain not unique');tc=candidates[0]
    run(['cmake','-S',src,'-B',build,'-G','Ninja','--toolchain',tc,'-DCMAKE_BUILD_TYPE=Release','-DBUILD_GUI=OFF','-DENABLE_IPC=ON','-DWITH_ZMQ=ON','-DBUILD_TESTS=OFF'],log=log)
    run(['cmake','--build',build,'-j',args.jobs,'--target','bitcoind','bitcoin-cli'],log=log)
    env=os.environ.copy();env.update(CARGO_HOME=str(cache),CARGO_TARGET_DIR=str(target))
    # rustup shim uses the normal RUSTUP_HOME; Cargo resolves dependencies exclusively from the bundled cache.
    cmd=['cargo','build','--release','--locked','--offline','--jobs',args.jobs,'--features',('epb6-candidate' if candidate else 'epb5-rehearsal')]
    for n in (x for x in BINS if not candidate or x!='epb-crypto-benchmark-rehearsal'):cmd+=['--bin',n]
    run(cmd,cwd=w/'epb-sidecar',env=env,log=log)
    probe=w/'epb-profile-probe'
    libs=['libbitcoin_common.a','libbitcoin_consensus.a','libbitcoin_crypto.a','libbitcoin_util.a','libbitcoin_clientversion.a']
    run(['c++','-std=c++20','-O2','-ffunction-sections','-fdata-sections','-isystem',src/'src','-isystem',build/'src',ROOT/'reference/phase5/native_profile_probe.cpp','-Wl,--gc-sections','-Wl,--start-group',*[build/'lib'/n for n in libs],build/'src/univalue/libunivalue.a','-Wl,--end-group','-pthread','-o',probe],log=log)
    fixed=w/'epb-fixed-payout-probe'
    run(['c++','-std=c++20','-O2','-ffunction-sections','-fdata-sections','-isystem',src/'src','-isystem',build/'src',ROOT/'reference/phase7e/fixed_payout_probe.cpp','-Wl,--gc-sections','-Wl,--start-group',*[build/'lib'/n for n in libs],build/'src/univalue/libunivalue.a','-Wl,--end-group','-pthread','-o',fixed],log=log)
    run([fixed],log=log)
    return build,target,probe
def verify_probe(probe,p,g):
    out=subprocess.run([str(probe)],capture_output=True,text=True,timeout=45,check=True).stdout
    data=dict(line.split('=',1) for line in out.splitlines() if '=' in line)
    expected={'hash':g['genesis'],'merkle':g['merkle'],'block':g['block_hex'],'profile':g['profile'],'pow_valid':'1','bits':g['bits'],'reward':'0','magic':p['network_parameters']['magic'],'hrp':p['network_parameters']['bech32_hrp'],'reward_1':'4895100000,49950000,49950000,1050000000000'}
    for k,v in expected.items():need(data.get(k)==v,'native C++ probe mismatch: '+k)
    return {k:data[k] for k in expected if k!='block'}
def assemble(w,pub,p,g,build,target,probe):
    r=w/'runtime';r.mkdir(mode=0o700)
    gen,ph,hrp=g['genesis'],g['profile'],p['network_parameters']['bech32_hrp']
    A=ROOT/'distribution/phase7a';B=ROOT/'distribution/phase7b';Gui=ROOT/'distribution/phase7b-gui';C7=ROOT/'distribution/phase7c';D7=ROOT/'distribution/phase7d'
    for src,dest in [(D7/'epbtc','epbtc'),(D/'epb-node-fixed.py','node/epb-node.py'),(B/'epbtc_sdk.py','wallet/epbtc_sdk.py'),(A/'explorer.py','explorer/explorer.py')]:
        transform(src,r/dest,gen,ph,hrp)
    (r/'epbtc').chmod(0o700)
    for src,dest in [(B/'wallet.py','wallet/wallet.py'),(B/'segwit_addr.py','wallet/segwit_addr.py'),(B/'SDK.md','wallet/SDK.md'),(Gui/'wallet_model.py','wallet/wallet_model.py'),(Gui/'wallet_gui.py','wallet/wallet_gui.py'),(Gui/'test-7b-gui.py','test/test-7b-gui.py'),(C7/'test-7c.py','test/test-7c.py'),(C7/'network_report.py','lab/network_report.py'),(D7/'test-7d.py','test/test-7d.py'),(D7/'crypto-lab.py','lab/crypto-lab.py'),(D7/'QUANTUM_EVALUATION.md','lab/QUANTUM_EVALUATION.md'),(D7/'quantum-assessment-template.json','lab/quantum-assessment-template.json'),(C7/'INTERNET.md','INTERNET.md'),(D/'LEEME.md','LEEME.md')]:
        cp(src,r/dest)
    for n in ('bitcoind','bitcoin-cli'):cp(build/'bin'/n,r/'node/bin'/n,True)
    for n in BINS:
        group='wallet/bin' if n=='epb-wallet-rehearsal' else 'lab/bin' if n=='epb-crypto-benchmark-rehearsal' else 'public-net' if 'public-rehearsal' in n else 'node/bin'
        cp(target/'release'/n,r/group/n,True)
    cp(probe,r/'node/bin/epb-profile-probe',True)
    for n in ('epb-policy-verify-lab',):
        path=r/'node/bin'/n;(path.parent/(n+'.sha256')).write_text(h(path)+'\n')
    manifest(r/'node/bin')
    for n in G.PUBLIC_FILES:cp(pub/n,r/'node/public'/n)
    manifest(r/'node/public')
    for f in (ROOT/'distribution/phase5c/licenses').iterdir():cp(f,r/'node/licenses'/f.name)
    manifest(r)
    run([str(r/'epbtc'),'verify'],timeout=50)
    return r
def harness(runtime,name,log):
    q=subprocess.run([sys.executable,'-B',str(runtime/'test'/name),'--package',str(runtime)],capture_output=True,text=True,timeout=2400)
    with log.open('a') as f:f.write(q.stdout+'\n'+q.stderr+'\n')
    try:result=json.loads(q.stdout.strip().splitlines()[-1])
    except (ValueError,IndexError):result={'status':'FAIL','error':'missing structured results'}
    if q.returncode:result['status']='FAIL'
    if name=='test-7b-gui.py' and (result.get('native_gui')!='PASS' or result.get('native_controller')!='PASS'):result['status']='INCOMPLETE'
    return result
def export(w,report,public=None,log=None):
    # Only structured results, bounded redacted build output and exact PUBLIC ceremony files.
    dest=w.parent/('EPBTC_RESULTADOS_7E_'+datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'-'+secrets.token_hex(3)+'.zip')
    b={'results.json':(json.dumps(report,indent=2,ensure_ascii=False)+'\n').encode()}
    if public is not None and all((public/n).is_file() for n in G.PUBLIC_FILES):
        for n in sorted(G.PUBLIC_FILES):b['public/'+n]=(public/n).read_bytes()
    if log and log.exists():
        # Compiler diagnostics only; no GPG output, credentials, environment or raw node logs.
        raw=log.read_bytes()[-50000:].decode(errors='replace');raw=raw.replace(str(w),'<WORKSPACE>').replace(str(ROOT),'<KIT>').replace(str(pathlib.Path.home()),'<HOME>')
        b['build-tail.txt']=raw.encode()
    b['SHA256SUMS']=''.join(hashlib.sha256(b[n]).hexdigest()+'  '+n+'\n' for n in sorted(b)).encode()
    with zipfile.ZipFile(dest,'x',zipfile.ZIP_DEFLATED) as z:
        for n,data in b.items():z.writestr(n,data)
    print('ENVÍA ÚNICAMENTE ESTE ARCHIVO:',dest,flush=True);return dest
def main():
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('--workspace',type=pathlib.Path,default=pathlib.Path.home()/('epb7e-test-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S')))
    a.add_argument('--jobs',type=int,choices=range(1,9),default=3)
    a.add_argument('--docker-image',help='Optional locally installed Linux x86_64 Docker image with Python 3 and compatible glibc (no automatic pulls).')
    g=a.add_mutually_exclusive_group();g.add_argument('--depends-toolchain',type=pathlib.Path);g.add_argument('--build-depends',action='store_true')
    args=a.parse_args()
    # Do not accept real credentials, arbitrary public genesis input or production mode.
    w=new_workspace(args.workspace);public=None;build_log=w/'build.log'
    report={'schema':'epbtc-7e-cp41-fixed-payouts-v2','status':'FAIL','stage':'preflight','scope':'fresh test network, no value, no public launch','checks':[],'harnesses':{},'internet':'NOT_TESTED','docker':'NOT_TESTED','quantum_horizon':'UNDETERMINED'}
    try:
        read_manifest(ROOT,'CHECKPOINT_SHA256SUMS');report['environment']=preflight(args)
        G.check_hashes();mark(report,'kit_source_and_ceremony_integrity')
        need(sys.stdin.isatty(),'interactive terminal required for TEST password')
        print('Workspace local de ensayo:',w,flush=True)
        print('Elige una contraseña EXCLUSIVA de ensayo; no utilices tus contraseñas o claves reales.',flush=True)
        pw=getpass.getpass('Contraseña de ensayo (16+ caracteres): ')
        need(len(pw)>=16 and len(pw.encode())<=1024 and pw==getpass.getpass('Repite contraseña de ensayo: '),'test password invalid or mismatch')
        report['stage']='fresh_ceremony'
        cred=w/'credentials-test';C.create(cred,{r:pw for r in G.ROLES})
        public=w/'public-test'
        p,g=G.public_prepare(cred,public,{r:pw for r in G.ROLES},'rehearsal','207fffff','207fffff',int(time.time()),100000)
        G.verify_directory(public);G.public_zip(public,w/'GENESIS_SOLO_ENSAYO.zip')
        need(g['genesis']!=OLD_GEN and g['profile']!=OLD_PROFILE,'fresh identity expected')
        mark(report,'new_disposable_credentials_genesis_and_public_proofs',genesis=g['genesis'],profile=g['profile'],difficulty='rehearsal easy; NOT mainnet difficulty 1')
        report['stage']='fresh_build'
        src=prepare_sources(w,public,build_log)
        build,target,probe=compile_all(w,src,args,build_log)
        mark(report,'native_cpp_rust_recompiled_against_fresh_genesis',probe=verify_probe(probe,p,g))
        mark(report,'native_fixed_destinations_and_reward_sunsets',checks=45)
        report['stage']='assembly'
        runtime=assemble(w,public,p,g,build,target,probe)
        mark(report,'fresh_runtime_manifest_binary_and_identity_verified')
        report['stage']='real_wallet_and_first_allocation'
        import role_wallet_test as L
        report['founder_wallet']=L.run(runtime,w,cred,pw,public,report['checks'])
        pw=None
        report['stage']='integrated_harnesses'
        for name in ('test-7b-gui.py','test-7c.py','test-7d.py'):
            report['harnesses'][name]=harness(runtime,name,w/'harnesses.log')
        need(all(v['status']=='PASS' for v in report['harnesses'].values()),'one or more acceptance harnesses not complete')
        if args.docker_image:
            report['stage']='docker_private_bridge'
            import docker_lab
            report['docker']=docker_lab.run(runtime,args.docker_image,w)
            need(report['docker']['status']=='PASS','Docker test incomplete')
        report['status']='PASS';report['stage']='local_rehearsal_complete'
    except (Exception,KeyboardInterrupt) as e:
        report['error_type']=type(e).__name__
        report['error']=str(e).replace(str(w),'<WORKSPACE>').replace(str(pathlib.Path.home()),'<HOME>')[:300]
        print('ETAPA NO COMPLETADA:',report['stage'],report['error'],flush=True)
    finally:
        export(w,report,public,build_log)
    return 0 if report['status']=='PASS' else 1
if __name__=='__main__':sys.exit(main())
