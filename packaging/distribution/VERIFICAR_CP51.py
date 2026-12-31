#!/usr/bin/env python3
"""Validaciones CP51 originales, reutilizadas sin alterar sus reglas."""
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

