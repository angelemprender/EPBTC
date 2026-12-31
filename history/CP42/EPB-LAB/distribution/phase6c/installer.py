"""Embedded offline installer. CP32/33 only; no network, sudo or state migrations."""
import argparse,base64,datetime,fcntl,hashlib,io,json,os,pathlib,platform,re,secrets,shutil,stat,subprocess,sys,tempfile,zipfile
from contextlib import contextmanager
def req(ok,msg):
    if not ok:raise ValueError(msg)
def sha(b):return hashlib.sha256(b).hexdigest()
def manifest(d):
    return ''.join(f'{sha(d[n])}  {n}\n' for n in sorted(d) if n!='SHA256SUMS').encode()
def payload(script):
    with script.open('rb') as f:
        for line in f:
            if line.strip()==b'# EPB6C_PAYLOAD':break
        else:raise ValueError('missing payload')
        chunks=[]
        for line in f:
            if line.strip()==b'EPB6C_END':break
            chunks.append(line.strip())
        else:raise ValueError('truncated payload')
    raw=base64.b64decode(b''.join(chunks),validate=True)
    req(sha(raw)==PAYLOAD_SHA,'payload hash mismatch')
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        req(sorted(z.namelist())==PAYLOAD_NAMES,'unexpected paths')
        allfiles={n:z.read(n) for n in PAYLOAD_NAMES}
    for n in allfiles:
        p=pathlib.PurePosixPath(n)
        req(not p.is_absolute() and '..' not in p.parts and str(p)==n and n.startswith(('base/','delta/')),'bad payload path')
    base={n[5:]:v for n,v in allfiles.items() if n.startswith('base/')}
    delta={n[6:]:v for n,v in allfiles.items() if n.startswith('delta/')}
    req(set(delta)=={'release.json','ACTUALIZACION.md','SHA256SUMS'},'unexpected overlay')
    new=base|delta
    for f,h in ((base,BASE_MANIFEST_SHA),(new,NEW_MANIFEST_SHA)):
        req(manifest(f)==f['SHA256SUMS'] and sha(f['SHA256SUMS'])==h,'manifest invalid')
    g=json.loads(base['node/public/genesis.json'])
    p=json.loads(base['node/public/profile.json'])
    m=json.loads(new['release.json'])
    req(m['schema']=='epbtc-local-release-v1' and m['release']==33 and m['compatible_release']==32 and
        m['genesis']==g['genesis'] and m['profile']==g['profile'] and
        m['network']==p['network'] and m['storage_epoch']=='cp28-rehearsal' and
        m['public_launch'] is False and m['value'] is False and p['public_launch'] is False and p['value'] is False and
        m['runtime_sha256']=={n:sha(v) for n,v in base.items() if n.startswith(('node/','discovery/'))},'incompatible release')
    return {'32':base,'33':new}
def owned(p,kind):
    s=p.lstat()
    req(s.st_uid==os.getuid() and not s.st_mode&0o022,'not owned/protected: '+str(p))
    req((stat.S_ISDIR if kind=='dir' else stat.S_ISREG)(s.st_mode),'unexpected type: '+str(p))
    return s
def exact(root,files):
    owned(root,'dir')
    expected=set(files);dirs={str(p) for n in expected for p in pathlib.PurePosixPath(n).parents if str(p)!='.'}
    actual=set();ad=set()
    for b,sub,fs in os.walk(root,followlinks=False):
        for n in sub:
            p=pathlib.Path(b)/n;owned(p,'dir');ad.add(str(p.relative_to(root)))
        for n in fs:
            p=pathlib.Path(b)/n;s=owned(p,'file');rel=str(p.relative_to(root))
            req(rel in expected and sha(p.read_bytes())==sha(files[rel]),'changed or unexpected file: '+rel)
            req(s.st_nlink==1 and bool(s.st_mode&0o100)==(rel in EXEC_NAMES) and not s.st_mode&0o077,'unexpected link or permissions: '+rel)
            actual.add(rel)
    req(actual==expected and ad==dirs,'incomplete release tree')
def syncdir(p):
    fd=os.open(p,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:os.fsync(fd)
    finally:os.close(fd)
def call(rel,*args):
    return subprocess.run([str(rel/'epbtc'),*map(str,args)],capture_output=True,text=True,timeout=30)
def validate(rel,files):
    exact(rel,files)
    q=call(rel,'verify');req(q.returncode==0,'runtime verification failed: '+q.stderr[:240])
def write_release(root,files):
    root.mkdir(mode=0o700)
    for n,b in files.items():
        p=root/n;p.parent.mkdir(parents=True,exist_ok=True)
        with p.open('xb') as f:
            f.write(b);os.fchmod(f.fileno(),0o700 if n in EXEC_NAMES else 0o600);f.flush();os.fsync(f.fileno())
    for b,_,_ in os.walk(root,topdown=False):syncdir(b)
    validate(root,files)
def active(root):
    owned(root,'dir');owned(root/'releases','dir')
    req({p.name for p in root.iterdir()}=={'releases','current','manager.lock'},'unexpected managed root entries')
    req({p.name for p in (root/'releases').iterdir()}=={'32','33'},'unexpected release entries')
    p=root/'current'
    req(p.is_symlink() and p.lstat().st_uid==os.getuid(),'current not owned symlink')
    target=os.readlink(p);req(target in ('releases/32','releases/33'),'invalid current link')
    return target.split('/')[1]
@contextmanager
def locked(root):
    owned(root,'dir');owned(root/'manager.lock','file')
    fd=os.open(root/'manager.lock',os.O_RDWR|os.O_NOFOLLOW)
    try:
        req(os.fstat(fd).st_nlink==1,'lock is hardlinked')
        fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB);yield
    finally:os.close(fd)
def install(root,versions,initial='33'):
    req(not os.path.lexists(root),'destination exists; not overwritten')
    root.parent.mkdir(parents=True,exist_ok=True);owned(root.parent,'dir')
    with tempfile.TemporaryDirectory(prefix='.epbtc-6c-',dir=root.parent) as t:
        stage=pathlib.Path(t)/'managed';stage.mkdir(mode=0o700)
        (stage/'releases').mkdir(mode=0o700)
        for ver,f in versions.items():write_release(stage/'releases'/ver,f)
        (stage/'manager.lock').touch(mode=0o600,exist_ok=False)
        (stage/'current').symlink_to('releases/'+initial)
        req(active(stage)==initial,'initial selection failed')
        syncdir(stage/'releases');syncdir(stage)
        req(not os.path.lexists(root),'destination appeared')
        os.rename(stage,root);syncdir(root.parent)
def choose(root,versions,target):
    with locked(root):
        before=active(root)
        # Validate both, never activate a damaged or unrecognized release.
        for v in versions:validate(root/'releases'/v,versions[v])
        if before==target:return
        q=root/('.current-'+secrets.token_hex(12))
        try:
            q.symlink_to('releases/'+target)
            os.replace(q,root/'current');syncdir(root)
        finally:
            if q.is_symlink():q.unlink()
        req(active(root)==target,'selection failed')
def status(root,versions):
    with locked(root):
        a=active(root)
        for v in versions:validate(root/'releases'/v,versions[v])
        return a
def snap(root):
    return {str(p.relative_to(root)):sha(p.read_bytes()) for p in root.rglob('*') if p.is_file() and not p.is_symlink()}
def selftest(versions,script):
    checks=[]
    def check(n,fn):
        try:fn();checks.append({'check':n,'status':'PASS'})
        except Exception as e:
            checks.append({'check':n,'status':'FAIL','error':type(e).__name__})
            raise
    def expect(fn):
        try:fn()
        except (ValueError,OSError):return
        raise AssertionError('expected refusal')
    def eq(a,b):req(a==b,'not equal')
    result={'status':'FAIL','checks':checks,'scope':'offline private rehearsal; no production, no native network'}
    try:
        with tempfile.TemporaryDirectory(prefix='epb6c-') as tmp:
            t=pathlib.Path(tmp);root=t/'managed';node=t/'node'
            check('01_install_two_pinned_releases',lambda:install(root,versions,initial='32'))
            check('02_baseline_active',lambda:eq(status(root,versions),'32'))
            check('03_no_overwrite',lambda:expect(lambda:install(root,versions)))
            check('04_real_node_init_in_external_directory',lambda:eq(call(root/'current','init',node).returncode,0))
            # Synthetic state marker; no blockchain is fabricated or claimed.
            (node/'data'/'cp33-test-marker').write_bytes(b'synthetic persistence test')
            before=snap(node)
            check('05_upgrade_actual_selector',lambda:choose(root,versions,'33'))
            check('06_public_identity_and_data_unchanged',lambda:(eq(status(root,versions),'33'),eq(snap(node),before),eq(call(root/'current','public',node).returncode,0)))
            check('07_same_runtime_and_consensus_bytes',lambda:eq({n:b for n,b in versions['32'].items() if n.startswith(('node/','discovery/'))},{n:b for n,b in versions['33'].items() if n.startswith(('node/','discovery/'))}))
            check('08_rollback_actual_selector',lambda:(choose(root,versions,'32'),eq(status(root,versions),'32'),eq(snap(node),before)))
            target=root/'releases/33/release.json';orig=target.read_bytes();target.write_bytes(b'{}')
            check('09_damaged_release_rejected_selection_preserved',lambda:(expect(lambda:choose(root,versions,'33')),eq(active(root),'32')))
            target.write_bytes(orig)
            target.chmod(0o644)
            check('10_insecure_mode_rejected',lambda:(expect(lambda:choose(root,versions,'33')),eq(active(root),'32')))
            target.chmod(0o600)
            q=root/'releases/33/foreign';q.symlink_to(node/'peer.key')
            check('11_foreign_symlink_rejected',lambda:(expect(lambda:choose(root,versions,'33')),eq(active(root),'32'),eq(snap(node),before)))
            q.unlink()
            q=root/'current';q.unlink();q.symlink_to(str(node))
            check('12_invalid_active_pointer_rejected',lambda:expect(lambda:choose(root,versions,'33')))
            q.unlink();q.symlink_to('releases/32')
            check('13_concurrent_manager_excluded',lambda: concurrency_check(root,versions,expect))
            check('14_reapply_and_verify_data_and_identity',lambda:(choose(root,versions,'33'),eq(status(root,versions),'33'),eq(snap(node),before),eq(call(root/'current','public',node).returncode,0)))
        result['status']='PASS'
    finally:
        tag=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'-'+secrets.token_hex(3)
        out=script.resolve().parent/('EPBTC_RESULTADOS_6C_'+tag+'.zip')
        data={'results.json':(json.dumps(result,indent=2)+'\n').encode(),'exit-code.txt':('0\n' if result['status']=='PASS' else '1\n').encode()}
        data['SHA256SUMS']=manifest(data)
        with zipfile.ZipFile(out,'x',zipfile.ZIP_DEFLATED) as z:
            for n,b in data.items():z.writestr(n,b)
        print(json.dumps(result),flush=True);print('ENVIA SOLO:',out,flush=True)
def concurrency_check(root,versions,expect):
    with locked(root):expect(lambda:choose(root,versions,'33'))
def main():
    os.umask(0o077)
    req(os.getuid()!=0,'run as ordinary user, not sudo')
    req(sys.platform=='linux' and platform.machine()=='x86_64','Linux x86_64 required')
    libc,v=platform.libc_ver();req(libc=='glibc' and tuple(map(int,v.split('.')[:2]))>=(2,38),'glibc >= 2.38 required')
    p=argparse.ArgumentParser(description='EPBTC CP33 offline managed rehearsal')
    m=p.add_mutually_exclusive_group(required=True)
    for opt in ('install','update','rollback','status','self-test'):m.add_argument('--'+opt,action='store_true')
    p.add_argument('--prefix',type=pathlib.Path,default=pathlib.Path.home()/'.local/opt/epbtc-rehearsal-managed')
    a=p.parse_args(sys.argv[2:])
    script=pathlib.Path(sys.argv[1]);versions=payload(script)
    if a.self_test:selftest(versions,script);return
    raw=a.prefix.expanduser().absolute();root=raw.parent.resolve()/raw.name
    req(root.name not in ('','.','..') and root!=pathlib.Path.home().resolve(),'invalid destination')
    if a.install:install(root,versions)
    elif a.update:choose(root,versions,'33')
    elif a.rollback:choose(root,versions,'32')
    print('EPBTC ENSAYO (SIN VALOR): CP'+status(root,versions),root/'current'/'epbtc')
if __name__=='__main__':
    try:main()
    except (Exception,KeyboardInterrupt) as e:print('EPBTC:',type(e).__name__,str(e),file=sys.stderr);sys.exit(1)
