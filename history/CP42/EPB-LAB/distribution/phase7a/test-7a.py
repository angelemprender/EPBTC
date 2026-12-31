#!/usr/bin/env python3
"""7A-only engineering tests. No external addresses contacted or real funds."""
import argparse,hashlib,http.client,importlib.util,json,os,pathlib,select,signal,socket,subprocess,tempfile,time
p=argparse.ArgumentParser();p.add_argument('--package',type=pathlib.Path,required=True);a=p.parse_args()
PKG=a.package;EPB=PKG/'epbtc'
s=importlib.util.spec_from_file_location('explorer',PKG/'explorer/explorer.py');E=importlib.util.module_from_spec(s);s.loader.exec_module(E)
checks=[];kids=[];native='NOT_RUN'
def ck(ok,n):
    if not ok:raise RuntimeError(n)
    x={'check':n,'status':'PASS'};checks.append(x);print(json.dumps(x),flush=True)
def run(*args,ok=True,timeout=25):
    q=subprocess.run([str(EPB),*map(str,args)],capture_output=True,text=True,timeout=timeout)
    if ok and q.returncode:raise RuntimeError(str(args[0])+': '+q.stderr[-300:])
    return q
def d(*args,**kw):return run('discover',*args,'--public-rehearsal',**kw)
def port():
    with socket.socket() as q:q.bind(('127.0.0.1',0));return q.getsockname()[1]
def read(p):return json.loads(p.read_text())
def ids(n):return {x['id'] for x in json.loads(d('list',n/'store.json').stdout)}
def stop(q):
    if q.poll() is None:
        q.terminate()
        try:q.wait(timeout=30)
        except subprocess.TimeoutExpired:
            os.killpg(q.pid,signal.SIGKILL);q.wait()
def open_exchange(server,client,endpoint,card,expected=True):
    q=subprocess.Popen([str(EPB),'discover','serve-open',str(server/'peer.key'),str(server/'self.json'),str(server/'store.json'),endpoint,'--public-rehearsal'],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,start_new_session=True)
    kids.append(q)
    try:
        r,_,_=select.select([q.stderr],[],[],10)
        if not r or 'open discovery ready' not in q.stderr.readline():raise RuntimeError('open listener not ready')
        c=d('sync-open',client/'peer.key',client/'self.json',client/'store.json',card,ok=False)
        _,err=q.communicate(timeout=30)
        if expected and (c.returncode or q.returncode):raise RuntimeError('open exchange failed '+c.stderr[-220:]+err[-220:])
        if not expected and (not c.returncode or not q.returncode):raise RuntimeError('bad open contact accepted')
    finally:stop(q)
def wait(f,secs=45):
    end=time.monotonic()+secs
    while time.monotonic()<end:
        try:
            if f():return
        except (ValueError,RuntimeError,subprocess.SubprocessError,OSError):pass
        time.sleep(.2)
    raise RuntimeError('native timeout')
def status(n):return json.loads(run('status',n).stdout)
def native_available():
    try:
        with tempfile.TemporaryDirectory(prefix='epb7a-sock-') as t:
            with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as q:q.bind(t+'/sock');q.listen(1)
        return True
    except OSError:return False
def index_fixture(tmp):
    H=lambda n:format(n,'064x')
    a='epbrehearsal1abcde';b='epbrehearsal1fghij'
    def tx(t,addr,value,prior=None):
        return {'txid':H(t),'vin':[{'coinbase':'00'}] if prior is None else [{'txid':H(prior),'vout':0}], 'vout':[{'n':0,'value':value,'scriptPubKey':{'address':addr}}]}
    g={'height':0,'hash':E.GEN,'time':1,'tx':[tx(100,a,'0')]}
    one={'height':1,'hash':H(1),'previousblockhash':E.GEN,'time':2,'tx':[tx(101,a,'1.25')]}
    two={'height':2,'hash':H(2),'previousblockhash':H(1),'time':3,'tx':[tx(102,b,'1.25',101)]}
    alt={'height':2,'hash':H(3),'previousblockhash':H(1),'time':4,'tx':[tx(103,a,'0.2')]}
    chain=[g,one,two]
    def rpc(m,*args):
        if m=='getblockchaininfo':return {'chain':E.NETWORK,'blocks':len(chain)-1}
        if m=='getblockhash':return chain[args[0]]['hash']
        if m=='getblock':return next(x for x in chain if x['hash']==args[0])
        raise AssertionError(m)
    db=tmp/'fixture.sqlite'
    with E.open_db(db) as c:
        res=E.sync(c,rpc)
        ck(res['indexed_height']==2 and res['added']==3,'06_explorer_synthetic_index_3_blocks')
    with E.ro(db) as c:
        ck(E.query(c,['tx',H(101)])['outputs'][0]['spent_by']==H(102) and E.query(c,['address',a])['unspent_polym_at_index_tip']==0 and E.query(c,['address',b])['unspent_polym_at_index_tip']==125000000,'07_explorer_utxo_amounts_and_queries')
    chain[-1]=alt
    with E.open_db(db) as c:
        res=E.sync(c,rpc)
        ck(res['removed']==1 and res['added']==1,'08_explorer_reorg_reconciles')
    with E.ro(db) as c:
        ck(E.query(c,['tx',H(102)]) is None and E.query(c,['address',a])['unspent_polym_at_index_tip']==145000000 and E.query(c,['block','2'])['hash']==H(3),'09_stale_tx_removed_balance_restored')
    hport=port();q=subprocess.Popen([str(EPB),'explorer','serve','--db',str(db),'--port',str(hport)],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,start_new_session=True);kids.append(q)
    try:
        r,_,_=select.select([q.stdout],[],[],10)
        if not r or 'Explorer local' not in q.stdout.readline():raise RuntimeError('explorer not ready')
        def get(method,path):
            c=http.client.HTTPConnection('127.0.0.1',hport,timeout=5);c.request(method,path);r=c.getresponse();result=(r.status,r.read());c.close();return result
        ck(get('GET','/')[0]==200 and json.loads(get('GET','/api/status')[1])['indexed_tip']['height']==2,'10_http_ui_and_read_only_api')
        ck(get('POST','/api/status')[0]==405 and get('GET','/api/rpc/stop')[0]==400 and get('GET','/api/tx/not-a-hash')[0]==400,'11_no_administration_or_write_via_http')
    finally:stop(q)
def main():
    global native
    with tempfile.TemporaryDirectory(prefix='epb7a-') as t:
        tmp=pathlib.Path(t);A,B,C=[tmp/x for x in 'abc'];ep={};identity={}
        for n in (A,B,C):
            run('init',n,'--rpc-port',port(),'--public-rehearsal')
            ep[n]='127.0.0.1:'+str(port())
            identity[n]=d('card',n/'peer.key',ep[n],n/'self.json').stdout.strip()
            d('init',n/'store.json',n/'self.json')
        # No external contact: only encode a public IPv4 as metadata.
        q=d('card',A/'peer.key','1.2.3.4:39656',A/'public-example.json')
        ck(len(q.stdout.strip())==64 and run('discover','verify',A/'public-example.json',ok=False).returncode!=0 and d('verify',A/'public-example.json').returncode==0,'01_public_card_explicit_opt_in_metadata_only')
        ck(d('card',A/'peer.key','203.0.113.1:39656',A/'reserved.json',ok=False).returncode!=0 and d('card',A/'peer.key','10.0.0.1:39656',A/'private-advert.json',ok=False).returncode!=0,'02_reserved_and_private_advertisement_refused')
        # Server B starts without A's pin. A has only B's self-signed card.
        open_exchange(B,A,ep[B],B/'self.json')
        ck(ids(A)==ids(B)=={identity[A],identity[B]},'03_new_node_open_authenticated_discovery_no_prior_server_pin')
        open_exchange(B,C,ep[B],B/'self.json')
        ck(ids(C)==ids(B)==set(identity.values()),'04_second_new_node_learns_other_contact')
        d('export',C/'store.json',identity[A],C/'learned-a.json')
        open_exchange(A,C,ep[A],C/'learned-a.json')
        ck(ids(A)==ids(C)==set(identity.values()),'05_direct_open_discovery_without_B')
        index_fixture(tmp)
        d('pin',A/'store.json',identity[C],A/'c-pin.json');d('pin',C/'store.json',identity[A],C/'a-pin.json')
        w='127.0.0.1:'+str(port())
        run('peer-add',A,'c',A/'c-pin.json','dial',w);run('peer-add',C,'a',C/'a-pin.json','accept',w)
        ck(read(A/'node.json')['public_rehearsal'] and read(C/'node.json')['public_rehearsal'] and len(read(A/'node.json')['peers'])==1,'12_public_rehearsal_route_configured_without_core_changes')
        if native_available():
            qs=[]
            try:
                for n in (C,A):
                    q=subprocess.Popen([str(EPB),'run',str(n)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,start_new_session=True);qs.append(q);kids.append(q)
                wait(lambda:all(status(n)['chain']==E.NETWORK for n in (A,C)))
                wait(lambda:all(len(json.loads(run('peers',n).stdout))==1 for n in (A,C)))
                bh=json.loads(run('mine',A,2).stdout)[-1]
                wait(lambda:status(C)['bestblockhash']==bh)
                db=tmp/'real.sqlite'
                r=json.loads(run('explorer','sync','--node',C,'--db',db).stdout)
                with E.ro(db) as c:
                    b=E.query(c,['block','2'])
                    tx=E.query(c,['tx',b['transactions'][0]])
                    ck(r['indexed_height']==2 and b['hash']==bh and tx['height']==2 and tx['confirmations_at_index_tip']==1,'13_native_Core_propagation_and_actual_explorer_index')
                native='PASS'
            finally:
                for q in reversed(qs):stop(q)
        else:native='BLOCKED_AF_UNIX'
        print(json.dumps({'status':'PASS','checks':checks,'native_route_and_explorer':native,'internet':'NOT_TESTED','scope':'CP34 public-capable rehearsal, loopback only; synthetic index explicitly separate'}),flush=True)
try:main()
except Exception as e:
    print(json.dumps({'status':'FAIL','checks':checks,'native_route_and_explorer':native,'error':str(e)}),flush=True);raise
finally:
    for q in reversed(kids):stop(q)
