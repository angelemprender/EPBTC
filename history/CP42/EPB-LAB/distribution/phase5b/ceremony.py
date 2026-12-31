#!/usr/bin/env python3
"""EPBTC offline role credential ceremony. No node, RPC, network or wallet transaction."""
import argparse, datetime, getpass, hashlib, json, os, pathlib, secrets
import shutil, subprocess, sys, tempfile, zipfile
from contextlib import contextmanager
ROOT=pathlib.Path(__file__).resolve().parent
BIN=ROOT/"bin/epb-role-ceremony"
ROLES=("01","02")
os.umask(0o077)
def check_hash():
    expected=(ROOT/"bin/SHA256SUMS").read_text().split()[0]
    if hashlib.sha256(BIN.read_bytes()).hexdigest()!=expected:
        raise RuntimeError("Integridad del ejecutable incorrecta")
def run(*cmd, data=None, ok=True, timeout=30):
    p=subprocess.run([str(x) for x in cmd],input=data,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=timeout)
    if ok and p.returncode: raise RuntimeError("Operación de credenciales rechazada")
    return p
def public_path(root,r):return root/"public"/("role-"+r+".json")
def vault_path(root,r):return root/"vaults"/("role-"+r+".gpg")
def verify_public(p):run(BIN,"verify-public",p)
def verify_set(root):run(BIN,"verify-set",*[public_path(root,r) for r in ROLES])
@contextmanager
def gpg_home():
    if not shutil.which("gpg") or not shutil.which("gpgconf"):
        raise RuntimeError("Se requiere GnuPG local (gpg y gpgconf).")
    with tempfile.TemporaryDirectory(prefix="epb5a-gnupg-") as t:
        try:yield t
        finally:
            try:subprocess.run(["gpgconf","--homedir",t,"--kill","gpg-agent"],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=10)
            except (OSError,subprocess.TimeoutExpired):pass
def get_password(role,confirm=True):
    p=getpass.getpass("Contraseña de custodia del rol "+role+": ")
    if len(p)<16 or len(p.encode())>1024 or "\n" in p or "\r" in p:
        raise RuntimeError("Usa una contraseña larga (al menos 16 caracteres), sin saltos de línea.")
    if confirm and p!=getpass.getpass("Repite contraseña del rol "+role+": "):
        raise RuntimeError("Las contraseñas no coinciden.")
    return p
def gpg_command(home,fd):
    return ["gpg","--no-options","--homedir",home,"--batch","--no-tty",
            "--pinentry-mode","loopback","--no-symkey-cache","--passphrase-fd",str(fd)]
@contextmanager
def password_fd(password):
    b=password.encode()
    if not b or len(b)>1024 or b"\n" in b or b"\r" in b:raise RuntimeError("Contraseña no válida")
    r,w=os.pipe()
    try:
        with os.fdopen(w,"wb") as f:f.write(b+b"\n")
        yield r
    finally:os.close(r)
def stop(p):
    if p is not None and p.poll() is None:
        p.kill();p.wait()
def encrypt_role(root,role,challenge,password,home):
    pub=public_path(root,role);vault=vault_path(root,role)
    p=q=None
    try:
        p=subprocess.Popen([str(BIN),"generate-pipe",role,challenge,str(pub)],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
        with password_fd(password) as fd:
            q=subprocess.Popen(gpg_command(home,fd)+["--symmetric","--cipher-algo","AES256","--s2k-mode","3","--s2k-digest-algo","SHA512","--s2k-count","65011712","--compress-algo","none","--output",str(vault)],stdin=p.stdout,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,pass_fds=(fd,))
            p.stdout.close()
            _,err=q.communicate(timeout=90);p.wait(timeout=15)
            if p.returncode or q.returncode:raise RuntimeError("GnuPG no pudo cifrar el rol "+role+"; verifica el agente local. No se guardarán claves sin cifrar.")
        vault.chmod(0o600);verify_public(pub)
    finally:stop(q);stop(p)
def decrypt_check(root,role,password,home):
    p=q=None
    try:
        with password_fd(password) as fd:
            p=subprocess.Popen(gpg_command(home,fd)+["--decrypt",str(vault_path(root,role))],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,pass_fds=(fd,))
            q=subprocess.Popen([str(BIN),"verify-vault-pipe",str(public_path(root,role))],stdin=p.stdout,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
            p.stdout.close()
            out,_=q.communicate(timeout=90);p.wait(timeout=15)
            if p.returncode or q.returncode or out.strip()!=b"VALID":
                raise RuntimeError("Descifrado/verificación rechazado para rol "+role)
    finally:stop(q);stop(p)
def create(root,passwords):
    root.mkdir(mode=0o700)
    # El directorio es nuevo, nunca se sobrescribe un vault previo.
    try:
        (root/"public").mkdir(mode=0o700);(root/"vaults").mkdir(mode=0o700)
        challenge=secrets.token_hex(32)
        with gpg_home() as home:
            for r in ROLES:
                encrypt_role(root,r,challenge,passwords[r],home)
                decrypt_check(root,r,passwords[r],home)
        verify_set(root)
        d={"format":"epbtc-role-set-v1","ceremony":challenge,
           "warning":"Material público para preparar un futuro génesis. No son direcciones utilizables en Bitcoin ni en CP23. No enviar fondos.",
           "roles":[json.loads(public_path(root,r).read_bytes()) for r in ROLES]}
        (root/"EPBTC_CREDENCIALES_PUBLICAS.json").write_text(json.dumps(d,indent=2)+"\n")
    except BaseException:
        # Solo archivos de esta creación fallida; nunca borrar una ceremonia que ya existía.
        shutil.rmtree(root)
        raise
def core_test():
    rows=[]
    def ck(x,n):
        if not x:raise RuntimeError(n)
        rows.append(n)
    with tempfile.TemporaryDirectory(prefix="epb5a-core-public-") as t:
        root=pathlib.Path(t);(root/"public").mkdir()
        challenge=secrets.token_hex(32);envelopes={};docs={}
        for r in ROLES:
            # Credenciales desechables: material de prueba en memoria, jamás escrito a disco.
            p=run(BIN,"generate-pipe",r,challenge,public_path(root,r))
            envelopes[r]=p.stdout;docs[r]=json.loads(public_path(root,r).read_bytes())
            verify_public(public_path(root,r))
            run(BIN,"verify-vault-pipe",public_path(root,r),data=p.stdout)
        ck(True,"2 pares híbridos aleatorios, pruebas de posesión y recuperación por pipe")
        ck(all(len(v)==106 for v in envelopes.values()) and len(set(envelopes.values()))==2,"Dos envolturas independientes y acotadas")
        verify_set(root);ck(True,"Conjunto de roles 01/02 coherente")
        ck(docs["01"]["reward_script"] and docs["02"]["reward_script"] and docs["01"]["reward_script"]!=docs["02"]["reward_script"],"Dos destinos económicos exclusivos")
        for label,change in [
            ("rol cambiado",lambda d:d.update(role=2)),
            ("ceremonia cambiada",lambda d:d.update(ceremony=secrets.token_hex(32))),
            ("firma clásica alterada",lambda d:d.update(classical_proof="00"*64)),
            ("firma PQ alterada",lambda d:d.update(pq_proof="00"*4627)),
            ("script alterado",lambda d:d.update(reward_script="00")),
            ("perfil económico ajeno",lambda d:d.update(ratification_sha256="00"*32)),
            ("campo desconocido",lambda d:d.update(unknown=True))]:
            v=dict(docs["01"]);change(v);fake=root/"fake.json";fake.write_text(json.dumps(v))
            ck(run(BIN,"verify-public",fake,ok=False).returncode!=0,"Rechaza "+label)
        ck(run(BIN,"verify-vault-pipe",public_path(root,"02"),data=envelopes["01"],ok=False).returncode!=0,"Rechaza bóveda de otro rol")
        ck(run(BIN,"verify-vault-pipe",public_path(root,"01"),data=envelopes["01"][:-1],ok=False).returncode!=0,"Rechaza envoltura truncada")
        ck(run(BIN,"verify-set",public_path(root,"01"),public_path(root,"01"),ok=False).returncode!=0,"Rechaza conjunto con rol duplicado")
        ck(run(BIN,"generate-pipe","03",challenge,public_path(root,"03"),ok=False).returncode!=0 and not public_path(root,"03").exists(),"Rol 03 eliminado")
        before=public_path(root,"01").read_bytes()
        ck(run(BIN,"generate-pipe","01",challenge,public_path(root,"01"),ok=False).returncode!=0 and public_path(root,"01").read_bytes()==before,"No sobrescribe identidad existente")
    return rows
def lab_test(out_dir):
    result=out_dir/("EPBTC_RESULTADOS_5A_"+datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")+"-"+secrets.token_hex(3))
    result.mkdir(mode=0o700);rows=[];status="FAIL";error=None
    try:
        for n in core_test():rows.append({"check":n,"status":"PASS"})
        with tempfile.TemporaryDirectory(prefix="epb5a-lab-") as t:
            root=pathlib.Path(t)/"disposable";pw={r:secrets.token_urlsafe(32) for r in ROLES}
            create(root,pw)
            rows.append({"check":"Tres bóvedas GnuPG cifradas y recuperadas","status":"PASS"})
            with gpg_home() as home:
                for r in ROLES:decrypt_check(root,r,pw[r],home)
                rows.append({"check":"Reapertura independiente de las dos bóvedas","status":"PASS"})
                try:decrypt_check(root,"01",secrets.token_urlsafe(32),home)
                except RuntimeError:rows.append({"check":"Contraseña incorrecta rechazada","status":"PASS"})
                else:raise RuntimeError("Contraseña incorrecta aceptada")
            # No se conserva ninguna bóveda, contraseña o clave de este ensayo.
        status="PASS"
    except (Exception,KeyboardInterrupt) as e:error=str(e) or "Interrumpido"
    (result/"results.json").write_text(json.dumps({"status":status,"checks":rows,"error":error,"scope":"5A credenciales desechables, no valor, no génesis"},indent=2,ensure_ascii=False)+"\n")
    (result/"exit-code.txt").write_text("0\n" if status=="PASS" else "1\n")
    (result/"SHA256SUMS").write_text("".join(hashlib.sha256(p.read_bytes()).hexdigest()+"  "+p.name+"\n" for p in sorted(result.iterdir()) if p.is_file()))
    zpath=result.with_suffix(".zip")
    with zipfile.ZipFile(zpath,"w",zipfile.ZIP_DEFLATED) as z:
        for p in sorted(result.iterdir()):z.write(p,result.name+"/"+p.name)
    print(status,"|",len(rows),"comprobaciones aprobadas",flush=True)
    if error:print(error)
    print("ENVÍA SOLO:",zpath)
    return 0 if status=="PASS" else 1
def main():
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest="command",required=True)
    sub.add_parser("test-core")
    test=sub.add_parser("test");test.add_argument("--results",type=pathlib.Path,default=ROOT)
    gen=sub.add_parser("create");gen.add_argument("--out",type=pathlib.Path,required=True)
    rec=sub.add_parser("recover-check");rec.add_argument("--out",type=pathlib.Path,required=True)
    a=p.parse_args();check_hash()
    if a.command=="test-core":
        rows=core_test();print(json.dumps({"status":"PASS","checks":rows},indent=2,ensure_ascii=False));return 0
    if a.command=="test":return lab_test(a.results.resolve())
    root=a.out.expanduser().resolve()
    if a.command=="create":
        if root.exists():raise RuntimeError("Directorio existente: no se sobrescribe.")
        print("Preparación de credenciales. No son direcciones de red activa. Guarda cada contraseña y bóveda en respaldos seguros.")
        pw={r:get_password(r) for r in ROLES};create(root,pw)
        print("Exportación pública:",root/"EPBTC_CREDENCIALES_PUBLICAS.json")
        print("Las bóvedas y contraseñas nunca deben enviarse. No depositar fondos.")
    elif a.command=="recover-check":
        verify_set(root)
        with gpg_home() as h:
            for r in ROLES:decrypt_check(root,r,get_password(r,False),h)
        print("PASS: las dos bóvedas coinciden con las credenciales públicas.")
    return 0
if __name__=="__main__":
    try:sys.exit(main())
    except (Exception,KeyboardInterrupt) as e:print("EPBTC 5A:",str(e) or "Interrumpido",file=sys.stderr);sys.exit(1)
