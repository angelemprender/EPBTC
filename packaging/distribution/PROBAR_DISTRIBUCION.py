"""Tests del empaquetador: fixtures inertes, nunca el Node o billeteras reales."""
import pathlib
import hashlib
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import zipfile
import GENERAR_DISTRIBUCION as G
import VERIFICAR_CP51 as V

class PackagingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix='epbtc-packaging-test-')
        cls.base = pathlib.Path(cls.temp.name)
        cls.runtime = cls.base/'runtime'; cls.runtime.mkdir()
        for rel in sorted(V.FILES-{'SHA256SUMS'}):
            p=cls.runtime/rel; p.parent.mkdir(parents=True,exist_ok=True)
            p.write_text('INERT SYNTHETIC FIXTURE: '+rel+'\n')
            p.chmod(0o700 if rel in V.ELF or rel=='epbtc' else 0o600)
        (cls.runtime/'SHA256SUMS').write_text(''.join(
            f'{V.sha(cls.runtime/rel)}  {rel}\n' for rel in sorted(V.FILES-{'SHA256SUMS'})))
        cls.hashes=V.inventory(cls.runtime)
        cls.pkg=cls.base/'fixture-pkg'; cls.pkg.mkdir()
        def write(rel, data, mode=0o644):
            p=cls.pkg/rel;p.parent.mkdir(parents=True,exist_ok=True)
            p.write_bytes(data);p.chmod(mode)
        for rel in sorted(V.FILES):
            write(G.PREFIX+rel,(cls.runtime/rel).read_bytes(),0o755 if rel in V.ELF or rel=='epbtc' else 0o644)
        write(G.NODE_WRAPPER_PATH,G.NODE_WRAPPER,0o755)
        write(G.NODE_README,b'INERT DOCUMENT\n')
        write(G.NODE_COPYRIGHT,G.node_copyright(cls.runtime))
        cls.copyright_sha=hashlib.sha256(G.node_copyright(cls.runtime)).hexdigest()
        cls.readme_patch=patch.object(G,'NODE_README_SHA',hashlib.sha256(b'INERT DOCUMENT\n').hexdigest())
        cls.readme_patch.start(); cls.addClassCleanup(cls.readme_patch.stop)
        write('DEBIAN/control',b'Package: epbtc-node\nVersion: 1.0.0~rc1+cp51\nArchitecture: amd64\nMaintainer: Test Fixture <test@example.invalid>\nDescription: INERT TEST ONLY\n')
        for p in (cls.pkg, *cls.pkg.rglob('*')):
            if p.is_dir():p.chmod(0o755)
        cls.node=cls.base/G.NODE_NAME
        cls.build(cls.node)
        cls.original_manifest=cls.base/'SHA256SUMS'
        cls.original_manifest.write_text(f'{V.sha(cls.node)}  {cls.node.name}\n')
    @classmethod
    def tearDownClass(cls):cls.temp.cleanup()
    @classmethod
    def build(cls, dest):
        subprocess.run(['dpkg-deb','--root-owner-group','--build',str(cls.pkg),str(dest)],
                       stdout=subprocess.DEVNULL,check=True)
    def test_01_exact_approved_wallet(self):
        G.check_wallet(G.HERE/G.WALLET_DEB,G.HERE/G.WALLET_SOURCES)
    def test_02_node_payload_and_original_manifest(self):
        G.check_node(self.node,self.hashes,self.copyright_sha)
        self.assertEqual(G.declared_hash(self.original_manifest,self.node.name),V.sha(self.node))
    def test_03_no_private_or_unexpected_file(self):
        p=self.pkg/'usr/lib/epbtc/cp51/vault.gpg'
        p.write_bytes(b'inert extra file')
        try:
            tampered=self.base/'extra.deb'; self.build(tampered)
            with self.assertRaises(ValueError):G.check_node(tampered,self.hashes,self.copyright_sha)
        finally:p.unlink()
    def test_04_no_maintainer_scripts(self):
        p=self.pkg/'DEBIAN/postinst';p.write_text('#!/bin/sh\nexit 0\n');p.chmod(0o755)
        try:
            tampered=self.base/'script.deb';self.build(tampered)
            with self.assertRaises(ValueError):G.check_node(tampered,self.hashes,self.copyright_sha)
        finally:p.unlink()
    def test_05_runtime_byte_mismatch(self):
        mismatched=dict(self.hashes);mismatched['epbtc']='0'*64
        with self.assertRaises(ValueError):G.check_node(self.node,mismatched,self.copyright_sha)
    def test_06_original_node_hash_mismatch(self):
        bad=self.base/'bad-manifest';bad.write_text('0'*64+'  '+self.node.name+'\n')
        with self.assertRaisesRegex(ValueError,'SHA256SUMS'):
            G.consolidate(self.node,bad,self.runtime,self.base/'reject')
        self.assertFalse((self.base/'reject').exists())
    def test_07_end_to_end_archive_byte_identity_and_scope(self):
        out=self.base/'distribution'
        # Explicitly substitute only native verification with inert fixture checks.
        # Real runtime checks must run on original operator's Linux Mint.
        with patch.object(V,'validate',side_effect=V.inventory),patch.object(V,'verify_programs') as native:
            G.consolidate(self.node,self.original_manifest,self.runtime,out)
            native.assert_called_once()
            (self.base/'personal-recovery.txt').write_text('INERT PERSONAL FILE MUST NOT BE COPIED')
            with self.assertRaisesRegex(ValueError,'existente'):
                G.consolidate(self.node,self.original_manifest,self.runtime,out)
        self.assertEqual((out/G.NODE_NAME).read_bytes(),self.node.read_bytes())
        self.assertEqual((out/'EPBTC_WALLET_LINUX.deb').read_bytes(),(G.HERE/G.WALLET_DEB).read_bytes())
        self.assertEqual((out/'SHA256SUMS').read_text(),G.manifest_text(out))
        self.assertEqual(V.inventory(self.runtime),self.hashes)
        with zipfile.ZipFile(out.with_suffix('.zip')) as z:
            self.assertEqual(set(z.namelist()),{out.name+'/'+p.name for p in out.iterdir()})
            self.assertIsNone(z.testzip())
            self.assertNotIn(out.name+'/personal-recovery.txt',z.namelist())

if __name__=='__main__':unittest.main(verbosity=2)
