"""Embedded installer body. Only exact rehearsal package; no root or network."""
import argparse, base64, hashlib, io, json, os, pathlib, platform, re, shutil, signal, stat, subprocess, sys, tempfile, zipfile

def req(ok,reason):
    if not ok:raise ValueError(reason)
def sha(b):return hashlib.sha256(b).hexdigest()
def read_payload(script,digest,names):
    with script.open('rb') as f:
        for line in f:
            if line.strip()==b'# EPB6_PAYLOAD':break
        else:raise ValueError("payload missing")
        buf=bytearray()
        for line in f:
            if line.strip()==b'EPB6_END':break
            buf.extend(line.strip())
        else:raise ValueError("payload incomplete")
    raw=base64.b64decode(buf,validate=True);req(sha(raw)==digest,'payload hash mismatch')
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        req(sorted(z.namelist())==names,'unexpected package')
        files={n:z.read(n) for n in names}
    req(all(not pathlib.PurePosixPath(n).is_absolute() and '..' not in pathlib.PurePosixPath(n).parts and str(pathlib.PurePosixPath(n))==n for n in names),'invalid path')
    expected={k:sha(v) for k,v in files.items() if k!='SHA256SUMS'}
    req(files['SHA256SUMS'].decode()==''.join(expected[k]+'  '+k+'\n' for k in sorted(expected)),'invalid manifest')
    return files
def exact_tree(root,files):
    req(root.is_dir() and not root.is_symlink(),'installation absent or symlink')
    req(root.stat().st_uid==os.getuid(),'installation not owned by current user')
    dirs=set()
    for n in files:
        for p in pathlib.PurePosixPath(n).parents:
            if str(p)!='.':dirs.add(str(p))
    actual=set();actual_dirs=set()
    for base,sub,names in os.walk(root,followlinks=False):
        for n in sub+names:
            p=pathlib.Path(base)/n;req(not p.is_symlink(),'symlink in installation')
            rel=str(p.relative_to(root))
            if n in sub:actual_dirs.add(rel)
            else:
                req(p.is_file() and rel in files,'unexpected file: '+rel)
                req(sha(p.read_bytes())==sha(files[rel]),'modified file: '+rel);actual.add(rel)
    req(actual==set(files) and actual_dirs==dirs,'unexpected entries')
def command(root,*args):
    return subprocess.run([str(root/'epbtc'),*map(str,args)],capture_output=True,text=True,timeout=25)
def install(dest,files,execs):
    req(not os.path.lexists(dest),'destination already exists; not overwritten')
    dest.parent.mkdir(parents=True,exist_ok=True)
    req(dest.parent.stat().st_uid==os.getuid() and not (dest.parent.stat().st_mode & 0o022),'installation parent must be owned and not writable by other users')
    with tempfile.TemporaryDirectory(prefix='.epbtc-install-',dir=dest.parent) as t:
        stage=pathlib.Path(t)/'release';stage.mkdir(mode=0o700)
        for n,data in files.items():
            p=stage/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data);p.chmod(0o700 if n in execs else 0o600)
        exact_tree(stage,files)
        q=command(stage,'verify')
        req(q.returncode==0,'node validation failed: '+q.stderr[:240])
        req(not os.path.lexists(dest),'destination appeared; not overwritten')
        os.rename(stage,dest)
def uninstall(dest,files):
    exact_tree(dest,files)
    req(dest.resolve()!=pathlib.Path.home().resolve(),'refusing home directory')
    # No recursive removal unless every entry matches the known package.
    shutil.rmtree(dest)

def selftest(files,execs,mode):
    import datetime,secrets
    name,label={'gui':('test-7b-gui.py','7B_GUI'),'network':('test-7c.py','7C'),'migration':('test-7d.py','7D')}[mode]
    with tempfile.TemporaryDirectory(prefix='epb7d-') as t:
        dest=pathlib.Path(t)/'installed'
        install(dest,files,execs)
        q=subprocess.Popen([sys.executable,'-B',str(dest/'test'/name),'--package',str(dest)],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,start_new_session=True)
        timed_out=False
        try:out,err=q.communicate(timeout=600 if mode=='gui' else 2400)
        except (subprocess.TimeoutExpired,KeyboardInterrupt):
            timed_out=True;q.terminate()
            try:out,err=q.communicate(timeout=150)
            except subprocess.TimeoutExpired:q.kill();out,err=q.communicate()
        print(out,end='',flush=True)
        if err:print(err,file=sys.stderr,flush=True)
        try:result=json.loads(out.splitlines()[-1])
        except (ValueError,IndexError):result={'status':'FAIL','error':'missing result'}
        if timed_out:result['status']='FAIL';result['error']='interruption or timeout'
        # Only structured observations, not raw logs, wallets, cookies or node state.
        tag=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'-'+secrets.token_hex(3)
        path=pathlib.Path(sys.argv[1]).resolve().parent/('EPBTC_RESULTADOS_'+label+'_'+tag+'.zip')
        data={'results.json':(json.dumps(result,indent=2)+'\n').encode(),'exit-code.txt':(str(q.returncode)+'\n').encode()}
        data['SHA256SUMS']=''.join(sha(data[n])+'  '+n+'\n' for n in sorted(data)).encode()
        with zipfile.ZipFile(path,'x',zipfile.ZIP_DEFLATED) as z:
            for n,b in data.items():z.writestr(n,b)
        print('ENVIA SOLO:',path,flush=True)
        uninstall(dest,files)
        req(q.returncode==0 and result.get('status')=='PASS',label+' test incomplete or failed')
def crypto_only(files,execs):
    # Temporary extract only two known files, no Core or node initialization.
    import datetime,secrets
    with tempfile.TemporaryDirectory(prefix='epb7d-crypto-') as t:
        root=pathlib.Path(t)
        for n in ('lab/crypto-lab.py','lab/bin/epb-crypto-benchmark-rehearsal'):
            path=root/n;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(files[n])
            path.chmod(0o700 if n in execs else 0o600)
        q=subprocess.run([sys.executable,'-B',str(root/'lab/crypto-lab.py')],capture_output=True,text=True,timeout=660)
        try:result=json.loads(q.stdout)
        except (ValueError,IndexError):result={'status':'FAIL','error':'missing result'}
        print(json.dumps(result,indent=2),flush=True)
        tag=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'-'+secrets.token_hex(3)
        path=pathlib.Path(sys.argv[1]).resolve().parent/('EPBTC_RESULTADOS_7D_CRYPTO_'+tag+'.zip')
        data={'results.json':(json.dumps(result,indent=2)+'\n').encode(),'exit-code.txt':(str(q.returncode)+'\n').encode()}
        data['SHA256SUMS']=''.join(sha(data[n])+'  '+n+'\n' for n in sorted(data)).encode()
        with zipfile.ZipFile(path,'x',zipfile.ZIP_DEFLATED) as z:
            for n,b in data.items():z.writestr(n,b)
        print('ENVIA SOLO:',path,flush=True)
        req(q.returncode==0 and result.get('status')=='PASS','provider measurement incomplete')
def main():
    os.umask(0o077)
    req(sys.platform=='linux' and platform.machine()=='x86_64','Linux x86_64 required')
    libc,version=platform.libc_ver()
    a=argparse.ArgumentParser(description='EPBTC private rehearsal only, no value')
    mode=a.add_mutually_exclusive_group(required=True)
    mode.add_argument('--install',action='store_true');mode.add_argument('--uninstall',action='store_true');mode.add_argument('--self-test',action='store_true');mode.add_argument('--gui-test',action='store_true');mode.add_argument('--network-test',action='store_true');mode.add_argument('--crypto-only',action='store_true')
    a.add_argument('--prefix',type=pathlib.Path,default=pathlib.Path.home()/'.local/opt/epbtc-rehearsal-7d')
    opt=a.parse_args(sys.argv[2:])
    files=read_payload(pathlib.Path(sys.argv[1]),PAYLOAD_SHA,PAYLOAD_NAMES)
    if opt.crypto_only:
        req(libc=='glibc' and tuple(map(int,version.split('.')[:2]))>=(2,34),'glibc >= 2.34 required for crypto-only')
        crypto_only(files,EXEC_NAMES);return
    req(os.getuid()!=0,'run as ordinary user, not sudo')
    req(libc=='glibc' and tuple(map(int,version.split('.')[:2]))>=(2,38),'glibc >= 2.38 required')
    if opt.self_test or opt.gui_test or opt.network_test:
        selftest(files,EXEC_NAMES,'gui' if opt.gui_test else 'network' if opt.network_test else 'migration');return
    # Resolve parent but not the final component (to reject a symlink destination).
    raw=opt.prefix.expanduser().absolute();dest=raw.parent.resolve()/raw.name
    req(dest.name not in ('','.','..'),'invalid installation destination')
    if opt.install:
        install(dest,files,EXEC_NAMES)
        print('INSTALADO (ENSAYO, SIN VALOR):',dest/'epbtc')
    else:
        uninstall(dest,files);print('RETIRADO: datos de nodos separados no modificados')
if __name__=='__main__':
    try:main()
    except (Exception,KeyboardInterrupt) as e:print('EPBTC:',type(e).__name__,str(e),file=sys.stderr);sys.exit(1)
