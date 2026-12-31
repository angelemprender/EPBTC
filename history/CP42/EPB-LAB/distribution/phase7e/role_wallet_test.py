#!/usr/bin/env python3
"""Actual sealed rehearsal node, wallet, and Tk against live RPC; disposable funds only."""
import contextlib, json, os, pathlib, signal, socket, subprocess, sys, time
from unittest.mock import patch
def run(runtime, work, credentials, pw, public, checks):
    sys.path[:0]=[str(runtime/'wallet'),str(runtime/'lab')]
    import epbtc_sdk as S, wallet_model as M, network_report as N
    import wallet_gui as G
    import tkinter as tk
    def ck(condition, label, **fields):
        if not condition:raise RuntimeError(label)
        row={'check':label,'status':'PASS',**fields};checks.append(row)
        print(json.dumps(row),flush=True)
    def call(*args):
        return subprocess.run([str(runtime/'epbtc'),*map(str,args)],capture_output=True,text=True,timeout=50,check=True)
    def stop(q):
        if q.poll() is None:
            q.terminate()
            try:q.wait(timeout=45)
            except subprocess.TimeoutExpired:os.killpg(q.pid,signal.SIGKILL);q.wait()
    def wait(f,q,seconds=75):
        end=time.monotonic()+seconds
        while time.monotonic()<end:
            if q.poll() is not None:raise RuntimeError('supervisor exited')
            try:
                if f():return
            except (ValueError,RuntimeError,OSError,subprocess.SubprocessError):pass
            time.sleep(.3)
        raise RuntimeError('node or wallet readiness timeout')
    def summary(app, expected_unspent,expected_spendable):
        # Read the actual model and assert corresponding Tk labels; no fake node or mock signer.
        import unittest.mock
        with unittest.mock.patch.object(G.messagebox,'showerror',side_effect=RuntimeError('real graphical refresh failed')):
            app.refresh();deadline=time.monotonic()+130
            while app.busy and time.monotonic()<deadline:
                app.root.update();time.sleep(.05)
            app.root.update()
        ck(not app.busy and app.balance is not None and app.balance['confirmed_unspent_polym']==expected_unspent and app.balance['spendable_polym']==expected_spendable,
           'wallet_gui_live_balance',confirmed_polym=expected_unspent,spendable_polym=expected_spendable)
        def texts(w):
            for child in w.winfo_children():
                if isinstance(child,tk.Label):yield child.cget('text')
                yield from texts(child)
        labels=set(texts(app.root))
        ck(M.amount_text(expected_spendable) in labels and M.amount_text(expected_unspent-expected_spendable)+' EPBTC' in labels,
           'wallet_gui_renders_spendable_and_immature_amounts')
    node=work/'node';wallets=work/'wallets';wallets.mkdir(mode=0o700)
    with socket.socket() as s:s.bind(('127.0.0.1',0));port=s.getsockname()[1]
    call('init',node,'--rpc-port',port)
    q=subprocess.Popen([str(runtime/'epbtc'),'run',str(node)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,start_new_session=True)
    root=None
    try:
        wait(lambda:N.rpc(node,'getblockhash',0)==S.GEN,q)
        ck(N.rpc(node,'getblockchaininfo')['blocks']==0,'new_runtime_starts_at_own_genesis',genesis=S.GEN)
        models={n:M.WalletModel() for n in ('creator','custodian','miner','receiver')}
        for name,role in [('creator','01'),('custodian','02')]:
            models[name].import_role(wallets/name,public/('role-'+role+'.json'),credentials/'vaults'/('role-'+role+'.gpg'),pw)
        models['miner'].create(wallets/'miner',3,pw);models['receiver'].create(wallets/'receiver',1,pw)
        for m in models.values():m.attach(node);ck(m.recover(pw),'encrypted_wallet_reopened',suite=m.identity()['suite'])
        addresses={n:m.identity()['address'] for n,m in models.items()}
        expected=json.loads((public/'reward-addresses.json').read_text())['reward_addresses']
        ck(addresses['creator']==expected['01']['address'] and addresses['custodian']==expected['02']['address'] and len(set(addresses.values()))==4,
           'creator_custodian_match_genesis_miner_and_receiver_distinct',addresses=addresses)
        cr,cu,mi,re=(models[n] for n in ('creator','custodian','miner','receiver'))
        root=tk.Tk();app=G.App(root,cr);root.update()
        ck(True,'real_tk_wallet_constructed_attached_to_live_node')
        mi.node.mine(addresses['miner'],1)
        bal={n:m.refresh() for n,m in models.items()}
        wanted={'creator':1050049950000,'custodian':49950000,'miner':4895100000,'receiver':0}
        ck(all(bal[n]['confirmed_unspent_polym']==v and bal[n]['spendable_polym']==0 for n,v in wanted.items()),
           'block_1_exact_monetary_distribution_and_maturity',polym=wanted)
        summary(app,wanted['creator'],0)
        try:cr.prepare(addresses['receiver'],'1','0.002')
        except ValueError:pass
        else:raise RuntimeError('immature reward plan accepted')
        ck(True,'wallet_refuses_immature_allocation')
        mi.node.mine(addresses['miner'],98)
        ck(N.rpc(node,'getblockchaininfo')['blocks']==99 and cr.refresh()['spendable_polym']==0,'height_99_allocation_immature')
        mi.node.mine(addresses['miner'],1)
        ck(N.rpc(node,'getblockchaininfo')['blocks']==100 and cr.refresh()['spendable_polym']==wanted['creator'],'height_100_allocation_spendable_for_next_block')
        summary(app,cr.refresh()['confirmed_unspent_polym'],wanted['creator'])
        preview=cr.prepare(addresses['receiver'],'1','0.002')
        signed=cr.sign(pw,authorized=True)
        ck(signed['summary']==preview and re.refresh()['confirmed_unspent_polym']==0,'real_hybrid_signature_and_preflight_no_send')
        tx=cr.broadcast(approved=True)
        mi.node.mine(addresses['miner'],1)
        b=N.rpc(node,'getblock',N.rpc(node,'getblockhash',101),1)
        ck(tx in b['tx'] and re.refresh()['spendable_polym']==100000000,'confirmed_transfer_from_initial_allocation',txid=tx)
        re.set_index(work/'explorer.sqlite');re.sync_index();history=re.history()
        ck(history['snapshot']['indexed_tip']['height']==101 and history['history']['unspent_polym_at_index_tip']==100000000 and any(x['txid']==tx for x in history['history']['outputs']),'explorer_matches_real_wallet_transaction')
        # The designated institution is an ordinary recipient, not a consensus role.
        cu.refresh()
        cu.prepare(addresses['receiver'],'0.1','0.002')
        cu.sign(pw,authorized=True)
        custodian_tx=cu.broadcast(approved=True)
        mi.node.mine(addresses['miner'],1)
        block=mi.node.call('getblock',N.rpc(node,'getblockhash',102),2)
        cb=block['tx'][0]
        scripts=[o['scriptPubKey']['hex'] for o in cb['vout']]
        ck(any(t['txid']==custodian_tx for t in block['tx']) and re.refresh()['spendable_polym']==110000000,
           'ordinary_custodian_transfer_to_institution',txid=custodian_tx)
        ck(scripts.count(expected['02']['script_pubkey'])==1 and scripts.count(expected['01']['script_pubkey'])==1,
           'custodian_transfer_leaves_genesis_reward_destinations_unchanged')
        # Retain test-only wallets and datadir for the operator's manual inspection, but stop all processes.
        return {'height':102,'txid':tx,'custodian_txid':custodian_tx,'addresses':addresses,'genesis':S.GEN,'scope':'fresh test chain; no real value; each wallet private locally'}
    finally:
        if root is not None:
            with contextlib.suppress(Exception):root.destroy()
        stop(q)
