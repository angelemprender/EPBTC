"""Embedded installer body. Only exact rehearsal package; no root or network."""
import argparse, base64, hashlib, io, json, os, pathlib, platform, re, shutil, stat, subprocess, sys, tempfile, zipfile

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

def selftest(files,execs):
    out=[]
    def ck(ok,name):
        req(ok,name);out.append(name);print('PASS',name,flush=True)
    def refuses(fn):
        try:fn()
        except (ValueError,OSError):return True
        return False
    with tempfile.TemporaryDirectory(prefix='epb6-') as t:
        p=pathlib.Path(t);dest=p/'install with spaces';data=p/'persist'
        ck('node/test-tools/epb-4b3b-fixture' not in files and not any('test-tools/' in n or 'peer.key' in n for n in files),'01_paquete_sin_claves_ni_firmador_de_fixture')
        install(dest,files,execs)
        ck(dest.is_dir() and command(dest,'verify').returncode==0,'02_instalacion_real_verificada')
        ck(all(stat.S_IMODE((dest/n).stat().st_mode)==(0o700 if n in execs else 0o600) for n in files),'03_permisos_de_instalacion')
        ck(refuses(lambda:install(dest,files,execs)),'04_no_sobrescribe_instalacion_existente')
        ck(command(dest,'init',dest/'no-data').returncode!=0 and not (dest/'no-data').exists(),'05_impide_datos_dentro_del_paquete')
        q=command(dest,'init',data)
        ck(q.returncode==0 and (data/'peer.key').is_file() and stat.S_IMODE((data/'peer.key').stat().st_mode)==0o600,'06_identidad_local_persistente_en_directorio_separado')
        pub=command(dest,'public',data)
        ck(pub.returncode==0 and set(json.loads(pub.stdout))=={'classical','pq'},'07_exportacion_solo_publica')
        key=sha((data/'peer.key').read_bytes());doc=dest/'LEEME.md';original=doc.read_bytes()
        doc.write_bytes(original+b'\nmodified')
        ck(command(dest,'verify').returncode!=0 and refuses(lambda:uninstall(dest,files)) and dest.is_dir(),'08_detecta_alteracion_y_no_borra')
        doc.write_bytes(original);extra=dest/'unexpected-data';extra.write_text('keep')
        ck(refuses(lambda:uninstall(dest,files)) and extra.read_text()=='keep','09_preserva_archivos_no_pertenecientes_al_paquete')
        extra.unlink()
        uninstall(dest,files)
        ck(not dest.exists() and sha((data/'peer.key').read_bytes())==key,'10_retirada_del_software_preserva_datos')
        install(dest,files,execs)
        ck(command(dest,'public',data).stdout==pub.stdout and sha((data/'peer.key').read_bytes())==key,'11_reinstalacion_conserva_identidad')
        uninstall(dest,files)
        ck(not dest.exists() and data.exists(),'12_limpieza_sin_tocar_el_directorio_del_nodo')
    print(json.dumps({'status':'PASS','checks':out,'count':len(out),'scope':'installation; no live network'},ensure_ascii=False),flush=True)
def main():
    os.umask(0o077)
    req(os.getuid()!=0,'run as ordinary user, not sudo')
    req(sys.platform=='linux' and platform.machine()=='x86_64','Linux x86_64 required')
    libc,version=platform.libc_ver()
    req(libc=='glibc' and tuple(map(int,version.split('.')[:2]))>=(2,38),'glibc >= 2.38 required')
    a=argparse.ArgumentParser(description='EPBTC private rehearsal only, no value')
    mode=a.add_mutually_exclusive_group(required=True)
    mode.add_argument('--install',action='store_true');mode.add_argument('--uninstall',action='store_true');mode.add_argument('--self-test',action='store_true')
    a.add_argument('--prefix',type=pathlib.Path,default=pathlib.Path.home()/'.local/opt/epbtc-rehearsal')
    opt=a.parse_args(sys.argv[2:])
    files=read_payload(pathlib.Path(sys.argv[1]),PAYLOAD_SHA,PAYLOAD_NAMES)
    if opt.self_test:selftest(files,EXEC_NAMES);return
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
