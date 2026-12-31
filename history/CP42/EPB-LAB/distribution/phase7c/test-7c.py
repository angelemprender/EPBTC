#!/usr/bin/env python3
"""CP37 integrated rehearsal on three independent local processes; no external addresses."""
import argparse,contextlib,json,os,pathlib,secrets,select,signal,socket,subprocess,sys,tempfile,time
p=argparse.ArgumentParser();p.add_argument('--package',type=pathlib.Path,required=True);a=p.parse_args()
PKG=a.package;EPB=PKG/'epbtc'
sys.path.insert(0,str(PKG/'wallet'));sys.path.insert(0,str(PKG/'lab'));sys.path.insert(0,str(PKG/'explorer'))
import epbtc_sdk as S,wallet_model as M,network_report as R,explorer as E
checks=[];kids=[];stage='preflight';native='NOT_RUN'
def ck(ok,n,**metrics):
    if not ok:raise RuntimeError(n)
    x={'check':n,'status':'PASS',**metrics};checks.append(x);print(json.dumps(x),flush=True)
def run(*args,timeout=30,ok=True):
    q=subprocess.run([str(EPB),*map(str,args)],capture_output=True,text=True,timeout=timeout)
    if ok and q.returncode:raise RuntimeError('local command '+str(args[0])+' failed')
    return q
def d(*args,**kwargs):return run('discover',*args,'--public-rehearsal',**kwargs)
def load(p):return json.loads(p.read_bytes())
def ports(count):
    # Reserve simultaneously so every selected port is distinct; sockets released before use.
    with contextlib.ExitStack() as stk:
        out=[]
        for _ in range(count):
            q=stk.enter_context(socket.socket());q.bind(('127.0.0.1',0));out.append(q.getsockname()[1])
        return out
def stop(q):
    if q.poll() is None:
        q.terminate()
        try:q.wait(timeout=35)
        except subprocess.TimeoutExpired:os.killpg(q.pid,signal.SIGKILL);q.wait()
def stop_all():
    for q in reversed(kids):
        with contextlib.suppress(Exception):stop(q)
def popen(*args,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL):
    q=subprocess.Popen([str(EPB),*map(str,args)],stdout=stdout,stderr=stderr,start_new_session=True);kids.append(q);return q
def ensure_live(active):
    if any(p.poll() is not None for p in active):raise RuntimeError('node supervisor exited')
def wait(f,active=(),secs=100):
    end=time.monotonic()+secs
    while time.monotonic()<end:
        ensure_live(active)
        try:
            if f():return
        except (ValueError,RuntimeError,OSError,subprocess.SubprocessError,KeyError):pass
        time.sleep(.35)
    raise RuntimeError('local synchronization timeout')
def local_available():
    try:
        with tempfile.TemporaryDirectory(prefix='epb7c-sock-') as t:
            with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as q:q.bind(t+'/s');q.listen(1)
        return True
    except OSError:return False
def exchange(server,client,server_ep):
    q=popen('discover','serve-open',server/'peer.key',server/'self.json',server/'store.json',server_ep,'--public-rehearsal',stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    try:
        ready,_,_=select.select([q.stderr],[],[],12)
        if not ready or 'open discovery ready' not in q.stderr.readline().decode(errors='replace'):raise RuntimeError('discovery listener not ready')
        d('sync-open',client/'peer.key',client/'self.json',client/'store.json',server/'self.json',timeout=40)
        q.communicate(timeout=40);S.need(q.returncode==0,'discovery exchange failed')
    finally:stop(q)
def ids(n):return {x['id'] for x in json.loads(d('list',n/'store.json').stdout)}
def core_info(n):return R.rpc(n,'getblockchaininfo')
def tip(n):return core_info(n)['bestblockhash']
def connected(n):return sum(1 for peer in R.rpc(n,'getpeerinfo') if peer.get('version',0)>0)
def mempool(n,tx):return tx in R.rpc(n,'getrawmempool')
def new_node(n):return popen('run',n)
def wait_ready(n,q):wait(lambda:core_info(n)['chain']==S.NETWORK and R.rpc(n,'getblockhash',0)==S.GEN,[q],secs=55)
def eqtips(nodes,h,expected):
    return all(core_info(n)['blocks']==h and tip(n)==expected for n in nodes)
def send(m,dest,amount,fee,password):
    pr=m.prepare(dest,amount,fee);ss=m.sign(password,authorized=True)
    S.need(ss['summary']==pr,'wallet review mismatch')
    return m.broadcast(approved=True)
def index(n,db,address,txs):
    r=json.loads(run('explorer','sync','--node',n,'--db',db,timeout=180).stdout)
    with contextlib.closing(E.ro(db)) as c:
        c.execute('BEGIN')
        bal=E.query(c,['address',address])['unspent_polym_at_index_tip']
        seen={tx:E.query(c,['tx',tx])['height'] for tx in txs}
        status=E.query(c,['status'])
    return r,bal,seen,status['indexed_tip']
def main():
    global stage,native
    os.umask(0o077)
    if not local_available():
        native='BLOCKED_AF_UNIX'
        return {'status':'BLOCKED','checks':checks,'native_network':native,'internet':'NOT_TESTED','scope':'no native test was executed; requires Mint'}
    with tempfile.TemporaryDirectory(prefix='epb7c-') as t, contextlib.ExitStack() as cleanup:
        cleanup.callback(stop_all)
        tmp=pathlib.Path(t);A,B,C=[tmp/x for x in ('a','b','c')];nodes=[A,B,C]
        p=ports(8);eps={n:'127.0.0.1:'+str(p[i+3]) for i,n in enumerate(nodes)};ident={}
        stage='identity_and_discovery'
        for i,n in enumerate(nodes):
            run('init',n,'--rpc-port',p[i],'--public-rehearsal')
            ident[n]=d('card',n/'peer.key',eps[n],n/'self.json').stdout.strip()
            d('init',n/'store.json',n/'self.json')
        ck(len(set(ident.values()))==3,'01_three_disposable_node_identities')
        exchange(B,A,eps[B]);exchange(B,C,eps[B])
        ck(ids(A)=={ident[A],ident[B]} and ids(B)==ids(C)==set(ident.values()),'02_discovery_contacts_from_operator_selected_peer')
        for x,y in ((A,B),(B,A),(B,C),(C,B)):d('pin',x/'store.json',ident[y],x/(y.name+'-pin.json'))
        w1='127.0.0.1:'+str(p[6]);w2='127.0.0.1:'+str(p[7])
        for x,y,mode,w in ((A,B,'dial',w1),(B,A,'accept',w1),(C,B,'dial',w2),(B,C,'accept',w2)):
            run('peer-add',x,y.name,x/(y.name+'-pin.json'),mode,w)
        ck([len(load(n/'node.json')['peers']) for n in nodes]==[1,2,1] and all(peer['wire'].startswith('127.0.0.1:') for n in nodes for peer in load(n/'node.json')['peers']),'03_pinned_chain_topology_loopback_only')
        stage='wallets_and_two_nodes'
        models=[M.WalletModel() for _ in nodes];pw=[secrets.token_urlsafe(32) for _ in nodes]
        # All suites used locally; B's suite 3 and C's suite 2 are distinct.
        wallet_suites=[1,3,2]
        addr=[m.create(tmp/('w'+n.name),suite,secret)['address'] for m,n,suite,secret in zip(models,nodes,wallet_suites,pw)]
        ck(len(set(addr))==3 and [m.identity()['suite'] for m in models]==wallet_suites,'04_three_encrypted_wallets_all_suites')
        qb=new_node(B);wait_ready(B,qb);qa=new_node(A);wait_ready(A,qa)
        active=[qa,qb];ma,mb,mc=models
        ma.attach(A);mb.attach(B)
        wait(lambda:connected(A)==1 and connected(B)==1,active,secs=150)
        ck(R.rpc(A,'getblockhash',0)==R.rpc(B,'getblockhash',0)==S.GEN,'05_two_Core_nodes_connected_through_BPQA')
        stage='mining_and_A_to_B'
        blocks=ma.node.mine(addr[0],101);S.need(len(blocks)==101,'mining count')
        wait(lambda:eqtips([A,B],101,blocks[-1]),active,secs=150)
        ck(ma.refresh()['spendable_polym']>=100000000 and mb.refresh()['spendable_polym']==0,'06_mature_reward_and_second_node_sync',height=101)
        tx1=send(ma,addr[1],'1','0.001',pw[0])
        wait(lambda:mempool(B,tx1),active,secs=120)
        ck(mempool(A,tx1) and mempool(B,tx1),'07_A_to_B_transaction_relay')
        b=mb.node.mine(addr[1],1)[0];wait(lambda:eqtips([A,B],102,b),active,secs=120)
        ck(mb.refresh()['spendable_polym']==100000000,'08_B_mines_confirmation_and_wallet_receives',height=102)
        stage='third_node_late_join'
        qc=new_node(C);wait_ready(C,qc);active.append(qc);mc.attach(C)
        wait(lambda:connected(B)==2 and connected(C)==1 and eqtips(nodes,102,b),active,secs=180)
        ck(mc.refresh()['spendable_polym']==0,'09_late_node_catches_up_through_B',height=102)
        stage='B_to_C_and_C_to_A'
        tx2=send(mb,addr[2],'0.4','0.002',pw[1])
        wait(lambda:mempool(A,tx2) and mempool(C,tx2),active,secs=120)
        ck(True,'10_B_to_C_transaction_propagates_all_nodes')
        c=mc.node.mine(addr[2],1)[0];wait(lambda:eqtips(nodes,103,c),active,secs=150)
        ck(mb.refresh()['spendable_polym']==59800000 and mc.refresh()['spendable_polym']==40000000,'11_confirmed_B_change_C_receipt',height=103)
        tx3=send(mc,addr[0],'0.1','0.005',pw[2])
        wait(lambda:mempool(A,tx3) and mempool(B,tx3),active,secs=120)
        ck(True,'12_suite_2_sender_relay_via_B_to_A')
        a_tip=ma.node.mine(addr[0],1)[0];wait(lambda:eqtips(nodes,104,a_tip),active,secs=150)
        ck(mc.refresh()['spendable_polym']==29500000,'13_suite_2_confirmed_spend_and_change',height=104)
        stage='restart_and_catch_up'
        stop(qc);active.remove(qc)
        wait(lambda:connected(B)==1,active,secs=75)
        b_tip=mb.node.mine(addr[1],2)[-1];wait(lambda:eqtips([A,B],106,b_tip),active,secs=120)
        qc=new_node(C);wait_ready(C,qc);active.append(qc)
        wait(lambda:connected(B)==2 and connected(C)==1 and eqtips(nodes,106,b_tip),active,secs=180)
        ck(True,'14_restart_C_catch_up_new_blocks',height=106)
        stage='three_independent_reports_and_indexes'
        txs={tx1:102,tx2:103,tx3:104}
        queries=[f'{h}:{tx}' for tx,h in txs.items()]
        reports=[R.capture(n,queries) for n in nodes]
        match=R.compare(reports)
        ck(match['status']=='MATCH' and match['checked_transactions']==3 and match['height']==106,'15_three_node_UTXO_commitment_and_tx_inclusion',height=106,utxo_count=match['utxo_count'])
        for i,(n,m,w) in enumerate(zip(nodes,models,addr),1):
            r,bal,seen,tipinfo=index(n,tmp/('index'+str(i)+'.sqlite'),w,txs)
            S.need(seen==txs and tipinfo['hash']==b_tip and r['indexed_height']==106,'explorer tip or transaction mismatch')
            S.need(bal==m.refresh()['confirmed_unspent_polym'],'index disagrees with local confirmed UTXO')
        ck(True,'16_three_independent_explorers_match_local_confirmed_UTXO')
        native='PASS'
        return {'status':'PASS','checks':checks,'native_network':native,'internet':'NOT_TESTED','scope':'three processes on one host, loopback only; all keys, wallets and balances disposable','comparison':match}
def interrupted(*_):raise RuntimeError('operator interrupted')
signal.signal(signal.SIGTERM,interrupted);signal.signal(signal.SIGINT,interrupted)
result=None
try:
    result=main()
except Exception as e:
    result={'status':'FAIL','checks':checks,'stage':stage,'native_network':native,'internet':'NOT_TESTED','error':type(e).__name__+': '+str(e)[:160]}
finally:
    stop_all()
    if result is None:result={'status':'FAIL','stage':stage,'checks':checks,'internet':'NOT_TESTED'}
    print(json.dumps(result),flush=True)
sys.exit(0 if result['status']=='PASS' else 2 if result['status']=='BLOCKED' else 1)
