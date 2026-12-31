#!/usr/bin/env python3
"""Respaldo y prueba de restauración de tres billeteras EPBTC 7E (solo ensayo).
No utiliza RPC, no inicia/detiene el nodo, no firma ni transmite transacciones.
No recibe contraseñas; el CLI local verificado las solicita directamente.
"""
import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path
import secrets
import stat
import subprocess
import sys

ROLES = {"creator": 1, "custodian": 2, "miner": None}
FILES = ("public.json", "vault.gpg")
SCHEMA = "epbtc-7e-wallet-backup-v1"

def need(condition, message):
    if not condition:
        raise RuntimeError(message)

def clean(path):
    p = Path(os.path.abspath(path.expanduser()))
    need(p.resolve() == p, "No se admiten rutas con enlaces simbólicos.")
    return p

def private(path, dir=False):
    s = path.lstat()
    need((stat.S_ISDIR(s.st_mode) if dir else stat.S_ISREG(s.st_mode))
         and s.st_uid == os.getuid() and not s.st_mode & 0o077,
         "Se requiere archivo/directorio propio, privado y sin enlaces: " + path.name)
    if not dir:
        need(s.st_nlink == 1 and 0 < s.st_size <= 1024 * 1024,
             "Archivo inesperado, enlace duro o tamaño excesivo: " + path.name)

def digest(data):
    return hashlib.sha256(data).hexdigest()

def snapshot(folder):
    private(folder, True)
    data = {}
    for name in FILES:
        p = folder / name
        private(p)
        with p.open("rb") as f:
            data[name] = f.read(1024 * 1024 + 1)
        need(0 < len(data[name]) <= 1024 * 1024, "Tamaño inesperado: " + name)
    return data

def make_private(path, data):
    with path.open("xb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    private(path)

def write_json(path, value):
    make_private(path, (json.dumps(value, indent=2, ensure_ascii=False) + "\n").encode())

def cli(runtime, action, wallet):
    p = subprocess.run([str(runtime / "epbtc"), "wallet", action, "--wallet", str(wallet)],
                       stdout=subprocess.PIPE, timeout=300, check=False)
    need(p.returncode == 0, f"CLI local rechazó {action}; verifica contraseña, versión y archivos.")
    return json.loads(p.stdout)

def wallet_identity(runtime, folder, role):
    data = snapshot(folder)
    doc = json.loads(data["public.json"])
    if role is not None:
        need(doc.get("format") == "epbtc-role-public-v1" and doc.get("role") == role,
             "El documento no corresponde al rol económico esperado.")
    else:
        need(doc.get("format") == "epbtc-wallet-public-v1",
             "La identidad de minería debe ser independiente y no un rol económico.")
    a = cli(runtime, "address", folder)
    need(a.get("address", "").startswith("epbrehearsal1"),
         "Este instrumento solo acepta direcciones de ensayo epbrehearsal.")
    return a["address"], data

def choose_workspace(explicit, verify_only):
    if explicit:
        return clean(explicit)
    def valid(p):
        return ((p / "runtime/epbtc").is_file() and
                (p / "runtime/node/public/reward-addresses.json").is_file() and
                (verify_only or all((p/"wallets"/n/"vault.gpg").is_file() for n in ROLES)))
    options = sorted(p for p in Path.home().glob("epb7e-test-*") if valid(p))
    if len(options) != 1:
        if options:
            print("Hay varios ensayos. Selecciona uno con --workspace:")
            for p in options:
                print(" ", p)
        raise RuntimeError("No se pudo escoger de forma inequívoca el workspace 7E. Indica --workspace.")
    return clean(options[0])

def runtime_info(workspace):
    runtime = clean(workspace / "runtime")
    need((runtime / "epbtc").is_file() and os.access(runtime / "epbtc", os.X_OK),
         "No está disponible el runtime 7E compilado.")
    public = runtime / "node/public"
    # El wrapper epbtc verifica el manifiesto completo en cada llamada de wallet.
    reward = json.loads((public / "reward-addresses.json").read_text())["reward_addresses"]
    genesis = json.loads((public / "genesis.json").read_text())["genesis"]
    need(all(reward[f"{r:02}"]["address"].startswith("epbrehearsal1") for r in (1, 2)),
         "No se permite operar con la red definitiva.")
    return runtime, reward, genesis

def check_role_address(address, role, reward):
    if role is not None:
        need(address == reward[f"{role:02}"]["address"],
             "La dirección del rol no coincide con la asignación del génesis de ensayo.")

def verify_backup(runtime, reward, genesis, backup, report):
    private(backup, True)
    private(backup / "manifest.json")
    manifest = json.loads((backup / "manifest.json").read_text())
    need(manifest.get("schema") == SCHEMA and manifest.get("genesis") == genesis
         and set(manifest.get("wallets", {})) == set(ROLES), "Manifiesto de respaldo incompatible.")
    seen = set()
    for name, role in ROLES.items():
        print("\nVerificando copia independiente: " + name.upper(), flush=True)
        folder = backup / name
        addr, data = wallet_identity(runtime, folder, role)
        info = manifest["wallets"][name]
        need(addr == info["address"] and addr not in seen, "La identidad respaldada no coincide o está duplicada.")
        check_role_address(addr, role, reward)
        need({k: digest(v) for k, v in data.items()} == info["sha256"],
             "El contenido respaldado no coincide con el manifiesto.")
        seen.add(addr)
        print("Dirección de ensayo:", addr, flush=True)
        print("Introduce la contraseña de esta billetera cuando la solicite EPBTC.", flush=True)
        result = cli(runtime, "recover-check", folder)
        need(result.get("verified") is True and result.get("address") == addr,
             "Las claves restauradas no corresponden a la dirección pública.")
        report["wallets"].append({"wallet": name, "address": addr, "integrity": "PASS",
                                  "identity": "PASS", "cryptographic_recovery": "PASS"})
        print("PASS: respaldo y recuperación criptográfica", flush=True)

def export(runtime, reward, genesis, workspace, backup):
    need(not backup.exists() and not backup.is_symlink(), "El destino ya existe; elige una carpeta nueva.")
    need(backup != workspace and workspace not in backup.parents and backup not in workspace.parents,
         "El destino debe estar fuera del entorno de ensayo.")
    parent = clean(backup.parent)
    need(parent.is_dir(), "La carpeta padre del destino debe existir.")
    # Primero validar las tres identidades públicas, sin descifrar ninguna bóveda.
    all_data = {}
    manifest = {"schema": SCHEMA, "scope": "rehearsal-only", "genesis": genesis, "wallets": {}}
    seen = set()
    for name, role in ROLES.items():
        addr, data = wallet_identity(runtime, workspace / "wallets" / name, role)
        check_role_address(addr, role, reward)
        need(addr not in seen, "Las tres direcciones deben ser distintas.")
        seen.add(addr)
        all_data[name] = data
        manifest["wallets"][name] = {"address": addr, "sha256": {k: digest(v) for k, v in data.items()}}
    backup.mkdir(mode=0o700)
    private(backup, True)
    for name, data in all_data.items():
        folder = backup / name
        folder.mkdir(mode=0o700)
        private(folder, True)
        for filename, content in data.items():
            make_private(folder / filename, content)
        need(snapshot(folder) == data, "La copia no coincide byte por byte.")
        need(snapshot(workspace / "wallets" / name) == data, "El origen cambió durante la copia.")
    write_json(backup / "manifest.json", manifest)
    print("\nRESPALDO PRIVADO CREADO:", backup, flush=True)
    print("Conserva los archivos cifrados. No los envíes a nadie.", flush=True)

def main():
    os.umask(0o077)
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--workspace", type=Path, help="Ruta al ensayo 7E exitoso (dentro de HOME por defecto).")
    g = p.add_mutually_exclusive_group()
    g.add_argument("--dest", type=Path, help="Nueva carpeta privada de exportación (fuera del ensayo).")
    g.add_argument("--verify-existing", type=Path, help="Verificar un respaldo existente sin copiar ni usar los originales.")
    a = p.parse_args()
    token = datetime.datetime.now().strftime("%Y%m%d-%H%M%S") + "-" + secrets.token_hex(3)
    report_path = Path.home() / ("EPBTC_VERIFICACION_RESPALDOS_" + token + ".json")
    report = {"schema": "epbtc-7e-backup-verification-v1", "scope": "rehearsal-only", "status": "FAIL",
              "wallets": [], "node_required": False, "plaintext_export": False}
    try:
        need(sys.stdin.isatty(), "Ejecuta este comando en una terminal interactiva de tu equipo.")
        workspace = choose_workspace(a.workspace, bool(a.verify_existing))
        runtime, reward, genesis = runtime_info(workspace)
        report["genesis"] = genesis
        backup = clean(a.verify_existing or a.dest or (Path.home() / ("EPBTC_RESPALDO_ENSAYO_" + token)))
        if not a.verify_existing:
            export(runtime, reward, genesis, workspace, backup)
        verify_backup(runtime, reward, genesis, backup, report)
        report["status"] = "PASS"
        print("\nPASS: las tres identidades han sido verificadas desde la copia.", flush=True)
    except (Exception, KeyboardInterrupt) as exc:
        report["error_type"] = type(exc).__name__
        print("\nVERIFICACIÓN NO COMPLETADA:", exc if isinstance(exc, RuntimeError) else type(exc).__name__, file=sys.stderr)
        print("Si se creó un respaldo, se conserva localmente. No se borran ni modifican originales.", file=sys.stderr)
    finally:
        write_json(report_path, report)
        print("\nENVÍA ÚNICAMENTE ESTE INFORME (sin claves ni contraseñas):", report_path, flush=True)
    return 0 if report["status"] == "PASS" else 1

if __name__ == "__main__":
    sys.exit(main())
