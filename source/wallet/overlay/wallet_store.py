"""Local encrypted custody for CP51. Never writes plaintext private keys."""
import base64, contextlib, fcntl, json, os, pathlib, re, shutil, stat, tempfile, subprocess
import epbtc_sdk as S
import wallet as W
import recovery_text as T

FORMAT='epbtc-wallet-recovery-v1'
PREFIX='EPBTC1.'
MAX_PUBLIC=65536
MAX_VAULT=65536
def require(ok,msg): S.need(ok,msg)
class RecoveryWriteError(ValueError):pass
def secure_dir(p):
    p=pathlib.Path(p).absolute()
    require(p==p.resolve(),'No se admiten enlaces simbólicos')
    if not p.exists(): p.mkdir(mode=0o700)
    W.private(p,True)
    return p
def read_private(p,limit):
    p=pathlib.Path(p);W.private(p)
    fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW)
    with os.fdopen(fd,'rb') as f:
        st=os.fstat(f.fileno())
        require(stat.S_ISREG(st.st_mode) and st.st_uid==os.getuid() and not st.st_mode&0o077 and st.st_nlink==1 and st.st_size<=limit,'Archivo no privado o excede el límite')
        b=f.read(limit+1);require(len(b)<=limit,'Archivo demasiado grande');return b
def read_external(p,limit):
    p=pathlib.Path(p).expanduser().absolute()
    require(p==p.resolve(),'Archivo con enlace simbólico no admitido')
    fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,'rb') as f:
        st=os.fstat(f.fileno())
        require(stat.S_ISREG(st.st_mode) and st.st_uid==os.getuid() and st.st_size<=limit,'Archivo no válido')
        b=f.read(limit+1);require(len(b)<=limit,'Archivo demasiado grande');return b
def canonical(doc):
    require(isinstance(doc,dict),'Documento público inválido')
    common={'format','suite','classical_public','pq_public'}
    required=(common|{'role','ceremony','ratification_sha256','reward_script','classical_proof','pq_proof'} if doc.get('format')=='epbtc-role-public-v1' else common|{'genesis','profile','script'})
    require(set(doc)==required,'Documento público tiene campos no permitidos')
    S.public_script(doc)
    return json.dumps(doc,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()
def code_from(vault):
    require(0<len(vault)<=MAX_VAULT,'Bóveda demasiado grande')
    return PREFIX+base64.urlsafe_b64encode(vault).decode().rstrip('=')
def vault_from(code):
    code=''.join(code.split())
    require(code.startswith(PREFIX) and 8<len(code)<=MAX_VAULT*2,'Código de recuperación no válido')
    s=code[len(PREFIX):]
    require(re.fullmatch(r'[A-Za-z0-9_-]+',s) is not None,'Código de recuperación no válido')
    try: vault=base64.b64decode(s+'='*((-len(s))%4),altchars=b'-_',validate=True)
    except Exception: raise ValueError('Código de recuperación no válido') from None
    require(code_from(vault)==code,'Código de recuperación no canónico')
    return vault
def atomic_write(p,b):
    p=pathlib.Path(p)
    fd,tmp=tempfile.mkstemp(dir=p.parent,prefix='.pending-')
    try:
        with os.fdopen(fd,'wb') as f:
            f.write(b);f.flush();os.fsync(f.fileno())
        os.replace(tmp,p)
        sync_dir(p.parent)
    finally:
        pathlib.Path(tmp).unlink(missing_ok=True)
def sync_dir(p):
    fd=os.open(p,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
def put(p,b):
    fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,'wb') as f:f.write(b);f.flush();os.fsync(f.fileno())
def origin(p):
    p=pathlib.Path(p).expanduser().absolute()
    require(p==p.resolve() and p!=S.ROOT and p not in S.ROOT.parents and S.ROOT not in p.parents,'Ruta externa sin enlaces requerida')
    W.private(p,True)
    require(set(x.name for x in p.iterdir())=={'public.json','vault.gpg'},'Carpeta debe contener exactamente public.json y vault.gpg. No se mueve información desconocida.')
    return p
class Store:
    def __init__(self,root=None):
        if root is None:
            home=pathlib.Path.home().resolve()
            local=home/'.local';local.mkdir(mode=0o700,exist_ok=True)
            data=local/'share';data.mkdir(mode=0o700,exist_ok=True)
            require(local==local.resolve() and data==data.resolve(),'Ruta de datos con enlaces no admitida')
            root=data/'epbtc-wallet'
        self.root=secure_dir(root)
        require(self.root!=S.ROOT and self.root not in S.ROOT.parents and S.ROOT not in self.root.parents,'Almacenamiento debe estar fuera del software')
        self.identities=secure_dir(self.root/'identities')
        self.index=self.root/'explorer.sqlite'
        self.recovery=secure_dir(self.root/'recovery')
        self.backups=secure_dir(self.root/'backups')
        self.config=secure_dir(self.root/'config')
        self.logs=secure_dir(self.root/'logs')
    @contextlib.contextmanager
    def lock(self):
        fd=os.open(self.root/'lock',os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
        try:
            st=os.fstat(fd);require(stat.S_ISREG(st.st_mode) and st.st_uid==os.getuid() and st.st_nlink==1 and not st.st_mode&0o077,'Bloqueo no privado')
            fcntl.flock(fd,fcntl.LOCK_EX);yield
        finally:os.close(fd)
    def path(self,doc):return self.identities/S.address(S.public_script(doc))
    def verify(self,p,pw):
        doc=W.pub(p);canonical(doc);private=read_private(p/'vault.gpg',MAX_VAULT)
        require(bool(private),'Bóveda vacía')
        d=W.unlock(p,pw);require(S.public_script(d)==S.public_script(doc),'Identidad privada no coincide')
        return doc
    def commit(self,stage,doc,watch=False):
        dst=self.path(doc)
        old=None
        if dst.exists() or dst.is_symlink():
            require(not dst.is_symlink() and (stage/'vault.gpg').is_file() and
                    set(x.name for x in W.private(dst,True).iterdir())=={'public.json','watch.json'} and
                    canonical(W.pub(dst))==canonical(doc),'Esta identidad ya está registrada; selecciona la existente')
            old=self.identities/('.watch-upgrade-'+os.urandom(8).hex())
        sync_dir(stage)
        if old:dst.rename(old)
        try:stage.rename(dst);sync_dir(self.identities)
        except BaseException:
            if old and not dst.exists():old.rename(dst)
            raise
        if old:shutil.rmtree(old)
        self.set_active(dst)
        return dst
    def stage(self):
        return pathlib.Path(tempfile.mkdtemp(prefix='.stage-',dir=self.identities))
    def create(self,pw,suite=3,lang=None):
        with self.lock():
            stage=self.stage()
            try:
                fresh=stage/'new';doc=W.create(fresh,suite,pw);self.verify(fresh,pw)
                for n in ('public.json','vault.gpg'):
                    with (fresh/n).open('rb') as f:os.fsync(f.fileno())
                dst=self.commit(fresh,doc)
                self.auto_recovery(dst,pw,lang,created=T.now())
                return dst
            finally:shutil.rmtree(stage)
    def import_code(self,doc,address,code,pw,lang=None,created=None):
        data=canonical(doc)
        require(S.address(S.public_script(doc))==address,'Seudónimo no coincide con la información pública')
        vault=vault_from(code)
        with self.lock():
            stage=self.stage()
            try:
                put(stage/'public.json',data);put(stage/'vault.gpg',vault)
                self.verify(stage,pw)
                dst=self.commit(stage,doc)
                self.auto_recovery(dst,pw,lang,created=created)
                return dst
            finally:
                if stage.exists():shutil.rmtree(stage)
    def import_backup(self,src,pw,lang=None):
        d=json.loads(read_external(src,MAX_PUBLIC+MAX_VAULT*2+4096))
        require(set(d)=={'format','genesis','profile','address','public','code'} and d['format']==FORMAT and d['genesis']==S.GEN and d['profile']==S.PROFILE,'Respaldo incompatible')
        return self.import_code(d['public'],d['address'],d['code'],pw,lang)
    def import_folder(self,src,pw,move=False,lang=None):
        src=origin(src)
        require(src!=self.root and self.root not in src.parents and src not in self.root.parents,'Selecciona una carpeta externa, no una identidad registrada')
        doc=self.verify(src,pw)
        public=read_private(src/'public.json',MAX_PUBLIC)
        vault=read_private(src/'vault.gpg',MAX_VAULT)
        with self.lock():
            stage=self.stage()
            try:
                put(stage/'public.json',public);put(stage/'vault.gpg',vault)
                self.verify(stage,pw);dst=self.commit(stage,doc)
                self.auto_recovery(dst,pw,lang)
            finally:
                if stage.exists():shutil.rmtree(stage)
            # Deliberately retain the original on all failures; only same-filesystem
            # rename is allowed for an explicitly confirmed move, no recursive deletion.
            if move:
                try:
                    origin(src)
                    require(read_private(src/'public.json',MAX_PUBLIC)==public and read_private(src/'vault.gpg',MAX_VAULT)==vault,'Origen cambió; copia conservada')
                    # Move original into a private retained migration backup, not destroy it.
                    backups=secure_dir(self.root/'migration-backups')
                    target=backups/(dst.name+'-'+os.urandom(6).hex())
                    require(not target.exists(),'Destino inesperado')
                    src.rename(target);sync_dir(backups);sync_dir(src.parent)
                    return dst,'Origen trasladado a respaldo cifrado interno; no eliminado.'
                except (OSError,ValueError):
                    return dst,'Identidad copiada y verificada; original conservado (no se pudo mover).'
            return dst,'Identidad copiada y verificada; original conservado.'
    def watch(self,doc,address):
        require(S.address(S.public_script(doc))==address,'Seudónimo no coincide')
        with self.lock():
            stage=self.stage()
            try:
                put(stage/'public.json',canonical(doc));put(stage/'watch.json',b'{"mode":"watch"}')
                return self.commit(stage,doc)
            finally:
                if stage.exists():shutil.rmtree(stage)
    def info(self,p,pw):
        doc=self.verify(p,pw)
        return {'format':FORMAT,'genesis':S.GEN,'profile':S.PROFILE,'address':S.address(S.public_script(doc)),'public':doc,'code':code_from(read_private(p/'vault.gpg',MAX_VAULT))}
    def export(self,p,pw,target):
        d=self.info(p,pw)
        target=pathlib.Path(target).expanduser().absolute()
        require(target==target.resolve() and not target.exists() and target.parent.is_dir(),'Elige archivo nuevo, sin enlaces')
        require((self.root not in target.parents or target.parent==self.backups) and S.ROOT not in target.parents,'Guarda el respaldo fuera de la instalación o en la carpeta backups')
        put(target,json.dumps(d,ensure_ascii=True,indent=2).encode());sync_dir(target.parent)
    def language(self):
        try:
            lang=json.loads(read_private(self.config/'language.json',128))['language']
            return lang if lang in ('es','en') else None
        except (OSError,ValueError,KeyError,TypeError):return None
    def set_language(self,lang):
        require(lang in ('es','en'),'Idioma no válido')
        atomic_write(self.config/'language.json',json.dumps({'language':lang}).encode())
    def recovery_path(self,p):
        require(p.parent==self.identities and p.name==S.address(S.public_script(W.pub(p))),'Identidad no administrada')
        return self.recovery/('EPBTC_RECUPERACION_'+p.name+'.txt')
    def save_recovery(self,p,pw,lang=None,created=None):
        # A previously registered identity needs its password before creating or refreshing this file.
        info=self.info(p,pw)
        path=self.recovery_path(p)
        if path.exists() or path.is_symlink():
            old,date=T.decode(read_private(path,T.MAX_TEXT))
            require(old==info,'El archivo de recuperación existente no coincide; consérvalo y usa un respaldo externo.')
            created=date or created
        atomic_write(path,T.encode(info,lang or self.language() or 'es',created))
        return path
    def auto_recovery(self,p,pw,lang=None,created=None):
        try:return self.save_recovery(p,pw,lang,created)
        except (OSError,ValueError) as e:
            raise RecoveryWriteError('La identidad ya quedó guardada. Selecciónala y exporta sus datos de recuperación.') from None
    def import_text(self,path,pw,lang=None):
        info,created=T.decode(read_external(path,T.MAX_TEXT))
        return self.import_code(info['public'],info['address'],info['code'],pw,lang,created)
    def copy_recovery(self,target,data):
        target=pathlib.Path(target).expanduser().absolute()
        require(target==target.resolve() and not target.exists() and target.parent.is_dir(),'Elige archivo nuevo, sin enlaces')
        require((self.root not in target.parents or target.parent==self.backups) and S.ROOT not in target.parents,'Guarda el respaldo fuera de la instalación o en la carpeta backups')
        put(target,data);sync_dir(target.parent)
    def export_text(self,p,pw,target,lang=None):
        # Export remains possible even if the automatic recovery file is damaged.
        info=self.info(p,pw)
        try:
            source=self.save_recovery(p,pw,lang)
            data=read_private(source,T.MAX_TEXT)
        except (OSError,ValueError):
            data=T.encode(info,lang or self.language() or 'es')
        self.copy_recovery(target,data)
    def private_keys(self,p,pw):
        # Only explicit local user authorization; never written to disk or sent to the node.
        doc=W.pub(p);canonical(doc)
        vault=read_private(p/'vault.gpg',MAX_VAULT)
        raw=bytearray()
        try:
            with W.home() as t,W.password_fd(pw) as fd:
                proc=subprocess.Popen(W.gpg(t,fd)+['--max-output','1024','--decrypt'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,pass_fds=(fd,))
                try:
                    # Feed the bounded encrypted blob using communicate; GnuPG integrity status
                    # is required before the native verifier sees any bytes.
                    out,_=proc.communicate(vault,timeout=30)
                    raw.extend(out);del out
                    require(proc.returncode==0 and len(raw)<=1024,'Contraseña incorrecta o bóveda no válida.')
                finally:W.stop(proc)
            # Native verification of the exact decrypted bytes before revealing either secret.
            result=subprocess.run([str(S.SIGNER),'verify-vault-pipe',str(p/'public.json')],input=raw,capture_output=True,timeout=30)
            require(result.returncode==0 and S.public_script(json.loads(result.stdout))==S.public_script(doc),'Identidad privada no coincide')
            suite=doc['suite']
            if raw[:8]==b'EPBWAL01':
                require(raw[8]==suite and raw[9:41]==bytes.fromhex(S.GEN) and raw[41:73]==bytes.fromhex(S.PROFILE),'Identidad privada no coincide')
                start=73
            elif raw[:8]==b'EPB5ROLE':
                require(suite==3 and len(raw)==106 and raw[8]==1 and raw[9]==doc.get('role') and raw[10:42]==bytes.fromhex(doc['ceremony']),'Identidad privada no coincide')
                start=42
            else:raise ValueError('Formato privado no válido')
            return {'classical':raw[start:start+32].hex(),'pq':raw[start+32:].hex()}
        finally:
            for i in range(len(raw)):raw[i]=0
    def entries(self):
        r=[]
        for p in sorted(self.identities.iterdir()):
            if p.name.startswith('.'):continue
            try:
                doc=W.pub(p);canonical(doc)
                require(p==self.path(doc),'Identidad no coincide')
                files={x.name for x in p.iterdir()}
                require(files in ({'public.json','vault.gpg'},{'public.json','watch.json'}),'Archivos de identidad inválidos')
                r.append(p)
            except (OSError,ValueError):continue
        return r
    def set_active(self,p):
        require(p.parent==self.identities and p.name==S.address(S.public_script(W.pub(p))),'Identidad no administrada')
        atomic_write(self.root/'active.json',json.dumps({'address':p.name}).encode())
    def active(self):
        try:
            a=json.loads(read_private(self.root/'active.json',256))['address']
            return next((p for p in self.entries() if p.name==a),None)
        except (OSError,ValueError,KeyError):return None
    def remember_node(self,path):
        p=self.root/'node.json'
        if path is None:p.unlink(missing_ok=True)
        else:atomic_write(p,json.dumps({'path':str(path)}).encode())
    def node(self):
        try:return pathlib.Path(json.loads(read_private(self.root/'node.json',8192))['path'])
        except (OSError,ValueError,KeyError):return None
