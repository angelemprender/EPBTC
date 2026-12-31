#!/usr/bin/env python3
"""CP35 reference wallet: disposable keys/funds; no external contact."""
import argparse,copy,json,os,pathlib,secrets,signal,socket,subprocess,sys,tempfile,time
p=argparse.ArgumentParser();p.add_argument('--package',type=pathlib.Path,required=True);a=p.parse_args()
PKG=a.package;EPB=PKG/'epbtc'
sys.path.insert(0,str(PKG/'wallet'));import epbtc_sdk as S, wallet as W
checks=[];native='NOT_RUN';kids=[]
def ck(ok,n):
    if not ok:raise RuntimeError(n)
    x={'check':n,'status':'PASS'};checks.append(x);print(json.dumps(x),flush=True)
def rejects(f):
    try:f()
    except (ValueError,RuntimeError,subprocess.SubprocessError):return True
    return False
def command(*args,timeout=30):
    return subprocess.run([str(EPB),*map(str,args)],capture_output=True,text=True,check=True,timeout=timeout).stdout
def native_available():
    try:
        with tempfile.TemporaryDirectory(prefix='epb7b-sock-') as t:
            with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as q:q.bind(t+'/sock');q.listen(1)
        return True
    except OSError:return False
def port():
    with socket.socket() as q:q.bind(('127.0.0.1',0));return q.getsockname()[1]
def stop(q):
    if q.poll() is None:
        q.terminate()
        try:q.wait(timeout=30)
        except subprocess.TimeoutExpired:os.killpg(q.pid,signal.SIGKILL);q.wait()
def wait_node(n):
    end=time.monotonic()+45
    while time.monotonic()<end:
        try:return S.Node(n)
        except (ValueError,RuntimeError,subprocess.SubprocessError,OSError):time.sleep(.4)
    raise RuntimeError('node startup failed')
def fixture(tmp):
    docs=[];keys=[];paths=[];req=tmp/'request'
    for suite in (1,2,3):
        pub=tmp/('public'+str(suite)+'.json')
        q=subprocess.run([str(S.SIGNER),'generate-pipe',str(suite),str(pub)],capture_output=True,check=True)
        d=json.loads(pub.read_text());docs.append(d);keys.append(q.stdout);paths.append(pub)
    def signer(index,request):
        req.write_bytes(request)
        r=subprocess.run([str(S.SIGNER),'sign-pipe',str(paths[index]),str(req)],input=keys[index],capture_output=True,check=True)
        return [bytes.fromhex(x) for x in json.loads(r.stdout)]
    def verify(request):
        req.write_bytes(request)
        return subprocess.run([str(S.SIGNER),'verify-request',str(req)],capture_output=True).returncode==0
    addresses=[S.address(S.public_script(d)) for d in docs]
    ck(len(set(addresses))==3 and all(S.decode_address(a)==S.public_script(d) for a,d in zip(addresses,docs)),'01_three_suites_public_commitments_and_bech32m')
    ck(rejects(lambda:S.decode_address(addresses[0][:-1]+('q' if addresses[0][-1]!='q' else 'p'))) and rejects(lambda:S.decode_address(addresses[0].upper())),'02_bad_checksum_and_noncanonical_address_rejected')
    d=copy.deepcopy(docs[0]);d['script']=docs[1]['script']
    ck(rejects(lambda:S.public_script(d)),'03_wrong_public_key_commitment_rejected')
    def coins(d):
        return [{'txid':format(i+1,'064x'),'vout':0,'amount_polym':100000000,'created':1,'script':S.public_script(d).hex(),'coinbase':True} for i in range(2)]
    samples=[]
    for i,d in enumerate(docs):
        plan=S.plan_from_coins(d,coins(d),addresses[(i+1)%3],150000000,100000,102)
        w=[signer(i,S.request(plan,j)) for j in range(2)]
        ck(all(verify(S.request(plan,j,w[j])) for j in range(2)),'0'+str(4+i)+'_dual_signature_multiinput_suite_'+str(i+1))
        r=S.sign_plan(plan,lambda b:signer(i,b));ck(r['txid']==S.txid(plan) and r['vsize']>len(S.serialize(plan)) and len(plan['inputs'])==2,'0'+str(7+i)+'_signed_serialization_and_change_suite_'+str(i+1))
        samples.append((plan,w))
    plan,w=samples[0]
    bad=copy.deepcopy(w[0]);bad[3]=bytes([bad[3][0]^1])+bad[3][1:]
    ck(not verify(S.request(plan,0,bad)),'10_tampered_pq_signature_rejected')
    bad=copy.deepcopy(w[0]);bad[2]=bytes([bad[2][0]^1])+bad[2][1:]
    ck(not verify(S.request(plan,0,bad)),'11_tampered_classical_signature_rejected')
    alt=copy.deepcopy(plan);alt['destination']=addresses[2];alt['outputs'][0]['script']=S.decode_address(addresses[2]).hex()
    ck(not verify(S.request(alt,0,w[0])) and not verify(S.request(plan,1,w[0])),'12_destination_and_input_bound_to_signature')
    ck(rejects(lambda:signer(1,S.request(plan,0))) and rejects(lambda:signer(0,S.request(samples[1][0],0))),'13_foreign_wallet_cannot_sign')
    bad=copy.deepcopy(plan);bad['outputs'][0]['amount_polym']+=1
    ck(rejects(lambda:S.validate_plan(bad)) and rejects(lambda:S.plan_from_coins(docs[0],coins(docs[0]),addresses[1],100000,1000,99)),'14_amount_conservation_and_coinbase_maturity')
    ck(rejects(lambda:S.Node.broadcast(object(),plan,{},approved=False)),'15_no_broadcast_without_explicit_approval')
    for i in range(3):
        r=subprocess.run([str(S.SIGNER),'verify-vault-pipe',str(paths[i])],input=keys[i],capture_output=True)
        ck(r.returncode==0 and S.public_script(json.loads(r.stdout))==S.public_script(docs[i]),'16'+str(i)+'_keypair_matches_public_suite_'+str(i+1))
    req.unlink()
def live(tmp):
    global native
    pa=secrets.token_urlsafe(32);pb=secrets.token_urlsafe(32)
    n=tmp/'n';a=tmp/'a';b=tmp/'b'
    A=W.create(a,1,pa);B=W.create(b,3,pb);addrA=S.address(S.public_script(A));addrB=S.address(S.public_script(B))
    ck(W.unlock(a,pa)['script']==A['script'] and W.unlock(b,pb)['script']==B['script'] and rejects(lambda:W.unlock(a,pb)),'17_encrypted_vault_creation_restore_wrong_password')
    command('init',n,'--rpc-port',port())
    q=subprocess.Popen([str(EPB),'run',str(n)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,start_new_session=True);kids.append(q)
    try:
        node=wait_node(n)
        ck(len(node.mine(addrA,101))==101,'18_mine_to_protected_wallet')
        bal=node.balance(A);ck(bal['spendable_polym']>=100000000,'19_real_UTXO_balance_maturity')
        plan=node.plan(A,addrB,100000000,100000);signed=W.sign(a,plan,pa)
        ck(node.test(plan,signed)['allowed'],'20_Core_accepts_sender_hybrid_witness')
        tx=node.broadcast(plan,signed,approved=True);node.mine(addrA,1)
        ck(node.balance(B)['spendable_polym']==100000000,'21_confirmed_recipient_balance')
        back=node.plan(B,addrA,50000000,200000);signed=W.sign(b,back,pb)
        ck(node.test(back,signed)['allowed'],'22_receiver_can_spend_with_other_suite')
        node.broadcast(back,signed,approved=True);node.mine(addrA,1)
        ck(node.balance(B)['spendable_polym']==49800000,'23_confirmed_change_after_reverse_transfer')
        db=tmp/'index.sqlite';r=json.loads(command('explorer','sync','--node',n,'--db',db,timeout=120))
        sys.path.insert(0,str(PKG/'explorer'));import explorer
        with explorer.ro(db) as c:
            bq=explorer.query(c,['address',addrB]);tq=explorer.query(c,['tx',tx])
        ck(r['indexed_height']==103 and bq['unspent_polym_at_index_tip']==49800000 and tq['height']==102,'24_native_explorer_matches_confirmed_wallet')
        native='PASS'
    finally:stop(q)
def main():
    global native
    os.umask(0o077)
    with tempfile.TemporaryDirectory(prefix='epb7b-') as t:
        tmp=pathlib.Path(t);fixture(tmp)
        if native_available():live(tmp)
        else:native='BLOCKED_AF_UNIX'
    print(json.dumps({'status':'PASS','checks':checks,'native_wallet':native,'internet':'NOT_TESTED','scope':'CP35 rehearsal; fixture keys disposable, no production value'}),flush=True)
try:main()
except Exception as e:
    print(json.dumps({'status':'FAIL','checks':checks,'native_wallet':native,'error':type(e).__name__+': '+str(e)[:250]}),flush=True);raise
finally:
    for q in reversed(kids):stop(q)
