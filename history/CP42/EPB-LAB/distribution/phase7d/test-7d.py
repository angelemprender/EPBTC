#!/usr/bin/env python3
"""CP38 acceptance harness. Local disposable node and distinct wallets only."""
import argparse, contextlib, json, os, pathlib, secrets, signal, socket, subprocess, sys, tempfile, threading, time
p=argparse.ArgumentParser();p.add_argument('--package',type=pathlib.Path,required=True);a=p.parse_args()
ROOT=a.package;EPB=ROOT/'epbtc'
sys.path[:0]=[str(ROOT/'wallet'),str(ROOT/'lab')]
import epbtc_sdk as S,wallet_model as M,network_report as R
result={"status":"FAIL","scope":"local existing-suite migration, not new algorithm activation or production network",
        "crypto":None,"migration":[],"availability":{},"quantum_horizon":{"5_years":"UNDETERMINED","10_years":"UNDETERMINED"}}
stage='preflight'
def ck(ok,n,**metrics):
    if not ok:raise RuntimeError(n)
    result["migration"].append({"check":n,"status":"PASS",**metrics})
    print(json.dumps(result["migration"][-1]),flush=True)
def command(*args,timeout=40):
    return subprocess.run([str(EPB),*map(str,args)],capture_output=True,text=True,timeout=timeout,check=True)
def send(model,destination,amount,fee,pw):
    t=time.monotonic();plan=model.prepare(destination,amount,fee);a=time.monotonic()
    signed=model.sign(pw,authorized=True);b=time.monotonic()
    S.need(signed["summary"]==plan,"review mismatch")
    tx=model.broadcast(approved=True);c=time.monotonic()
    return tx,{"prepare_ms":round((a-t)*1000,3),"sign_and_preflight_ms":round((b-a)*1000,3),
               "broadcast_with_recheck_ms":round((c-b)*1000,3),"vsize":signed["vsize"]}
def wait_ready(n,q):
    end=time.monotonic()+60
    while time.monotonic()<end:
        if q.poll() is not None:raise RuntimeError("node stopped")
        try:
            if R.rpc(n,"getblockchaininfo",timeout=5)["chain"]==S.NETWORK and R.rpc(n,"getblockhash",0)==S.GEN:return
        except (OSError,ValueError,subprocess.SubprocessError):pass
        time.sleep(.3)
    raise RuntimeError("node startup timeout")
def stop(q):
    if q.poll() is None:
        q.terminate()
        try:q.wait(timeout=35)
        except subprocess.TimeoutExpired:os.killpg(q.pid,signal.SIGKILL);q.wait()
def probe(n,quit,ready,rows):
    t0=time.monotonic()
    while not quit.is_set():
        t=time.monotonic()
        try:
            info=R.rpc(n,"getblockchaininfo",timeout=5)
            ok=info["chain"]==S.NETWORK
            h=info["blocks"] if ok else None
        except Exception:ok=False;h=None
        rows.append({"elapsed_ms":round((t-t0)*1000,3),"rpc_ms":round((time.monotonic()-t)*1000,3),"ok":ok,"height":h})
        ready.set();quit.wait(.25)
def main():
    global stage
    os.umask(0o077)
    stage='provider'
    q=subprocess.run([sys.executable,'-B',str(ROOT/'lab/crypto-lab.py')],capture_output=True,text=True,timeout=660)
    result["crypto"]=json.loads(q.stdout);S.need(q.returncode==0 and result["crypto"]["status"]=="PASS","provider measurement failed")
    stage='local_node'
    with tempfile.TemporaryDirectory(prefix="epb7d-") as t, contextlib.ExitStack() as cleanup:
        tmp=pathlib.Path(t);n=tmp/'node'
        with socket.socket() as sock:sock.bind(("127.0.0.1",0));port=sock.getsockname()[1]
        command('init',n,'--rpc-port',port)
        q=subprocess.Popen([str(EPB),'run',str(n)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,start_new_session=True)
        cleanup.callback(stop,q);wait_ready(n,q)
        stage='funding'
        models=[M.WalletModel() for _ in range(4)];pw=[secrets.token_urlsafe(32) for _ in models]
        addresses=[]
        for i,(m,suite,secret) in enumerate(zip(models,(1,1,2,3),pw)):
            addresses.append(m.create(tmp/('wallet-'+str(i)),suite,secret)['address']);m.attach(n)
        old,control,mid,new=models
        ck(len(set(addresses))==4,'01_four_disposable_wallets')
        old.node.mine(addresses[0],101)
        tx,_=send(old,addresses[1],'2','0.002',pw[0]);old.node.mine(addresses[0],1)
        ck(control.refresh()['spendable_polym']==200000000,'02_independent_old_suite_control_funded')
        stage='migration'
        quit=threading.Event();ready=threading.Event();rows=[]
        th=threading.Thread(target=probe,args=(n,quit,ready,rows),daemon=True);th.start()
        try:
            S.need(ready.wait(10),"availability probe not ready")
            start=time.monotonic()
            tx1,m1=send(old,addresses[2],'1','0.002',pw[0])
            txc,mc=send(control,addresses[0],'0.5','0.002',pw[1])
            ck(set((tx1,txc)).issubset(R.rpc(n,'getrawmempool')),'03_migration_1_to_2_and_old_to_old_pending_together',migration=m1,control=mc)
            b=old.node.mine(addresses[0],1)[0];ids=R.rpc(n,'getblock',b,1)['tx']
            ck(tx1 in ids and txc in ids and mid.refresh()['spendable_polym']==100000000 and control.refresh()['spendable_polym']==149800000,
               '04_both_transfers_confirm_in_same_block')
            tx2,m2=send(mid,addresses[3],'0.4','0.005',pw[2])
            S.need(tx2 in R.rpc(n,'getrawmempool'),"suite 2 spend pending")
            b=old.node.mine(addresses[0],1)[0]
            ck(tx2 in R.rpc(n,'getblock',b,1)['tx'] and new.refresh()['spendable_polym']==40000000,
               '05_migration_2_to_3_confirmed',migration=m2)
            tx3,m3=send(new,addresses[0],'0.1','0.002',pw[3])
            b=old.node.mine(addresses[0],1)[0]
            ck(tx3 in R.rpc(n,'getblock',b,1)['tx'] and new.refresh()['spendable_polym']==29800000,
               '06_suite_3_spends_back_to_old_suite',migration=m3)
            result["migration_window_ms"]=round((time.monotonic()-start)*1000,3)
        finally:
            quit.set();th.join(timeout=10)
            result["availability"]={"scope":"sampled local RPC responsiveness, not global downtime or continuous proof",
                                    "interval_target_ms":250,"samples":rows,"success":sum(x["ok"] for x in rows),
                                    "failures":sum(not x["ok"] for x in rows)}
        ck(len(rows)>=2 and all(x['ok'] for x in rows),'07_no_rpc_failure_observed_in_sampled_migration_window',samples=len(rows))
        ck(q.poll() is None and R.rpc(n,'getblockhash',0)==S.GEN and R.rpc(n,'getblockchaininfo')['blocks']==105,
           '08_same_supervisor_and_genesis_no_restart')
        result["status"]="PASS"
def interrupted(*_):raise RuntimeError("operator interrupted")
signal.signal(signal.SIGTERM,interrupted);signal.signal(signal.SIGINT,interrupted)
try:main()
except Exception as e:result["stage"]=stage;result["error"]=type(e).__name__+": "+str(e)[:180]
print(json.dumps(result),flush=True);sys.exit(0 if result["status"]=="PASS" else 1)
