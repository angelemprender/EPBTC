#!/usr/bin/env python3
"""EPBTC CP41: custodia previa al génesis, sin minería ni nodo."""
import argparse
import datetime
import hashlib
import json
import os
import pathlib
import secrets
import stat
import tempfile
import warnings
import getpass
import sys

import ceremony as C
import genesis as G
from segwit_addr import encode_segwit_address

ROLES = ("01", "02")
ECONOMIC = ("01", "02")
META = "ceremony.json"
SCHEMA = "epbtc-pre-genesis-credentials-v2"
BACKUP = "epbtc-role-backup-v2"
CANDIDATE = "pre-genesis-candidate"
TEST = "disposable-test"
ROOT = pathlib.Path(__file__).resolve().parent
os.umask(0o077)

def need(ok, msg):
    if not ok:
        raise RuntimeError(msg)

def clean(p):
    p = pathlib.Path(os.path.abspath(pathlib.Path(p).expanduser()))
    need(p.resolve() == p, "Ruta con enlace simbólico no permitida.")
    return p

def private(p, directory=False):
    s = p.lstat()
    need((stat.S_ISDIR(s.st_mode) if directory else stat.S_ISREG(s.st_mode))
         and s.st_uid == os.getuid() and not (s.st_mode & 0o077),
         "Se requiere propiedad local y permisos privados: " + p.name)
    if not directory:
        need(s.st_nlink == 1 and 0 < s.st_size <= 1024 * 1024,
             "Archivo inesperado: " + p.name)

def private_new(path):
    parent = clean(path.parent)
    need(parent.is_dir() and parent.stat().st_uid == os.getuid()
         and not parent.stat().st_mode & 0o022, "La carpeta padre debe existir, pertenecer al usuario y no ser modificable por terceros.")
    need(not path.exists() and not path.is_symlink(), "El destino ya existe; no se sobrescribe.")
    path.mkdir(mode=0o700); private(path, True)

def disjoint(*paths):
    need(len(set(paths)) == len(paths) and all(
         a not in b.parents and b not in a.parents for i,a in enumerate(paths) for b in paths[i+1:]),
         "El original y las copias deben estar en directorios separados, sin anidamiento.")
    need(all(not (p == ROOT or ROOT in p.parents or p in ROOT.parents) for p in paths),
         "No guardes secretos dentro del kit ni de sus carpetas padre.")

def safe_read(p):
    private(p)
    with p.open("rb") as f:
        v = f.read(1024 * 1024 + 1)
    need(0 < len(v) <= 1024 * 1024, "Tamaño de archivo incorrecto.")
    return v

def sha(data):
    return hashlib.sha256(data).hexdigest()

def json_read(p):
    return json.loads(safe_read(p))

def put(p, data):
    with p.open("xb") as f:
        f.write(data); f.flush(); os.fsync(f.fileno())
    private(p)

def put_json(p, d):
    put(p, (json.dumps(d, indent=2, ensure_ascii=False) + "\n").encode())

def role_files(root, roles):
    private(root, True)
    private(root / "public", True)
    private(root / "vaults", True)
    return {"public/role-"+r+".json": safe_read(C.public_path(root, r)) for r in roles} | {
        "vaults/role-"+r+".gpg": safe_read(C.vault_path(root, r)) for r in roles}

def scope_meta(root, roles, scope):
    docs = [json.loads(role_files(root, (r,))["public/role-"+r+".json"]) for r in roles]
    need(all(d.get("format") == "epbtc-role-public-v1" and d.get("role") == int(r)
             and d.get("suite") == 3 for r,d in zip(roles,docs)), "Documento de rol incorrecto.")
    need(len({d["ceremony"] for d in docs}) == 1, "Las credenciales pertenencen a ceremonias distintas.")
    for r,d in zip(roles,docs):
        need(d.get("reward_script") is not None, "Asignación económica inesperada.")
    return {"schema": SCHEMA, "scope": scope, "ceremony": docs[0]["ceremony"],
            "roles": list(roles), "genesis_mined": False, "public_launch": False}

def verify_source(root, scope):
    need({p.name for p in (root/"public").iterdir()} == {"role-01.json","role-02.json"} and {p.name for p in (root/"vaults").iterdir()} == {"role-01.gpg","role-02.gpg"}, "Solo se admiten dos credenciales económicas CP41.")
    meta = json_read(root / META)
    need(meta == scope_meta(root, ROLES, scope), "Metadatos de ceremonia incompatibles.")
    C.verify_set(root)
    docs = G.role_docs(root)
    state = bytes.fromhex(G.call("genesis-state", *G.paths(root)).decode().strip())
    need(state == G.state_independent(docs) and len(state) == 75, "Estado inicial inconsistente.")
    return meta, docs, state

def status(report, name, **extra):
    report["checks"].append({"check": name, "status": "PASS", **extra})
    print("PASS:", name, flush=True)

def export_group(source, dest, roles, scope):
    files = role_files(source, roles)
    meta = scope_meta(source, roles, scope)
    private_new(dest)
    (dest / "public").mkdir(mode=0o700)
    (dest / "vaults").mkdir(mode=0o700)
    for name, data in files.items():
        put(dest / name, data)
    need(role_files(dest, roles) == files and role_files(source, roles) == files,
         "La copia no coincide con el original o el original cambió.")
    put_json(dest / "manifest.json", {"schema": BACKUP, "scope": scope,
             "ceremony": meta["ceremony"], "roles": list(roles),
             "sha256": {n:sha(v) for n,v in sorted(files.items())}})

def verify_group(dest, roles, scope, password_for, report):
    mf = json_read(dest / "manifest.json")
    expected = role_files(dest, roles)
    meta = scope_meta(dest, roles, scope)
    need(mf == {"schema": BACKUP, "scope": scope, "ceremony": meta["ceremony"], "roles":list(roles),
                "sha256":{n:sha(v) for n,v in sorted(expected.items())}},
         "Manifiesto o contenido de respaldo alterado.")
    # No aceptar archivos de otros roles ni archivos adicionales.
    need({p.name for p in dest.iterdir()} == {"manifest.json","public","vaults"} and
         {p.name for p in (dest/"public").iterdir()} == {"role-"+r+".json" for r in roles} and
         {p.name for p in (dest/"vaults").iterdir()} == {"role-"+r+".gpg" for r in roles},
         "El respaldo contiene entradas inesperadas.")
    with C.gpg_home() as home:
        for r in roles:
            C.verify_public(C.public_path(dest,r))
            pw = password_for(r)
            C.decrypt_check(dest,r,pw,home)
            del pw
            status(report, "backup_role_"+r, integrity="PASS", identity="PASS", cryptographic_recovery="PASS")
    need(role_files(dest, roles) == expected, "El respaldo cambió durante la verificación.")
    return meta, expected

def rebuild_from_copies(econ, scope, password_for, report, restore_to=None):
    e, ef = verify_group(econ, ECONOMIC, scope, password_for, report)
    files = ef
    def materialize(out):
        private_new(out)
        (out/"public").mkdir(mode=0o700);(out/"vaults").mkdir(mode=0o700)
        for name,data in files.items():put(out/name,data)
        put_json(out / META, scope_meta(out, ROLES, scope))
        _,docs,state = verify_source(out, scope)
        put_json(out/"EPBTC_CREDENCIALES_PUBLICAS.json",{"format":"epbtc-role-set-v1","ceremony":e["ceremony"],
                 "warning":"Material público previo a génesis; no depositar fondos.", "roles":docs})
        return docs,state
    if restore_to is not None:
        docs,state = materialize(restore_to)
    else:
        with tempfile.TemporaryDirectory(prefix="epb-cp41-restoration-") as t:
            docs,state = materialize(pathlib.Path(t)/"restored")
    # Validar el perfil candidato sin minar: las claves se conservan, el timestamp definitivo se elegirá después.
    preview = G.profile(docs,state,"deployment-candidate",G.INITIAL_BITS,G.INITIAL_BITS,1766707202)
    addresses = G.addresses(preview,docs)["reward_addresses"]
    need(set(addresses)=={"01","02"} and addresses["01"]["address"]!=addresses["02"]["address"] and
         all(v["address"].startswith("epb1") for v in addresses.values()), "Direcciones de candidato incoherentes.")
    status(report,"independent_restoration_and_role_set",economic_destinations=2,protocol_authority=False)
    status(report,"candidate_profile_no_mining",difficulty_bits=G.INITIAL_BITS,genesis_reward_polym=0)
    return addresses

def password(role, confirm=False):
    label = {"01":"CREADOR", "02":"CUSTODIO"}[role]
    with warnings.catch_warnings():
        warnings.simplefilter("error",getpass.GetPassWarning)
        pw = getpass.getpass("Contraseña "+label+" (16+ caracteres): ")
        need(len(pw)>=16 and len(pw.encode("utf-8"))<=1024 and "\n" not in pw and "\r" not in pw,
             "Contraseña inválida; al menos 16 caracteres, máximo 1024 bytes, sin saltos.")
        if confirm:
            need(pw == getpass.getpass("Repite contraseña "+label+": "), "Las contraseñas no coinciden.")
    return pw

def generate(source, econ, scope, pw, password_for, report):
    disjoint(source,econ)
    for dest in (source,econ):
        need(not dest.exists() and not dest.is_symlink(), "Todos los destinos de generación deben ser nuevos.")
        parent=clean(dest.parent)
        need(parent.is_dir() and parent.stat().st_uid==os.getuid() and not parent.stat().st_mode & 0o022,
             "La carpeta padre debe existir, pertenecer al usuario y no ser modificable por terceros.")
    C.create(source,pw)
    put_json(source / META, scope_meta(source,ROLES,scope))
    verify_source(source,scope)
    status(report,"fresh_distinct_roles")
    export_group(source,econ,ECONOMIC,scope)
    status(report,"independent_encrypted_backup")
    # Nueva entrada de contraseñas al abrir las copias; ninguna clave sin cifrar se escribe a disco.
    return rebuild_from_copies(econ,scope,password_for,report)

def self_test(report):
    # Solo identidades aleatorias desechables. Nunca utiliza archivos del operador.
    with tempfile.TemporaryDirectory(prefix="epb-cp41-selftest-") as t:
        b = pathlib.Path(t); source=b/"source";econ=b/"economic"
        pws={r:secrets.token_urlsafe(32) for r in ROLES}
        generate(source,econ,TEST,pws,lambda r:pws[r],report)
        source.rename(b/"original-withheld")
        separate = {"checks":[]}
        rebuild_from_copies(econ,TEST,lambda r:pws[r],separate,b/"restored")
        # Comparar la copia restaurada sin utilizar la ruta original.
        need(role_files(b/"restored", ROLES) == role_files(b/"original-withheld", ROLES), "Restauración no exacta.")
        status(report,"restore_without_originals")
        for code,cb in [
          ("wrong_password_rejected",lambda:verify_group(econ,ECONOMIC,TEST,lambda r:secrets.token_urlsafe(32),{"checks":[]})),
          ("wrong_scope_rejected",lambda:verify_group(econ,ECONOMIC,CANDIDATE,lambda r:pws[r],{"checks":[]})),
          ("existing_destination_rejected",lambda:export_group(b/"restored",econ,ECONOMIC,TEST)),
          ("wrong_role_set_rejected",lambda:verify_group(econ,("01",),TEST,lambda r:pws[r],{"checks":[]}))]:
            try:cb()
            except (RuntimeError,ValueError,OSError):status(report,code)
            else:raise RuntimeError("Se aceptó una entrada incorrecta: "+code)
        # Alteración únicamente en un respaldo desechable.
        vault=C.vault_path(econ,"02");data=safe_read(vault);vault.write_bytes(data[:-1]+bytes([data[-1]^1]))
        try:verify_group(econ,ECONOMIC,TEST,lambda r:pws[r],{"checks":[]})
        except (RuntimeError,ValueError,OSError):status(report,"tampered_vault_rejected")
        else:raise RuntimeError("Se aceptó una bóveda alterada.")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="command",required=True)
    sub.add_parser("self-test",help="Prueba desechable, sin generar credenciales de candidato.")
    a=sub.add_parser("prepare",help="Generar credenciales de candidato offline y verificar el respaldo independiente.")
    a.add_argument("--source",type=pathlib.Path,required=True)
    a.add_argument("--economic-backup",type=pathlib.Path,required=True)
    a.add_argument("--confirm-local-credentials",action="store_true")
    b=sub.add_parser("backup",help="Exportar y verificar copias nuevas desde credenciales CP41 existentes.")
    b.add_argument("--source",type=pathlib.Path,required=True)
    b.add_argument("--economic-backup",type=pathlib.Path,required=True)
    v=sub.add_parser("verify",help="Verificar o restaurar usando solo respaldos independientes.")
    v.add_argument("--economic-backup",type=pathlib.Path,required=True)
    v.add_argument("--restore-to",type=pathlib.Path)
    args=p.parse_args()
    scope=TEST if args.command=="self-test" else CANDIDATE
    report={"schema":"epbtc-cp41-credential-verification-v1","scope":scope,
            "status":"FAIL","checks":[],"node_required":False,"genesis_mined":False,"plaintext_export":False}
    now=datetime.datetime.now().strftime("%Y%m%d-%H%M%S")+"-"+secrets.token_hex(3)
    dst=pathlib.Path.home()/("EPBTC_CP41_RESULTADOS_"+now+".json")
    try:
        need(sys.platform=="linux" and os.getuid()!=0,"Linux y usuario normal; no uses sudo.")
        G.check_hashes();status(report,"native_tool_integrity")
        if args.command=="self-test":self_test(report)
        else:
            need(sys.stdin.isatty(),"Usa una terminal interactiva propia.")
            econ=clean(args.economic_backup);disjoint(econ)
            if args.command=="prepare":
                need(args.confirm_local_credentials,"Usa --confirm-local-credentials solo para crear tu identidad de candidato real en tu equipo.")
                source=clean(args.source);disjoint(source,econ)
                print("Esto crea credenciales nuevas de candidato, NO génesis, NO fondos, NO nodo. No reutilices contraseñas de ensayo.")
                print("Dos direcciones fijas. No existe rol de autoridad ni sucesión.")
                pws={r:password(r,True) for r in ROLES}
                need(len(set(pws.values()))==2,"Utiliza una contraseña diferente para cada rol.")
                addresses=generate(source,econ,scope,pws,lambda r:password(r),report)
                pws.clear()
            elif args.command=="backup":
                source=clean(args.source);disjoint(source,econ);verify_source(source,scope)
                need(not econ.exists() ,"El destino ya existe.")
                export_group(source,econ,ECONOMIC,scope)
                status(report,"independent_encrypted_backup")
                addresses=rebuild_from_copies(econ,scope,lambda r:password(r),report)
            else:
                out=clean(args.restore_to) if args.restore_to else None
                if out:disjoint(econ,out);need(not out.exists(),"El destino de restauración existe.")
                addresses=rebuild_from_copies(econ,scope,lambda r:password(r),report,out)
            print("\nDirecciones públicas candidatas (solo en tu terminal; no depositar fondos):")
            print("CREADOR:",addresses["01"]["address"])
            print("CUSTODIO:",addresses["02"]["address"])
        report["status"]="PASS"
        print("\nPASS. No se minó génesis ni se inició ningún nodo.",flush=True)
    except (Exception,KeyboardInterrupt) as exc:
        report["error_type"]=type(exc).__name__
        # No incluir rutas, claves, direcciones ni mensajes arbitrarios en informe compartible.
        print("\nNO COMPLETADO:",str(exc) if isinstance(exc,RuntimeError) else type(exc).__name__,file=sys.stderr)
        print("No borres las credenciales existentes ni sobrescribas respaldos parciales. Usa backup con destinos nuevos.",file=sys.stderr)
    finally:
        put_json(dst,report)
        print("INFORME SIN DIRECCIONES NI CLAVES (compartible):",dst,flush=True)
    return 0 if report["status"]=="PASS" else 1

if __name__=="__main__":sys.exit(main())
