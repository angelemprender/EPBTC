#!/usr/bin/env python3
"""Consolida el Node CP51 ya generado y la Wallet aprobada. No instala ni inicia EPBTC."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile
import zipfile
sys.dont_write_bytecode = True
import VERIFICAR_CP51 as V

HERE = Path(__file__).resolve().parent
WALLET_DEB = 'EPBTC_WALLET_LINUX_FINAL.deb'
WALLET_SOURCES = 'EPBTC_WALLET_FINAL_FUENTES.zip'
WALLET_VERSION = '1.0.0~rc1+cp51.wallet2'
PINNED = {
    WALLET_DEB: '865c01587551a96cf757ba3d7d0f31450a28c653f5705c3f35a05a4e93748837',
    WALLET_SOURCES: '3b245480aef9ed4f4f2c45d73adbc8ace62de963840c8d9fed6c6d3097cd529f',
}
NODE_NAME = 'EPBTC_NODE_LINUX.deb'
NODE_WRAPPER = b'#!/bin/sh\nexport PYTHONDONTWRITEBYTECODE=1\nexec /usr/lib/epbtc/cp51/epbtc "$@"\n'
NODE_README = 'usr/share/doc/epbtc-node/README.md'
NODE_COPYRIGHT = 'usr/share/doc/epbtc-node/copyright'
NODE_DOCS = {NODE_README, NODE_COPYRIGHT}
NODE_README_SHA = '5f22e3b3c7848a9bf4f263098b2cbdb33259073c5a77fff59991ed54af1235ce'
NODE_WRAPPER_PATH = 'usr/bin/epbtc'
PREFIX = V.PREFIX.as_posix() + '/'

def need(ok, message):
    if not ok: raise ValueError(message)

def safe_file(p, limit=300_000_000):
    need(p == p.resolve() and p.is_file() and not p.is_symlink()
         and p.stat().st_size <= limit, 'Archivo no regular o ruta no permitida: ' + str(p))
    return p

def declared_hash(manifest, name):
    safe_file(manifest, 200_000)
    found = []
    for line in manifest.read_text(encoding='utf-8').splitlines():
        m = re.fullmatch(r'([0-9a-f]{64})  ([^/\\]+)', line)
        need(m is not None, 'Formato de SHA256SUMS original no válido.')
        if m.group(2) == name: found.append(m.group(1))
    need(len(found) == 1, 'Falta hash único del Node en SHA256SUMS original.')
    return found[0]

def field(path, name):
    return subprocess.run(['dpkg-deb','-f',str(path),name], check=True,
                          capture_output=True, text=True, timeout=60).stdout.strip()

def archive_members(path, command, expected, expected_dirs, on_file, *, check_mode=False):
    # No extract(): ninguna ruta del tar se escribe en disco. Solo inspección del contenido.
    seen_files, seen_dirs = set(), set()
    with subprocess.Popen(['dpkg-deb', command, str(path)], stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE) as proc:
        try:
            with tarfile.open(fileobj=proc.stdout, mode='r|*') as tar:
                for member in tar:
                    name = member.name
                    if name in ('.','./'):
                        need(member.isdir() and name not in seen_dirs, 'Raíz del tar inválida.')
                        seen_dirs.add(name)
                        continue
                    if name.startswith('./'): name = name[2:]
                    name = name.rstrip('/')
                    need(name and all(part not in ('.','..','') for part in name.split('/'))
                         and not name.startswith('/'), 'Ruta del tar no permitida.')
                    need(member.uid == 0 and member.gid == 0, 'Propietario inesperado: ' + name)
                    if member.isdir():
                        need(name in expected_dirs and name not in seen_dirs, 'Directorio no permitido: ' + name)
                        seen_dirs.add(name)
                    else:
                        need(member.isfile() and name in expected and name not in seen_files,
                             'Archivo, enlace o duplicado no permitido: ' + name)
                        need(not (member.mode & 0o7000), 'Permisos especiales no permitidos: ' + name)
                        if check_mode:
                            executable = name == NODE_WRAPPER_PATH or (
                                name.startswith(PREFIX) and name[len(PREFIX):] in V.ELF | {'epbtc'})
                            need(member.mode & 0o777 == (0o755 if executable else 0o644),
                                 'Modo inesperado: ' + name)
                        need(member.size <= 100_000_000, 'Archivo demasiado grande: ' + name)
                        f = tar.extractfile(member)
                        need(f is not None, 'No se pudo leer: ' + name)
                        on_file(name, f)
                        seen_files.add(name)
            proc.stdout.close()
            err = proc.stderr.read()
            need(proc.wait(timeout=60) == 0, 'No se pudo leer el DEB: ' + err.decode(errors='replace')[:500])
        except BaseException:
            proc.kill()
            proc.wait()
            raise
    need(seen_files == expected, 'Faltan archivos esperados del paquete.')

def check_control(package, name, version):
    archive_members(package, '--ctrl-tarfile', {'control'}, set(), lambda n,f: f.read())
    for key, value in [('Package',name),('Version',version),('Architecture','amd64')]:
        need(field(package,key) == value, 'Metadato incorrecto: ' + key + ' de ' + name)

def node_copyright(runtime):
    # Same document construction as the original CP51 packager.
    return ("EPBTC CP51 candidate. Original component license notices:\n\n" +
            "\n\n".join("=== " + Path(rel).name + " ===\n" +
                (runtime/rel).read_text(encoding="utf-8") for rel in sorted(V.LICENSES))).encode()

def check_node(node, runtime_hashes, copyright_sha):
    check_control(node, 'epbtc-node', V.VERSION)
    expected = {PREFIX + n for n in runtime_hashes} | NODE_DOCS | {NODE_WRAPPER_PATH}
    dirs = {str(p) for n in expected for p in Path(n).parents if str(p) != '.'}
    def compare(n, f):
        if n.startswith(PREFIX):
            need(hashlib.file_digest(f,'sha256').hexdigest() == runtime_hashes[n[len(PREFIX):]],
                 'El Node empaquetado no coincide con el runtime: ' + n)
        elif n == NODE_WRAPPER_PATH:
            need(f.read() == NODE_WRAPPER, 'Lanzador del nodo distinto.')
        else:
            digest = NODE_README_SHA if n == NODE_README else copyright_sha
            need(hashlib.file_digest(f,'sha256').hexdigest() == digest,
                 'Documento del Node distinto del original: ' + n)
    archive_members(node, '--fsys-tarfile', expected, dirs, compare, check_mode=True)

def check_wallet(path, sources):
    for p in (path,sources):
        need(V.sha(safe_file(p)) == PINNED[p.name], 'Archivo aprobado distinto: ' + p.name)
    check_control(path, 'epbtc-wallet', WALLET_VERSION)
    need(field(path,'Depends') == 'epbtc-node (= 1.0.0~rc1+cp51), python3-tk, gnupg',
         'Dependencia de Wallet distinta.')

def snapshot_runtime(runtime, snapshot, expected):
    for rel in sorted(V.FILES):
        file = snapshot / rel
        file.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(runtime / rel, file)
        file.chmod(0o700 if rel in V.ELF or rel == 'epbtc' else 0o600)
    need(V.validate(snapshot) == expected, 'Runtime cambió durante la copia.')
    V.verify_programs(snapshot)

def manifest_text(root):
    return ''.join(f'{V.sha(p)}  {p.name}\n' for p in sorted(root.iterdir())
                   if p.is_file() and p.name != 'SHA256SUMS')

def consolidate(node, original_manifest, runtime, output):
    node = safe_file(node)
    runtime = runtime.absolute()
    archive = output.with_name(output.name + '.zip')
    need(runtime == runtime.resolve() and output == output.resolve() and archive == archive.resolve()
         and output.parent.is_dir() and not output.exists() and not archive.exists()
         and runtime != output and runtime not in output.parents and output not in runtime.parents
         and output not in node.parents and HERE not in output.parents,
         'Destino no independiente o ya existente. No se sobrescribe nada.')
    declared = declared_hash(original_manifest, node.name)
    need(V.sha(node) == declared, 'Node original no coincide con su SHA256SUMS.')
    expected = V.validate(runtime)
    check_wallet(HERE/WALLET_DEB, HERE/WALLET_SOURCES)
    print('PASS: Node original y Wallet aprobada identificados.', flush=True)
    with tempfile.TemporaryDirectory(prefix='.epbtc-distribucion-', dir=output.parent) as tmp:
        work = Path(tmp)
        snapshot_runtime(runtime, work/'runtime', expected)
        dest = work/'distribution'; dest.mkdir(mode=0o700)
        shutil.copyfile(node,dest/NODE_NAME)
        need(V.sha(dest/NODE_NAME) == declared, 'Node original cambió durante la copia.')
        check_node(dest/NODE_NAME, expected, hashlib.sha256(node_copyright(work/'runtime')).hexdigest())
        shutil.copyfile(HERE/WALLET_DEB, dest/'EPBTC_WALLET_LINUX.deb')
        shutil.copyfile(HERE/WALLET_SOURCES, dest/WALLET_SOURCES)
        need(V.sha(dest/'EPBTC_WALLET_LINUX.deb') == PINNED[WALLET_DEB] and
             V.sha(dest/WALLET_SOURCES) == PINNED[WALLET_SOURCES], 'Copia Wallet incorrecta.')
        for name in ('LEEME.md','README_EN.md','EVIDENCIA_WALLET.md'):
            shutil.copyfile(HERE/name,dest/name)
        report = {
            'status':'PASS_DISTRIBUTION_PACKAGING',
            'node_version':V.VERSION, 'wallet_version':WALLET_VERSION,
            'architecture':'amd64', 'genesis':V.GEN, 'profile':V.PROFILE,
            'original_node_deb_sha256':declared,
            'wallet_deb_sha256':PINNED[WALLET_DEB],
            'wallet_sources_sha256':PINNED[WALLET_SOURCES],
            'node_deb_byte_for_byte':True,'wallet_deb_byte_for_byte':True,
            'runtime_payload_verified':True,'runtime_sha256':expected,
            'installer_scripts_in_debs':False,
            'wallet_linux_mint_functional_checks_user_reported':8,
            'wallet_recovery_zero_balance':True,
            'wallet_recovered_spend_tested':False,
            'new_installation_by_this_generator':False,'node_started':False,
            'mining_started':False,'public_network_tested':False,
            'windows_wsl_tested':False,'public_release_authorized':False,
            'node_corresponding_source_not_bundled':True,
            'notes':'No se han copiado datos de cadena ni identidades de usuario.'
        }
        (dest/'EPBTC_PAQUETES_RESULTADOS.json').write_text(json.dumps(report,indent=2)+'\n')
        (dest/'SHA256SUMS').write_text(manifest_text(dest),encoding='utf-8')
        expected_files = {p.name for p in dest.iterdir()}
        staged_zip = work/'distribution.zip'
        with zipfile.ZipFile(staged_zip,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
            for p in sorted(dest.iterdir()):
                z.write(p, output.name + '/' + p.name)
        with zipfile.ZipFile(staged_zip) as z:
            need(z.testzip() is None and set(z.namelist()) ==
                 {output.name+'/'+n for n in expected_files}, 'ZIP final incorrecto.')
            for p in dest.iterdir():
                with z.open(output.name+'/'+p.name) as f:
                    need(hashlib.file_digest(f,'sha256').hexdigest() == V.sha(p), 'ZIP cambió: '+p.name)
        need(V.validate(runtime) == expected and V.sha(node) == declared,
             'El origen cambió durante la consolidación.')
        need(not output.exists() and not archive.exists(),'El destino apareció durante el proceso.')
        # Publicación local exclusiva; nunca reemplazar un ZIP existente.
        os.link(staged_zip,archive)
        try:
            dest.rename(output)
        except BaseException:
            archive.unlink()
            raise
    print('PASS: distribución CP51 consolidada. Node y Wallet intactos.', flush=True)
    print('CARPETA:',output,flush=True)
    print('ZIP:',archive,flush=True)
    print('No se instaló software, no se inició minería ni se tocaron billeteras.',flush=True)

def main():
    os.umask(0o077)
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--node-deb',type=Path,default=Path.cwd()/'EPBTC_INSTALADORES_CP51'/NODE_NAME)
    p.add_argument('--node-manifest',type=Path,help='SHA256SUMS original; por defecto, junto al Node DEB')
    p.add_argument('--runtime',type=Path,default=Path.home()/'EPBTC_CP51_RUNTIME')
    p.add_argument('--output',type=Path,default=Path.cwd()/'EPBTC_DISTRIBUCION_CP51')
    a = p.parse_args()
    need(os.getuid()!=0 and sys.platform=='linux' and platform.machine()=='x86_64',
         'Ejecuta como usuario normal en Linux AMD64.')
    need(sys.version_info >= (3,11) and shutil.which('dpkg-deb'), 'Requiere Python 3.11+ y dpkg-deb.')
    node=a.node_deb.expanduser().absolute()
    consolidate(node, (a.node_manifest or node.parent/'SHA256SUMS').expanduser().absolute(),
                a.runtime.expanduser().absolute(),a.output.expanduser().absolute())

if __name__ == '__main__':
    try: main()
    except (Exception,KeyboardInterrupt) as e:
        print('DISTRIBUCIÓN NO COMPLETADA:',str(e),file=sys.stderr)
        sys.exit(1)
