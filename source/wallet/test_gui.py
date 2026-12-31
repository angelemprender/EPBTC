"""Real Tk smoke test under an isolated graphical server; mock dialogs only for input.
No screenshots or output of secrets; all identities are disposable."""
import os,pathlib,secrets,tempfile,unittest,time
from unittest.mock import patch
import tkinter as tk
import wallet_gui as G
import wallet_model as M
import wallet_store as R
import wallet_i18n as L
def children(root):
    for w in root.winfo_children():
        yield w
        yield from children(w)
def texts(root):
    out=[]
    for w in children(root):
        if isinstance(w,(tk.Label,tk.Button)):
            out.append(w.cget('text'))
    return out
def button(root,label):
    return next(w for w in children(root) if isinstance(w,tk.Button) and w.cget('text')==label)
class GUI(unittest.TestCase):
    def setUp(self):
        self.ctx=tempfile.TemporaryDirectory(prefix='epbtc-wallet-gui-test-')
        self.p=pathlib.Path(self.ctx.name);self.pw=secrets.token_urlsafe(32)
        self.store=R.Store(self.p/'source');self.store.set_language('es')
        self.model=M.WalletModel(store=self.store)
        self.model.create(3,self.pw,'es')
        self.root=tk.Tk();self.app=G.App(self.root,self.model)
        self.root.update()
    def tearDown(self):
        self.app.close();self.ctx.cleanup()
    def test_pages_and_live_language_change(self):
        a=self.app
        a.balance={'spendable_polym':105000000,'confirmed_unspent_polym':105000000,'snapshot_next_height':165}
        a.refreshed((a.balance,None,None));self.root.update()
        content=' '.join(texts(self.root))
        self.assertIn('SALDO DISPONIBLE',content)
        for bad in ['CANDIDATO','candidata','164','Saldo local']:
            self.assertNotIn(bad,content)
        self.assertEqual(self.root.title(),'EPBTC Wallet')
        button(self.root,'Configuración').invoke();self.root.update()
        self.assertIn('Altura del nodo: 164',texts(self.root))
        def choose():
            button(self.root,'English').invoke()
        self.root.after(100,choose)
        button(self.root,'Español').invoke();self.root.update()
        self.assertIn('Settings',texts(self.root))
        self.assertEqual(self.store.language(),'en')
        for page,label in [('Summary','AVAILABLE BALANCE'),('Receive','Your receiving address'),('Send','New transfer'),('History','Confirmed outputs'),('Settings','Language')]:
            button(self.root,page).invoke();self.root.update();self.assertIn(label,texts(self.root))
    def test_txt_import_dialog_autofills(self):
        f=self.store.recovery_path(self.model.wallet)
        data={}
        def drive():
            win=next(w for w in children(self.root) if isinstance(w,G.IdentityDialog))
            button(win,'Cargar recuperación TXT').invoke()
            data['address_ok']=(win.addr.get()==self.model.identity()['address'])
            data['code_loaded']=win.code.get().startswith('EPBTC1.')
            win.pw.insert(0,self.pw)
            button(win,'Aceptar').invoke()
        with patch.object(G,'ask_open',return_value=str(f)):
            self.root.after(100,drive);d=G.IdentityDialog(self.root,False)
        self.assertTrue(data['address_ok'] and data['code_loaded'])
        doc,addr,code,pw,date=d.result
        x=R.Store(self.p/'restored');p=x.import_code(doc,addr,code,pw,'en',date)
        self.assertEqual(p.name,self.model.identity()['address'])
    def test_private_info_ui_confirmation_password(self):
        result={}
        keys=self.model.private_keys(self.pw)
        def inspect():
            dialogs=[w for w in children(self.root) if isinstance(w,tk.Toplevel) and w.title()=='Claves privadas']
            if not dialogs:
                if self.app.busy:self.root.after(50,inspect)
                return
            win=dialogs[0];values=[w.get('1.0','end').strip() for w in children(win) if isinstance(w,tk.Text)]
            result['ok']=values==[keys['classical'],keys['pq']]
            button(win,'Cerrar').invoke()
        with patch.object(G,'yesno_box',return_value=True),patch.object(self.app,'get_secret',return_value=self.pw):
            self.app.show_private();self.root.after(100,inspect)
            end=time.monotonic()+20
            while 'ok' not in result and time.monotonic()<end:self.root.update();time.sleep(.02)
        self.assertTrue(result.get('ok',False))
if __name__=='__main__':os.umask(0o077);unittest.main(verbosity=2)
