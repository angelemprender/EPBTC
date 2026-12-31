"""GUI application boundary. Reuses CP35 SDK and wallet; no new consensus rules."""
import contextlib, copy, json, os, pathlib, re, sqlite3, stat, subprocess, sys
import epbtc_sdk as S
import wallet as W

SUITES={1:'Ed25519 + ML-DSA-65',2:'Ed25519 + SLH-DSA-SHAKE-128f',3:'Ed25519 + ML-DSA-87'}
def amount_text(n):
    S.integer(n);return f'{n//100_000_000:,}.{n%100_000_000:08d}'.replace(',',' ')
def parse_epbtc(text):
    # No floats, exponents, negative values, or hidden rounding.
    S.need(isinstance(text,str) and re.fullmatch(r'(0|[1-9][0-9]{0,7})(\.[0-9]{1,8})?',text) is not None,'Usa hasta ocho decimales, con punto (ej. 1.25).')
    whole,_,frac=text.partition('.')
    return S.integer(int(whole)*100_000_000+int(frac.ljust(8,'0')))
def preview(plan):
    S.validate_plan(plan)
    return {'source':plan['source'],'destination':plan['destination'],'amount':amount_text(plan['amount_polym']),'fee':amount_text(plan['fee_polym']),'change':amount_text(plan['change_polym']),'total':amount_text(plan['amount_polym']+plan['fee_polym']),'amount_polym':plan['amount_polym'],'fee_polym':plan['fee_polym'],'change_polym':plan['change_polym'],'total_polym':plan['amount_polym']+plan['fee_polym'],'inputs':len(plan['inputs']),'height':plan['height']}
def separated(a,b):
    return a!=b and a not in b.parents and b not in a.parents
def location(p,others=()):
    p=pathlib.Path(p).expanduser().absolute()
    r=p.resolve()
    S.need(p==r and separated(r,S.ROOT) and all(separated(r,q) for q in others if q is not None),'Ruta separada y sin enlaces simbólicos requerida.')
    return r
class WalletModel:
    def __init__(self,node_factory=S.Node):
        self.wallet=None; self.doc=None; self.node_path=None; self.node=None; self.index=None
        self._node_factory=node_factory; self._draft=None; self._signed=None
    def clear_draft(self):
        self._draft=None;self._signed=None
    def open(self,path):
        p=location(path,(self.node_path,self.index));doc=W.pub(p);W.private(p/'vault.gpg')
        self.clear_draft();self.wallet=p;self.doc=doc
        return self.identity()
    def create(self,path,suite,password):
        p=location(path,(self.node_path,self.index))
        W.create(p,suite,password);return self.open(p)
    def import_role(self,path,public,vault,password):
        p=location(path,(self.node_path,self.index))
        W.import_role(p,public,vault,password);return self.open(p)
    def recover(self,password):
        self.require_wallet();return W.unlock(self.wallet,password)['script']==S.public_script(self.doc).hex()
    def attach(self,path):
        p=location(path,(self.wallet,self.index)); W.private(p,True)
        n=self._node_factory(p); n.check()
        self.clear_draft();self.node_path=p;self.node=n
    def disconnect(self):
        self.clear_draft();self.node_path=None;self.node=None
    def set_index(self,path):
        p=location(path,(self.wallet,self.node_path))
        S.need(p.suffix in ('.sqlite','.db','.sqlite3'),'Archivo de índice .sqlite o .db requerido.')
        self.check_index_path(p)
        self.index=p
    def check_index_path(self,p):
        # Never modify a pre-existing unrelated SQLite file.
        S.need(p.parent.is_dir() and p.parent.stat().st_uid==os.getuid() and not (p.parent.stat().st_mode & 0o022),'El índice debe estar en una carpeta propia no modificable por terceros.')
        if p.exists() or p.is_symlink():
            W.private(p)
            try:
                with contextlib.closing(sqlite3.connect(p.as_uri()+'?mode=ro',uri=True,timeout=5)) as c:
                    S.need(c.execute('SELECT genesis FROM identity').fetchall()==[(S.GEN,)],'Índice de otra red.')
            except sqlite3.Error:raise ValueError('El archivo existente no es un índice EPBTC; selecciona uno nuevo.')
    def require_wallet(self):S.need(self.wallet is not None and self.doc is not None,'Primero abre o crea una billetera.')
    def require_node(self):S.need(self.node is not None,'Primero conecta tu nodo local de ensayo.')
    def identity(self):
        self.require_wallet()
        return {'address':S.address(S.public_script(self.doc)),'suite':self.doc['suite'],'suite_text':SUITES[self.doc['suite']],'role':self.doc.get('role')}
    def refresh(self):
        self.require_wallet();self.require_node()
        b=self.node.balance(self.doc);S.need(b['address']==self.identity()['address'],'El saldo no corresponde a la billetera.')
        return b
    def prepare(self,dest,amount,fee):
        self.clear_draft();self.require_wallet();self.require_node()
        s=S.decode_address(dest);n=parse_epbtc(amount);f=parse_epbtc(fee)
        plan=self.node.plan(self.doc,S.address(s),n,f)
        p=preview(plan)
        S.need(p['source']==self.identity()['address'] and p['destination']==dest and p['amount_polym']==n and p['fee_polym']==f,'El plan no coincide con lo autorizado.')
        self._draft=copy.deepcopy(plan);return p
    def sign(self,password,*,authorized=False):
        S.need(authorized is True and self._draft is not None and self._signed is None,'Requiere autorización expresa de firma.')
        self.require_wallet();self.require_node()
        self.node.recheck(self._draft)
        signed=W.sign(self.wallet,self._draft,password);self.node.test(self._draft,signed)
        self._signed=copy.deepcopy(signed)
        return {'txid':signed['txid'],'vsize':signed['vsize'],'summary':preview(self._draft)}
    def broadcast(self,*,approved=False):
        S.need(approved is True and self._draft is not None and self._signed is not None,'Requiere autorización expresa de envío.')
        self.require_node()
        # Consume pending state even on RPC failure: no automatic retry.
        p,s=self._draft,self._signed;self.clear_draft()
        return self.node.broadcast(p,s,approved=True)
    def history(self):
        self.require_wallet(); S.need(self.index is not None,'Selecciona un índice del explorador.')
        sys.path.insert(0,str(S.ROOT/'explorer'))
        try:
            import explorer
            with contextlib.closing(explorer.ro(self.index)) as c:
                c.execute('BEGIN')
                return {'snapshot':explorer.query(c,['status']),'history':explorer.query(c,['address',self.identity()['address']])}
        finally:sys.path.pop(0)
    def sync_index(self):
        self.require_node(); S.need(self.index is not None,'Selecciona un índice del explorador.')
        self.check_index_path(self.index)
        self.node.check()
        q=subprocess.run([sys.executable,'-B',str(S.ROOT/'explorer/explorer.py'),'sync','--node',str(self.node_path),'--db',str(self.index)],capture_output=True,text=True,timeout=180)
        S.need(q.returncode==0,'Índice local no sincronizado.')
        return json.loads(q.stdout)
