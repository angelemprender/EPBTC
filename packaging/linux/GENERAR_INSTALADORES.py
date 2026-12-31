#!/usr/bin/env python3
"""Empaqueta el runtime CP51 local intacto. No instala ni inicia EPBTC."""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import platform
import re
import shutil
import stat
import subprocess
import sys
import tempfile

VERSION = "1.0.0~rc1+cp51"
PREFIX = Path("usr/lib/epbtc/cp51")
GEN = "00000000d2cdbb180eaa2dacdf93f769665ad42c17f95dab995c72e07405cdea"
PROFILE = "0364042391f42071b82e4aab02bdba5c8a0ce943031f0d3d02d705b6680d8347"
IDENTITY = {
    "genesis-possession.json": "2798f89d184429ed0895f2e6f91ccf5c8875ca17fe325786bfebd2f29a0b5c48",
    "genesis.json": "b980df49d5c7e669b470e3b4188a1a9fb661bd51137f3f62f6e457fbab52c87f",
    "profile.json": "1ee0559c6c5b79bb5ad2d908cb9f02d603654a7f6d2c3b6902c5f5fe745bf29a",
    "reward-addresses.json": "da3b34bb21f8643e25bb24bdebfcfeed8154fa150d591db9edff2e269ed2fdc1",
    "role-01.json": "361ebf61949ec8d77820971ada39fe3a02716b80f62f4fcd4d8603b0b7d0f3ce",
    "role-02.json": "a222b2048292f938cfbd58196aa12cc79e42ddd74840056277aaf66e513a9648",
}
PINNED = {
    "public-net/epb-discovery-public-rehearsal": "efbdc76f7c645bb302eb05695307dfed6e139497f6c613fc4a47c170c52b2d7d",
    "node/bin/epb-peer-lab": "7d576e8d9ceadac405c28bf7abdbceb49fa0d5b157e9e8a27d840c89aff5e934",
    "public-net/epb-peer-public-rehearsal": "63710385b04f43684d578c9df2643ac70aab8478ec1cbda91d075e9e493ec840",
    "node/bin/epb-policy-verify-lab": "595e282883664d02877359ef53c817d5ccf22aa55fb262cbf23803f6ef67db5c",
    "node/bin/epb-tunnel-lab": "4e2bfb74f8349922da9bb095c571faa8178c014841ae23653b398ecc4fc2fbe9",
    "wallet/bin/epb-wallet-rehearsal": "f449ceb78f834e7bedfb15aab7988cff73ab4053cbc73d2c05da9ea1f3887371",
    "miner-bin/epb-genesis-mine": "5c1854176e784122403aced532ba73b8c4282e6a412e7be118ab2ce5492860e8",
}
ELF = set(PINNED) | {"node/bin/bitcoind", "node/bin/bitcoin-cli", "node/bin/epb-profile-probe"}
LICENSES = {"node/licenses/" + n for n in (
    "BPQA-LICENSE.txt", "PHASE5-EPB.txt", "EPB-BPQA-GPL.txt", "Bitcoin-MIT.txt")}
FILES = ELF | LICENSES | {
    "epbtc", "cp44.py", "LEEME.txt", "node/epb-node.py",
    "node/bin/epb-policy-verify-lab.sha256", "node/bin/SHA256SUMS", "node/public/SHA256SUMS",
    "wallet/epbtc_sdk.py", "wallet/wallet.py", "wallet/segwit_addr.py", "wallet/wallet_model.py",
    "wallet/wallet_gui.py", "wallet/SDK.md", "explorer/explorer.py",
    "SHA256SUMS",
} | {"node/public/" + n for n in IDENTITY}
DIRS = {str(p) for name in FILES for p in PurePosixPath(name).parents if str(p) != "."}
MANUAL = Path(__file__).resolve().with_name("LEEME.md")

def need(value, message):
    if not value:
        raise ValueError(message)

def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()

def run(args, **kwargs):
    return subprocess.run([str(x) for x in args], check=True, timeout=kwargs.pop("timeout", 240),
                          **kwargs)

def manifest(directory, expected):
    raw = (directory / "SHA256SUMS").read_text(encoding="utf-8")
    found = {}
    for line in raw.splitlines():
        m = re.fullmatch(r"([0-9a-f]{64})  (.+)", line)
        need(m is not None, "Formato de manifiesto inválido")
        digest, name = m.groups()
        need(name in expected and name not in found, "Archivo de manifiesto no permitido")
        need(sha(directory / name) == digest, "Hash incorrecto: " + name)
        found[name] = digest
    need(set(found) == expected, "Manifiesto incompleto")
    return found

def inventory(root):
    need(root.is_dir() and not root.is_symlink(), "Runtime no disponible")
    found, dirs = set(), set()
    for parent, sub, files in os.walk(root, followlinks=False):
        for name in sub + files:
            p = Path(parent) / name
            rel = p.relative_to(root).as_posix()
            s = p.lstat()
            if name in sub:
                need(rel in DIRS and stat.S_ISDIR(s.st_mode), "Directorio no permitido: " + rel)
                dirs.add(rel)
            else:
                need(rel in FILES and stat.S_ISREG(s.st_mode) and s.st_nlink == 1,
                     "Archivo no permitido o enlazado: " + rel)
                found.add(rel)
    need(found == FILES and dirs == DIRS, "Estructura CP51 incompleta o diferente")
    return manifest(root, FILES - {"SHA256SUMS"}) | {"SHA256SUMS": sha(root / "SHA256SUMS")}

def validate(root):
    hashes = inventory(root)
    for rel, digest in PINNED.items():
        need(hashes[rel] == digest, "Binario no corresponde al CP51: " + rel)
    for rel, digest in IDENTITY.items():
        need(hashes["node/public/" + rel] == digest, "Identidad distinta: " + rel)
    manifest(root / "node/public", set(IDENTITY))
    manifest(root / "node/bin", {Path(n).name for n in FILES
                                if n.startswith("node/bin/") and n != "node/bin/SHA256SUMS"})
    need((root / "node/bin/epb-policy-verify-lab.sha256").read_text().strip()
         == PINNED["node/bin/epb-policy-verify-lab"], "Verificador incorrecto")
    for rel in ELF:
        with (root / rel).open("rb") as f:
            header = f.read(20)
        need(header[:6] == b"\x7fELF\x02\x01" and header[18:20] == b"\x3e\x00",
             "Se requiere ELF AMD64: " + rel)
    return hashes

def verify_programs(root):
    raw = run([root / "node/bin/epb-profile-probe"], capture_output=True, text=True, timeout=60).stdout
    info = dict(x.split("=", 1) for x in raw.splitlines() if "=" in x)
    for k, v in {"hash": GEN, "profile": PROFILE, "bits": "1d00ffff", "pow_valid": "1",
                 "mockable": "0", "no_retarget": "0",
                 "reward_1": "4895100000,49950000,49950000,1050000000000",
                 "dns_seeds": "0", "fixed_seeds": "0"}.items():
        need(info.get(k) == v, "Parámetro original distinto: " + k)
    run([sys.executable, "-B", root / "epbtc", "verify"], timeout=120)

def dynamic_dependencies(runtime, work):
    # Obtain Debian dependencies from the original binaries; never rebuild/strip them.
    dynamic = []
    for rel in sorted(ELF):
        out = run(["readelf", "-d", runtime / rel], capture_output=True, text=True).stdout
        if "(NEEDED)" in out:
            dynamic.append(runtime / rel)
    extra = []
    if dynamic:
        debian = work / "debian"
        debian.mkdir()
        (debian / "control").write_text(
            "Source: epbtc-node\nSection: net\nPriority: optional\nMaintainer: EPBTC\n\n"
            "Package: epbtc-node\nArchitecture: amd64\nDescription: EPBTC candidate\n")
        try:
            out = run(["dpkg-shlibdeps", "-O", *["-e" + str(x) for x in dynamic]],
                      cwd=work, capture_output=True, text=True).stdout
        except subprocess.CalledProcessError as exc:
            raise ValueError("No se determinaron dependencias en este sistema; "
                             "verifica las bibliotecas Debian instaladas. " +
                             (exc.stderr or "").strip()[:1500]) from exc
        m = re.search(r"^shlibs:Depends=(.+)$", out, re.M)
        need(m is not None, "No se pudieron determinar dependencias ELF")
        extra = m.group(1).split(", ")
    return ", ".join(dict.fromkeys(["python3 (>= 3.11)", "gnupg", *extra]))

def write(root, rel, data, mode=0o644):
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(data, encoding="utf-8")
    p.chmod(mode)

def control(root, name, depends, title, desc):
    write(root, "DEBIAN/control",
          f"Package: {name}\nVersion: {VERSION}\nSection: net\nPriority: optional\n"
          f"Architecture: amd64\nMaintainer: ANGEL EMPRENDER LTD <soporte@angelemprender.com>\n"
          f"Depends: {depends}\nDescription: {title}\n {desc}\n")

def assemble(runtime, work, out, depends):
    # Preserve one byte-for-byte CP51 runtime: its launcher verifies the entire tree.
    node = work / "node-pkg"
    wallet = work / "wallet-pkg"
    for rel in sorted(FILES):
        p = node / PREFIX / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(runtime / rel, p)
        p.chmod(0o755 if rel in ELF or rel == "epbtc" else 0o644)
    write(node, "usr/bin/epbtc", "#!/bin/sh\nexport PYTHONDONTWRITEBYTECODE=1\n"
          'exec /usr/lib/epbtc/cp51/epbtc "$@"\n', 0o755)
    write(wallet, "usr/bin/epbtc-wallet", "#!/bin/sh\nexec /usr/bin/epbtc wallet-gui \"$@\"\n", 0o755)
    write(wallet, "usr/share/applications/epbtc-wallet.desktop",
          "[Desktop Entry]\nType=Application\nName=EPBTC Wallet\n"
          "Comment=EPBTC CP51 - cartera local candidata\nExec=epbtc-wallet\n"
          "Icon=applications-office\nTerminal=false\nCategories=Office;Finance;\n")
    write(node, "usr/share/doc/epbtc-node/README.md", MANUAL.read_text(encoding="utf-8"))
    for root, pkg in [(node, "epbtc-node"), (wallet, "epbtc-wallet")]:
        write(root, f"usr/share/doc/{pkg}/copyright",
              "EPBTC CP51 candidate. Original component license notices:\n\n" +
              "\n\n".join("=== " + Path(rel).name + " ===\n" +
                          (runtime / rel).read_text(encoding="utf-8") for rel in sorted(LICENSES)))
    control(node, "epbtc-node", depends, "Evolutionary Polymorphic Bitcoin - CP51 candidate",
            "Local EPBTC node and shared wallet runtime. No automatic service or mining.")
    control(wallet, "epbtc-wallet", f"epbtc-node (= {VERSION}), python3-tk",
            "EPBTC Wallet - graphical launcher", "Desktop integration for the same CP51 runtime.")
    names = []
    for root, label in [(node, "NODE"), (wallet, "WALLET")]:
        for p in [root, *root.rglob("*")]:
            if p.is_dir():
                p.chmod(0o755)
        path = out / f"EPBTC_{label}_LINUX.deb"
        run(["dpkg-deb", "--root-owner-group", "-Zxz", "--build", root, path], timeout=1200)
        names.append(path)
    return names

def check_packages(paths, work, expected, actual_runtime=True):
    # Inspect payload and package controls without installing or invoking a node.
    for path, label in zip(paths, ["node", "wallet"]):
        extracted = work / ("extract-" + label)
        run(["dpkg-deb", "-R", path, extracted])
        meta = extracted / "DEBIAN"
        need(all(x.name in {"control"} for x in meta.iterdir()), "Scripts de instalación inesperados")
        actual = run(["dpkg-deb", "-f", path, "Package"], capture_output=True, text=True).stdout.strip()
        need(actual == "epbtc-" + label, "Nombre de paquete incorrecto")
        if label == "node":
            need(inventory(extracted / PREFIX) == expected, "El paquete alteró el runtime")
            if actual_runtime:
                validate(extracted / PREFIX)
                verify_programs(extracted / PREFIX)
        else:
            need(not (extracted / PREFIX).exists(), "Wallet duplicó archivos del nodo")
            need((extracted / "usr/bin/epbtc-wallet").is_file(), "Falta el lanzador")
            need((extracted / "usr/share/applications/epbtc-wallet.desktop").is_file(),
                 "Falta el acceso de escritorio")

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--runtime", type=Path, default=Path.home() / "EPBTC_CP51_RUNTIME")
    p.add_argument("--output", type=Path, default=Path.cwd() / "EPBTC_INSTALADORES_CP51")
    a = p.parse_args()
    os.umask(0o077)
    need(os.getuid() != 0 and sys.platform == "linux" and platform.machine() == "x86_64",
         "Ejecuta como usuario normal en Linux AMD64, sin sudo")
    need(sys.version_info >= (3, 11), "Se requiere Python 3.11 o posterior")
    for cmd in ("dpkg-deb", "dpkg-shlibdeps", "readelf"):
        need(shutil.which(cmd), "Falta " + cmd + ". Instala dpkg-dev y binutils según LEEME.md")
    runtime = a.runtime.expanduser().absolute()
    output = a.output.expanduser().absolute()
    need(runtime == runtime.resolve() and output == output.resolve() and
         not output.exists() and output.parent.is_dir() and output != runtime and
         runtime not in output.parents and output not in runtime.parents,
         "Elige un origen y destino independientes; no se sobrescribe un destino existente")
    expected = validate(runtime)
    print("PASS: estructura, binarios CP51 y documentos del génesis.", flush=True)
    # Execute only the verified software, from an independent snapshot.
    with tempfile.TemporaryDirectory(prefix=".epbtc-empaquetado-", dir=output.parent) as tmp:
        work = Path(tmp)
        snapshot = work / "runtime"
        for rel in sorted(FILES):
            file = snapshot / rel
            file.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(runtime / rel, file)
            file.chmod(0o700 if rel in ELF or rel == "epbtc" else 0o600)
        need(validate(snapshot) == expected, "El origen cambió durante la copia")
        verify_programs(snapshot)
        deps = dynamic_dependencies(snapshot, work)
        print("PASS: identidad nativa y dependencias Debian. Empaquetando...", flush=True)
        dest = work / "output"
        dest.mkdir()
        paths = assemble(snapshot, work, dest, deps)
        check_packages(paths, work, expected)
        need(validate(runtime) == expected, "El runtime original cambió")
        shutil.copyfile(MANUAL, dest / "LEEME.md")
        report = {"status": "PASS_PACKAGE_PAYLOAD", "version": VERSION, "architecture": "amd64",
                  "genesis": GEN, "profile": PROFILE, "runtime_sha256": expected,
                  "node_dependencies": deps, "packages_sha256": {x.name: sha(x) for x in paths},
                  "runtime_bytes_unchanged": True, "installed": False, "node_started": False,
                  "mining": False, "public_launch": False, "windows_wsl_tested": False,
                  "native_windows": False}
        (dest / "EPBTC_PAQUETES_RESULTADOS.json").write_text(json.dumps(report, indent=2) + "\n")
        (dest / "SHA256SUMS").write_text("".join(
            f"{sha(x)}  {x.name}\n" for x in sorted(dest.iterdir()) if x.name != "SHA256SUMS"))
        need(not output.exists(), "El destino apareció durante la ejecución")
        dest.rename(output)
    print("PASS: dos instaladores generados y comprobados:", output, flush=True)
    print("No se instaló software, no se inició el nodo ni se tocó ninguna billetera.", flush=True)

if __name__ == "__main__":
    try:
        main()
    except (Exception, KeyboardInterrupt) as e:
        print("EMPAQUETADO NO COMPLETADO:", str(e), file=sys.stderr)
        sys.exit(1)
