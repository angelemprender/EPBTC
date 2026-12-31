#!/usr/bin/env python3
"""Independent read-only EPBTC explorer, private rehearsal. RPC indexer separate from HTTP."""
import argparse,decimal,hashlib,html,http.server,json,os,pathlib,re,sqlite3,subprocess,sys,urllib.parse
GEN='4151cf472324d641ce1b33e1ceb727384dbc839f7c53d62f5d20b612d7f47bb4'
NETWORK='epbtc-candidate'
HASH=re.compile(r'[0-9a-f]{64}\Z')
ROOT=pathlib.Path(__file__).resolve().parents[1]
def need(ok,msg):
    if not ok:raise ValueError(msg)
def validhash(s):return isinstance(s,str) and HASH.fullmatch(s) is not None
def total(value):
    v=decimal.Decimal(str(value))*100000000
    need(v==v.to_integral_value() and 0<=v<=2100000000000000,'invalid amount')
    return int(v)
def path_db(p):
    p=p.expanduser().absolute()
    need(not p.is_symlink(),'DB symlink prohibited')
    return p
def open_db(p):
    p=path_db(p)
    p.parent.mkdir(parents=True,exist_ok=True)
    conn=sqlite3.connect(p,timeout=10)
    conn.executescript("""
      PRAGMA foreign_keys=ON;
      CREATE TABLE IF NOT EXISTS identity(genesis TEXT PRIMARY KEY);
      CREATE TABLE IF NOT EXISTS blocks(height INTEGER PRIMARY KEY, hash TEXT UNIQUE NOT NULL, prev TEXT, time INTEGER NOT NULL);
      CREATE TABLE IF NOT EXISTS txs(txid TEXT PRIMARY KEY,height INTEGER REFERENCES blocks(height) ON DELETE CASCADE,position INTEGER NOT NULL);
      CREATE TABLE IF NOT EXISTS outputs(txid TEXT REFERENCES txs(txid) ON DELETE CASCADE,n INTEGER,address TEXT,polym INTEGER NOT NULL,PRIMARY KEY(txid,n));
      CREATE TABLE IF NOT EXISTS spends(prevtx TEXT,prevn INTEGER,txid TEXT REFERENCES txs(txid) ON DELETE CASCADE,PRIMARY KEY(prevtx,prevn));
      CREATE INDEX IF NOT EXISTS output_address ON outputs(address);
    """)
    conn.execute("INSERT OR IGNORE INTO identity VALUES (?)",(GEN,))
    need(conn.execute("SELECT genesis FROM identity").fetchall()==[(GEN,)],'wrong database scope')
    conn.commit()
    return conn
def rpc_source(node):
    node=node.expanduser().resolve()
    cfg=json.loads((node/'node.json').read_text())
    port=cfg['rpc_port'];need(type(port) is int and 1024<=port<=65535,'bad rpc port')
    binary=ROOT/'node/bin/bitcoin-cli'
    def rpc(method,*args):
        need(method in ('getblockchaininfo','getblockhash','getblock'),'RPC not allowed')
        r=subprocess.run([str(binary),'-chain='+NETWORK,'-conf='+str(node/'empty.conf'),'-datadir='+str(node/'data'),'-rpcconnect=127.0.0.1','-rpcport='+str(port),'-rpcclienttimeout=10','-stdin',method],input=''.join(str(x)+'\n' for x in args),capture_output=True,text=True,timeout=20,check=True)
        return json.loads(r.stdout,parse_float=decimal.Decimal)
    # bitcoin-cli emits a bare hash for getblockhash (not JSON).
    def get(method,*args):
        if method!='getblockhash':return rpc(method,*args)
        r=subprocess.run([str(binary),'-chain='+NETWORK,'-conf='+str(node/'empty.conf'),'-datadir='+str(node/'data'),'-rpcconnect=127.0.0.1','-rpcport='+str(port),'-rpcclienttimeout=10','-stdin',method],input=str(args[0])+'\n',capture_output=True,text=True,timeout=20,check=True)
        h=r.stdout.strip();need(validhash(h),'invalid block hash');return h
    return get
def sync(conn,rpc,maxblocks=200):
    need(1<=maxblocks<=1000,'range 1..1000')
    info=rpc('getblockchaininfo')
    need(info['chain']==NETWORK and rpc('getblockhash',0)==GEN,'wrong source chain')
    end=int(info['blocks']);need(end>=0,'invalid tip')
    conn.execute('BEGIN IMMEDIATE')
    try:
        last=conn.execute('SELECT MAX(height) FROM blocks').fetchone()[0]
        h=-1 if last is None else last
        old=h
        # Reconcile the index against the active chain (including shorter branch).
        while h>=0:
            saved=conn.execute('SELECT hash FROM blocks WHERE height=?',(h,)).fetchone()[0]
            if h<=end and rpc('getblockhash',h)==saved:break
            h-=1
        conn.execute('DELETE FROM blocks WHERE height>?',(h,))
        start=h+1;stop=min(end,h+maxblocks)
        prev=None if h<0 else conn.execute('SELECT hash FROM blocks WHERE height=?',(h,)).fetchone()[0]
        for height in range(start,stop+1):
            bh=rpc('getblockhash',height)
            b=rpc('getblock',bh,2)
            need(validhash(bh) and b['hash']==bh and b['height']==height and (height==0 and bh==GEN or height>0 and b.get('previousblockhash')==prev),'chain moved; retry')
            conn.execute('INSERT INTO blocks VALUES(?,?,?,?)',(height,bh,prev,int(b['time'])))
            for position,tx in enumerate(b['tx']):
                t=tx['txid'];need(validhash(t),'invalid txid')
                conn.execute('INSERT INTO txs VALUES(?,?,?)',(t,height,position))
                for i in tx['vin']:
                    if 'coinbase' in i:continue
                    need(validhash(i['txid']) and type(i['vout']) is int and i['vout']>=0,'invalid outpoint')
                    conn.execute('INSERT INTO spends VALUES(?,?,?)',(i['txid'],i['vout'],t))
                for o in tx['vout']:
                    n=o['n'];need(type(n) is int and n>=0,'invalid output')
                    addr=o['scriptPubKey'].get('address')
                    need(addr is None or isinstance(addr,str) and len(addr)<=128,'invalid address')
                    conn.execute('INSERT INTO outputs VALUES(?,?,?,?)',(t,n,addr,total(o['value'])))
            prev=bh
        tip=conn.execute('SELECT height,hash FROM blocks ORDER BY height DESC LIMIT 1').fetchone()
        need(tip is not None and rpc('getblockhash',tip[0])==tip[1],'chain moved before commit; retry')
        conn.commit()
        return {'indexed_height':tip[0],'indexed_hash':tip[1],'node_height':end,'added':max(0,stop-start+1),'removed':max(0,old-h),'genesis':GEN,'scope':'rehearsal'}
    except BaseException:
        conn.rollback();raise
def ro(p):
    conn=sqlite3.connect(path_db(p).as_uri()+'?mode=ro',uri=True,timeout=5)
    conn.row_factory=sqlite3.Row
    conn.execute('PRAGMA query_only=ON')
    need([r[0] for r in conn.execute('SELECT genesis FROM identity')]==[GEN],'wrong index scope')
    return conn
def query(conn,parts):
    top=conn.execute('SELECT height,hash,time FROM blocks ORDER BY height DESC LIMIT 1').fetchone()
    if parts==['status']:
        return {'network':NETWORK,'scope':'rehearsal; no value','indexed_tip':dict(top) if top else None,'genesis':GEN,'index_is_snapshot':True}
    need(top is not None,'empty index')
    if len(parts)!=2:raise ValueError('unsupported route')
    k,v=parts
    if k=='block' and re.fullmatch(r'[0-9]{1,9}',v):
        b=conn.execute('SELECT * FROM blocks WHERE height=?',(int(v),)).fetchone()
        if not b:return None
        out=dict(b);out['confirmations_at_index_tip']=top['height']-b['height']+1
        out['transactions']=[r[0] for r in conn.execute('SELECT txid FROM txs WHERE height=? ORDER BY position LIMIT 1000',(int(v),))]
        out['transactions_limit']=1000
        return out
    if k=='tx' and validhash(v):
        tx=conn.execute('SELECT * FROM txs WHERE txid=?',(v,)).fetchone()
        if not tx:return None
        out=dict(tx);out['confirmations_at_index_tip']=top['height']-tx['height']+1
        out['outputs']=[dict(r) for r in conn.execute('SELECT o.n,o.address,o.polym,s.txid AS spent_by FROM outputs o LEFT JOIN spends s ON s.prevtx=o.txid AND s.prevn=o.n WHERE o.txid=? ORDER BY o.n LIMIT 1000',(v,))]
        out['inputs']=[dict(r) for r in conn.execute('SELECT prevtx,prevn FROM spends WHERE txid=? LIMIT 1000',(v,))]
        out['entry_limit']=1000;return out
    if k=='address' and re.fullmatch(r'[a-zA-Z0-9]{8,128}',v):
        rows=conn.execute('SELECT o.txid,o.n,o.polym,s.txid AS spent_by FROM outputs o LEFT JOIN spends s ON s.prevtx=o.txid AND s.prevn=o.n WHERE o.address=? ORDER BY o.txid,o.n LIMIT 200',(v,)).fetchall()
        bal=conn.execute('SELECT COALESCE(SUM(o.polym),0) FROM outputs o LEFT JOIN spends s ON s.prevtx=o.txid AND s.prevn=o.n WHERE o.address=? AND s.txid IS NULL',(v,)).fetchone()[0]
        return {'address':v,'unspent_polym_at_index_tip':bal,'outputs':[dict(r) for r in rows],'output_limit':200}
    raise ValueError('unsupported route')
PAGE='''<!doctype html><html lang="es"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>EPBTC Explorer</title><style>body{margin:0;background:#f3f5f6;font:16px system-ui;color:#14252e}main{max-width:860px;margin:45px auto;padding:20px}header{border-bottom:1px solid #bcc9cb;padding:0 0 18px}h1{font-size:29px;margin:0 0 8px}p{color:#52666c}.panel{background:white;border:1px solid #dbe4e6;border-radius:12px;padding:20px;margin:20px 0}form{display:flex;gap:10px;flex-wrap:wrap}input,select,button{font:inherit;padding:10px;border:1px solid #bdcacb;border-radius:7px}input{flex:1;min-width:170px}button{background:#0e645d;color:white;border:0}pre{white-space:pre-wrap;overflow-wrap:anywhere;font-size:14px;line-height:1.55}small{color:#52666c}</style><main><header><h1>EPBTC Explorer</h1><p>Registro independiente · ensayo sin valor</p></header><section class="panel"><form id="search"><select id="kind" aria-label="Tipo de consulta"><option value="block">Bloque por altura</option><option value="tx">Transacción por TXID</option><option value="address">Dirección</option></select><input id="value" required placeholder="Valor de búsqueda" aria-label="Valor"><button>Consultar</button></form><p><small>Consulta un índice local de la cadena confirmada; puede estar atrasado respecto al nodo.</small></p></section><section class="panel"><pre id="result" role="status">Cargando índice…</pre></section><script>const out=document.getElementById('result');async function load(path){try{const r=await fetch(path);out.textContent=JSON.stringify(await r.json(),null,2)}catch(e){out.textContent='No se pudo consultar el índice.'}}document.getElementById('search').addEventListener('submit',e=>{e.preventDefault();load('/api/'+document.getElementById('kind').value+'/'+encodeURIComponent(document.getElementById('value').value))});load('/api/status')</script></main></html>'''
def handler(db):
    class H(http.server.BaseHTTPRequestHandler):
        protocol_version='HTTP/1.0'
        def log_message(self,*args):pass
        def do_GET(self):
            try:
                path=urllib.parse.urlsplit(self.path)
                if path.query or len(self.path)>512:raise ValueError('bad path')
                if path.path=='/':code,ctype,body=200,'text/html; charset=utf-8',PAGE.encode()
                elif path.path.startswith('/api/'):
                    parts=[urllib.parse.unquote(x) for x in path.path[5:].split('/')]
                    with ro(db) as c:
                        c.execute('BEGIN')
                        data=query(c,parts)
                    code=200 if data is not None else 404
                    ctype='application/json';body=json.dumps(data if data is not None else {'error':'not indexed'},ensure_ascii=True).encode()
                else:raise ValueError('bad path')
            except (ValueError,sqlite3.Error):
                code,ctype,body=400,'application/json',b'{"error":"invalid request or index unavailable"}'
            self.send_response(code);self.send_header('Content-Type',ctype);self.send_header('Content-Length',str(len(body)));self.send_header('X-Content-Type-Options','nosniff');self.send_header('Cache-Control','no-store');self.end_headers();self.wfile.write(body)
        def do_POST(self):self.send_error(405)
    return H
def main():
    os.umask(0o077)
    p=argparse.ArgumentParser();sub=p.add_subparsers(dest='op',required=True)
    s=sub.add_parser('sync');s.add_argument('--node',type=pathlib.Path,required=True);s.add_argument('--db',type=pathlib.Path,required=True);s.add_argument('--max-blocks',type=int,default=200)
    s=sub.add_parser('serve');s.add_argument('--db',type=pathlib.Path,required=True);s.add_argument('--port',type=int,default=8788)
    a=p.parse_args()
    if a.op=='sync':
        node=a.node.resolve();db=a.db.resolve()
        need(node not in db.parents and ROOT not in db.parents,'index must be external to node and software')
        with open_db(db) as c:print(json.dumps(sync(c,rpc_source(node),a.max_blocks)))
    else:
        need(1024<=a.port<=65535,'invalid port')
        with ro(a.db) as c:query(c,['status'])
        print(f'EPBTC Explorer local: http://127.0.0.1:{a.port}',flush=True)
        with http.server.HTTPServer(('127.0.0.1',a.port),handler(a.db)) as server:server.serve_forever()
if __name__=='__main__':
    try:main()
    except (ValueError,OSError,sqlite3.Error,subprocess.SubprocessError) as e:print('Explorer:',type(e).__name__,file=sys.stderr);sys.exit(1)
