"""Disposable test wallets only. Never loads or modifies a real EPBTC identity."""
import contextlib,hashlib,json,os,pathlib,secrets,subprocess,tempfile,unittest
import epbtc_sdk as S
import wallet as W
import wallet_model as M
import wallet_store as R
import bpqa_query as Q
import explorer as E
class Tests(unittest.TestCase):
    def setUp(self):
        self.ctx=tempfile.TemporaryDirectory(prefix='epbtc-wallet-check-')
        self.root=pathlib.Path(self.ctx.name)
        self.pw=secrets.token_urlsafe(32)
        self.src=R.Store(self.root/'src')
        self.identity=self.src.create(self.pw)
        self.info=self.src.info(self.identity,self.pw)
        self.doc=self.info['public'];self.addr=self.info['address']
        self.code=self.info['code']
    def tearDown(self):self.ctx.cleanup()
    def dest(self):return R.Store(self.root/'dest')
    def restore(self,dest):return dest.import_code(self.doc,self.addr,self.code,self.pw)
    def test_durable_identity_and_encryption(self):
        self.assertEqual(self.src.active(),self.identity)
        self.assertEqual(R.Store(self.src.root).active(),self.identity)
        self.assertEqual(set(x.name for x in self.identity.iterdir()),{'public.json','vault.gpg'})
        self.assertEqual((self.identity/'vault.gpg').stat().st_mode&0o777,0o600)
        self.assertFalse((self.identity/'vault.gpg').read_bytes().startswith(b'EPBWAL01'))
        self.assertEqual(R.vault_from(self.code),(self.identity/'vault.gpg').read_bytes())
    def test_recover_identical_and_native_signing(self):
        dest=self.dest();p=self.restore(dest)
        self.assertEqual(p.name,self.identity.name)
        self.assertEqual(W.unlock(p,self.pw)['script'],self.doc['script'])
        coin={'txid':hashlib.sha256(b'synthetic-only').hexdigest(),'vout':0,'amount_polym':100000000,'created':1,'script':self.doc['script'],'coinbase':True}
        plan=S.plan_from_coins(self.doc,[coin],self.addr,40000000,100000,102)
        witness=W.unlock(p,self.pw,S.request(plan,0))
        result=subprocess.run([str(S.ROOT/'node/bin/epb-policy-verify-lab')],input=S.request(plan,0,witness),capture_output=True,timeout=30)
        self.assertEqual((result.returncode,result.stdout),(0,b'VALID\n'))
    def test_wrong_password_no_artifacts(self):
        x=self.dest()
        with self.assertRaises(ValueError):x.import_code(self.doc,self.addr,self.code,secrets.token_urlsafe(32))
        self.assertFalse(x.entries());self.assertIsNone(x.active())
    def test_mismatched_public_identity(self):
        x=self.dest();other=R.Store(self.root/'other');p=other.create(self.pw)
        with self.assertRaises(ValueError):x.import_code(other.info(p,self.pw)['public'],p.name,self.code,self.pw)
        with self.assertRaises(ValueError):x.import_code(self.doc,p.name,self.code,self.pw)
        self.assertFalse(x.entries())
    def test_corrupted_code(self):
        x=self.dest();vault=bytearray(R.vault_from(self.code));vault[-8]^=1
        with self.assertRaises(ValueError):x.import_code(self.doc,self.addr,R.code_from(vault),self.pw)
        self.assertFalse(x.entries())
    def test_duplicate_and_wrong_network(self):
        x=self.dest();self.restore(x)
        with self.assertRaises(ValueError):self.restore(x)
        wrong=dict(self.doc,genesis='f'*64)
        with self.assertRaises(ValueError):x.import_code(wrong,self.addr,self.code,self.pw)
        self.assertEqual(len(x.entries()),1)
    def test_backup_export_restore(self):
        path=self.root/'backup.epbtc-recovery.json';self.src.export(self.identity,self.pw,path)
        self.assertEqual(path.stat().st_mode&0o777,0o600)
        self.assertFalse(self.pw.encode() in path.read_bytes())
        x=self.dest();self.assertEqual(x.import_backup(path,self.pw).name,self.addr)
        with self.assertRaises(ValueError):self.src.export(self.identity,self.pw,path)
    def test_folder_copy_and_move(self):
        x=self.dest();p,n=x.import_folder(self.identity,self.pw,move=False)
        self.assertTrue(self.identity.exists());self.assertEqual(p.name,self.addr)
        y=R.Store(self.root/'moved');p,n=y.import_folder(self.identity,self.pw,move=True)
        self.assertFalse(self.identity.exists());self.assertEqual(p.name,self.addr)
        self.assertEqual(len(list((y.root/'migration-backups').iterdir())),1)
        self.assertEqual(W.unlock(p,self.pw)['script'],self.doc['script'])
    def test_watch_only_and_upgrade(self):
        x=self.dest();m=M.WalletModel(store=x)
        m.add_watch(self.doc,self.addr);self.assertTrue(m.identity()['watch_only'])
        with self.assertRaises(ValueError):m.prepare(self.addr,'0.5','0.001')
        with self.assertRaises(ValueError):m.recovery_info(self.pw)
        m.recover_network(self.doc,self.addr,self.code,self.pw)
        self.assertFalse(m.identity()['watch_only'])
        self.assertTrue(m.recover(self.pw))
        self.assertEqual(M.WalletModel(store=R.Store(x.root)).identity()['address'],self.addr)
    def test_unknown_fields_and_symlink_rejected(self):
        x=self.dest()
        with self.assertRaises(ValueError):x.watch(dict(self.doc,private='not-public'),self.addr)
        alias=self.root/'alias';alias.symlink_to(self.identity,target_is_directory=True)
        with self.assertRaises(ValueError):x.import_folder(alias,self.pw)
        self.assertFalse(x.entries())
    def test_bpqa_real_local_query(self):
        with contextlib.closing(E.open_db(self.src.index)) as c:
            c.execute('INSERT INTO blocks VALUES (0,?,NULL,0)',(S.GEN,))
            c.execute('INSERT INTO txs VALUES (?,0,0)',('a'*64,))
            c.execute('INSERT INTO outputs VALUES (?,0,?,123)',('a'*64,self.addr));c.commit()
        result=Q.query(self.addr,self.src.index)
        self.assertEqual(result['history']['unspent_polym_at_index_tip'],123)
        self.assertEqual(result['history']['address'],self.addr)
        self.assertTrue(result['transport'].startswith('BPQA'))
        self.assertEqual(result['snapshot']['genesis'],S.GEN)
        with self.assertRaises(ValueError):Q.query('invalid',self.src.index)
if __name__=='__main__':
    os.umask(0o077);unittest.main(verbosity=2)
