"""Only disposable identities. No prints of keys, credentials, addresses or recovery codes."""
import json,os,pathlib,secrets,subprocess,tempfile,unittest,stat,hashlib
import epbtc_sdk as S
import wallet as W
import wallet_store as R
import wallet_model as M
import recovery_text as T
import wallet_i18n as L
class Correctivos(unittest.TestCase):
    def setUp(self):
        self.ctx=tempfile.TemporaryDirectory(prefix='epbtc-wallet2-test-')
        self.root=pathlib.Path(self.ctx.name);self.pw=secrets.token_urlsafe(32)
        self.s=R.Store(self.root/'source')
    def tearDown(self):self.ctx.cleanup()
    def create(self,lang='es',suite=3):return self.s.create(self.pw,suite,lang)
    def test_automatic_txt_private_and_language_neutral(self):
        p=self.create('es');f=self.s.recovery_path(p);raw=f.read_bytes()
        self.assertEqual(f.stat().st_mode&0o777,0o600)
        for d in ('identities','recovery','backups','config','logs'):
            self.assertEqual((self.s.root/d).stat().st_mode&0o777,0o700)
        self.assertNotIn(self.pw.encode(),raw)
        keys=self.s.private_keys(p,self.pw)
        for k in keys.values():self.assertNotIn(k.encode(),raw);self.assertNotIn(bytes.fromhex(k),raw)
        info,date=T.decode(raw);self.assertIsNotNone(date);self.assertEqual(info,self.s.info(p,self.pw))
        self.assertIn('RECUPERACIÓN',raw.decode())
        self.s.save_recovery(p,self.pw,'en');raw2=f.read_bytes()
        self.assertIn(b'RECOVERY',raw2);self.assertEqual(T.decode(raw2),(info,date))
    def test_recovery_txt_external_and_cross_language_native(self):
        p=self.create('en');m=M.WalletModel(store=self.s);external=self.root/'recovery.txt'
        m.export_text(self.pw,external,'en')
        dest=R.Store(self.root/'dest');q=dest.import_text(external,self.pw,'es')
        self.assertEqual(p.name,q.name)
        self.assertEqual(W.unlock(q,self.pw)['script'],W.unlock(p,self.pw)['script'])
        self.assertTrue(dest.recovery_path(q).exists())
        self.assertEqual(T.decode(external.read_bytes())[1],T.decode(dest.recovery_path(q).read_bytes())[1])
        with self.assertRaises(ValueError):m.export_text(self.pw,external,'en')
        self.assertEqual(external.stat().st_mode&0o777,0o600)
    def test_wrong_password_tamper_and_watch_only(self):
        p=self.create();f=self.s.recovery_path(p);dest=R.Store(self.root/'dest')
        with self.assertRaises(ValueError):dest.import_text(f,secrets.token_urlsafe(32))
        self.assertFalse(dest.entries());self.assertFalse(list(dest.recovery.iterdir()))
        with self.assertRaises(ValueError):self.s.private_keys(p,secrets.token_urlsafe(32))
        info,_=T.decode(f.read_bytes());doc=info['public']
        m=M.WalletModel(store=dest);m.add_watch(doc,p.name)
        with self.assertRaises(ValueError):m.private_keys(self.pw)
        self.assertFalse(list(dest.recovery.iterdir()))
        m.recover_network(doc,p.name,info['code'],self.pw,'es')
        self.assertEqual(m.private_keys(self.pw),self.s.private_keys(p,self.pw))
        wrong=dict(info,profile='f'*64);bad=self.root/'bad.txt';bad.write_bytes(T.encode(wrong))
        with self.assertRaises(ValueError):T.decode(bad.read_bytes())
        self.assertEqual(len(dest.entries()),1)
    def test_private_keys_native_reconstruction_all_suites(self):
        for suite,pqlen in [(1,32),(2,64),(3,32)]:
            p=self.create('en',suite)
            keys=self.s.private_keys(p,self.pw)
            self.assertEqual(len(bytes.fromhex(keys['classical'])),32)
            self.assertEqual(len(bytes.fromhex(keys['pq'])),pqlen)
            envelope=b'EPBWAL01'+bytes([suite])+bytes.fromhex(S.GEN)+bytes.fromhex(S.PROFILE)+bytes.fromhex(keys['classical'])+bytes.fromhex(keys['pq'])
            result=subprocess.run([str(S.SIGNER),'verify-vault-pipe',str(p/'public.json')],input=envelope,capture_output=True,timeout=30)
            self.assertEqual(result.returncode,0)
            self.assertEqual(S.public_script(json.loads(result.stdout)),S.public_script(W.pub(p)))
            for f in self.s.root.rglob('*'):
                if f.is_file():
                    self.assertNotIn(envelope,f.read_bytes())
    def test_legacy_migration_and_safe_export_if_txt_damaged(self):
        p=self.create();f=self.s.recovery_path(p);f.unlink()
        m=M.WalletModel(store=R.Store(self.s.root))
        self.assertEqual(m.identity()['address'],p.name)
        self.assertFalse(f.exists()) # no automatic access to old secrets at startup
        m.recovery_info(self.pw,'en');self.assertTrue(f.exists())
        self.assertIsNone(T.decode(f.read_bytes())[1])
        f.write_bytes(b'damaged old copy')
        target=self.root/'external.txt';m.export_text(self.pw,target)
        self.assertEqual(f.read_bytes(),b'damaged old copy')
        self.assertEqual(T.decode(target.read_bytes())[0],self.s.info(p,self.pw))
    def test_language_preference_and_translation(self):
        self.s.set_language('en');self.assertEqual(R.Store(self.s.root).language(),'en')
        L.set_lang('en');self.assertEqual(L.tr('Resumen'),'Summary')
        self.assertEqual(L.tr('Ver claves privadas'),'View private keys')
        self.assertIn('Destination',L.tr('broadcast_transfer'))
        self.s.set_language('es');self.assertEqual(R.Store(self.s.root).language(),'es')
        L.set_lang('es');self.assertEqual(L.tr('Resumen'),'Resumen')
        self.assertIn('Destino',L.tr('broadcast_transfer'))
if __name__=='__main__':os.umask(0o077);unittest.main(verbosity=2)
