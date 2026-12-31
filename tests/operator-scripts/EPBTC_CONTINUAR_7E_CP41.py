#!/usr/bin/env python3
"""Reanuda exclusivamente el ensayo CP41 del informe identificado. No recompila,
no mina sobre el nodo anterior, no firma ni vuelve a enviar en él: verifica lo que quedó en el bloque 102
y ejecuta los tres arneses pendientes en nodos de ensayo independientes."""
import argparse, datetime, hashlib, json, os, pathlib, re, secrets, signal
import subprocess, sys, time, zipfile
sys.dont_write_bytecode = True
os.umask(0o077)
NAME = 'EPBTC_RESULTADOS_7E_20261229T012931Z-137a76.zip'
SHA = '640a714b19ef2282d70bcee6b1dabdb478b51c851ff0bc1c38434d1c0ee0ecb3'
GEN = '3fe891bfd8cb43f6a628e6cd138793f123d3d531c5cad86f02043b6ac9f27189'
PROFILE = '82a4b6b37942fa01a0d39d75e1966acb72b0818042904966988559511732d29e'
PUBLIC = {'genesis-possession.json','genesis.json','profile.json','reward-addresses.json','role-01.json','role-02.json'}

def need(ok, msg):
    if not ok: raise ValueError(msg)

def digest(data): return hashlib.sha256(data).hexdigest()

def load_report(path):
    need(digest(path.read_bytes()) == SHA, 'El ZIP original no coincide con el informe CP41 recibido.')
    with zipfile.ZipFile(path) as z:
        b={n:z.read(n) for n in z.namelist()}
    m={}
    for line in b['SHA256SUMS'].decode().splitlines():
        h,n=line.split(maxsplit=1)
        need(n not in m and re.fullmatch('[0-9a-f]{64}',h), 'Manifiesto del informe inválido')
        m[n]=h
    need(set(m)==set(b)-{'SHA256SUMS'} and all(digest(b[n])==v for n,v in m.items()),'Integridad de informe inválida')
    r=json.loads(b['results.json'])
    need(r['schema']=='epbtc-7e-cp41-fixed-payouts-v2' and r['status']=='FAIL' and r['error']=='only block transaction list mode', 'Informe no corresponde a esta reanudación.')
    p=json.loads(b['public/profile.json']);g=json.loads(b['public/genesis.json'])
    need(p['purpose']=='rehearsal' and p['public_launch'] is False and p['value'] is False and g['genesis']==GEN and g['profile']==PROFILE and g['bits']=='207fffff', 'Solo ensayo desechable.')
    return r,{n:b['public/'+n] for n in PUBLIC}

def locate(work,public):
    def match(p):
        try:
            return p.is_dir() and not p.is_symlink() and p.stat().st_uid==os.getuid() and (p/'runtime/epbtc').is_file() and all((p/'public-test'/n).read_bytes()==v for n,v in public.items())
        except OSError:return False
    candidates=[work.expanduser().absolute()] if work else sorted(pathlib.Path.home().glob('epb7e-test-*'))
    found=[p for p in candidates if match(p)]
    need(len(found)==1,'No se encontró un único entorno exacto. Indica --workspace con la ruta que imprimió el ensayo original.')
    w=found[0];need(w==w.resolve() and w!=pathlib.Path.home(),'Ruta de ensayo inválida.')
    return w

def validate_transfer(block1, block2, block102, scripts, recscript, polym):
    """Pure comprobación de una transferencia normal con fondos coinbase maduros."""
    need([b['height'] for b in (block1,block2,block102)]==[1,2,102],'Alturas incoherentes.')
    need(len(block102['tx'])==2,'Bloque 102 debe contener coinbase y exactamente el envío de prueba.')
    cb, tx=block102['tx']
    need(len(cb['vin'])==1 and 'coinbase' in cb['vin'][0] and tx['vin'] and all('coinbase' not in i for i in tx['vin']),'Identificación de coinbase y transacción normal inválida.')
    def outputs(t,script):return [o for o in t['vout'] if o['scriptPubKey']['hex']==script]
    for role in ('01','02'):
        v=outputs(cb,scripts[role])
        need(len(v)==1 and polym(v[0]['value'])==49_950_000,'Recompensa fija incorrecta de rol '+role)
    prior={}
    for b in (block1,block2):
        t=b['tx'][0]
        need('coinbase' in t['vin'][0],'Origen no es coinbase.')
        for o in t['vout']:
            if o['scriptPubKey']['hex']==scripts['02']:prior[(t['txid'],o['n'])]=polym(o['value'])
    refs=[(i['txid'],i['vout']) for i in tx['vin']]
    need(len(set(refs))==len(refs) and all(i in prior for i in refs),'No todos los fondos provienen del custodio.')
    dest=outputs(tx,recscript);change=outputs(tx,scripts['02'])
    need(len(dest)==1 and polym(dest[0]['value'])==10_000_000 and len(change)<=1 and len(tx['vout'])==len(dest)+len(change),'El pago o el cambio no coincide con la orden.')
    fee=sum(prior[i] for i in refs)-sum(polym(o['value']) for o in tx['vout'])
    need(fee==200_000,'Comisión inesperada.')
    return tx['txid'], {'amount_polym':10_000_000,'fee_polym':fee,'source':'custodian','inputs':len(refs)}

def stop(q):
    if q is None or q.poll() is not None:return
    q.terminate()
    try:q.wait(timeout=45)
    except subprocess.TimeoutExpired:
        os.killpg(q.pid,signal.SIGKILL);q.wait()

def mark(r,name,**fields):
    row={'check':name,'status':'PASS',**fields}
    r['checks'].append(row);print(json.dumps(row),flush=True)

def inspect_existing(w,r,public):
    runtime=w/'runtime';node=w/'node'
    for n,v in public.items():
        need((runtime/'node/public'/n).read_bytes()==v,'Runtime no corresponde a la ceremonia original.')
    subprocess.run([str(runtime/'epbtc'),'verify'],check=True,timeout=90)
    # Los fondos de ensayo ya se enviaron en el intento anterior. No se repite el envío.
    mark(r,'existing_compiled_runtime_verified',genesis=GEN,profile=PROFILE)
    sys.path[:0]=[str(runtime/'wallet'),str(runtime/'lab')]
    import epbtc_sdk as S, wallet_model as M, network_report as N
    need(S.GEN==GEN and S.PROFILE==PROFILE,'SDK de otra cadena.')
    cfg=json.loads((node/'node.json').read_text())
    need(cfg['public_rehearsal'] is False and cfg['peers']==[],'Solo se admite el nodo local original aislado.')
    q=None
    try:
        q=subprocess.Popen([str(runtime/'epbtc'),'run',str(node)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,start_new_session=True)
        deadline=time.monotonic()+80
        while time.monotonic()<deadline:
            need(q.poll() is None,'El nodo de ensayo no arrancó. Cierra cualquier instancia previa.')
            try:
                if N.rpc(node,'getblockhash',0)==GEN:break
            except (ValueError,RuntimeError,OSError,subprocess.SubprocessError):pass
            time.sleep(.3)
        else:raise RuntimeError('Tiempo de espera del nodo agotado.')
        models={}
        for name in ('creator','custodian','miner','receiver'):
            m=M.WalletModel();m.open(w/'wallets'/name);m.attach(node);models[name]=m
        addresses={n:m.identity()['address'] for n,m in models.items()}
        old=next(c['addresses'] for c in r['checks'] if c['check']=='creator_custodian_match_genesis_miner_and_receiver_distinct')
        need(addresses==old and len(set(addresses.values()))==4,'Las direcciones no son las del ensayo recibido.')
        initial=next(c['txid'] for c in r['checks'] if c['check']=='confirmed_transfer_from_initial_allocation')
        expected=json.loads(public['reward-addresses.json'])['reward_addresses']
        scripts={k:v['script_pubkey'] for k,v in expected.items()}
        need(addresses['creator']==expected['01']['address'] and addresses['custodian']==expected['02']['address'],'Las direcciones de génesis no coinciden.')
        rd=models['receiver']
        need(rd.node.check()['blocks']==102,'Se esperaba el estado exacto del ensayo en altura 102. No se modificó la cadena.')
        # SDK local ya permite lectura detallada de bloques. NO ampliar la política N.rpc.
        def block(h):
            bh=N.rpc(node,'getblockhash',h);b=rd.node.call('getblock',bh,2)
            need(b['hash']==bh and b['height']==h,'Detalle de bloque no coincide con la cadena activa.')
            return b
        b1,b2,b101,b102=(block(h) for h in (1,2,101,102))
        need(initial in [t['txid'] for t in b101['tx']],'La transferencia inicial dejó de estar confirmada.')
        tx,fields=validate_transfer(b1,b2,b102,scripts,S.decode_address(addresses['receiver']).hex(),S.polym)
        balance=rd.refresh()
        need(balance['spendable_polym']==110_000_000,'Saldo confirmado del receptor no coincide con los dos envíos.')
        mark(r,'ordinary_custodian_transfer_to_institution',txid=tx,**fields,receiver_spendable_polym=balance['spendable_polym'])
        mark(r,'custodian_transfer_leaves_genesis_reward_destinations_unchanged',height=102,block_hash=b102['hash'],reward_each_polym=49_950_000)
        # Actualizar el índice local: solamente datos de ensayo; no se tocan llaves ni cadena.
        rd.set_index(w/'explorer.sqlite');rd.sync_index();hist=rd.history()
        need(hist['snapshot']['indexed_tip']['height']==102 and hist['history']['unspent_polym_at_index_tip']==110_000_000 and any(o['txid']==tx for o in hist['history']['outputs']),'Explorador no coincide con la transferencia del custodio.')
        mark(r,'explorer_matches_custodian_transfer',height=102)
        r['founder_wallet']={'height':102,'txid':initial,'custodian_txid':tx,'addresses':addresses,'genesis':GEN,'scope':'fresh test chain; no real value; each wallet private locally'}
    finally:stop(q)
    return runtime

def run_harness(runtime,n):
    print('Ejecutando:',n,flush=True)
    q=subprocess.run([sys.executable,'-B',str(runtime/'test'/n),'--package',str(runtime)],capture_output=True,text=True,timeout=2400)
    try:result=json.loads(q.stdout.strip().splitlines()[-1])
    except (ValueError,IndexError):result={'status':'FAIL','error':'missing structured results'}
    if q.returncode:result['status']='FAIL'
    if n=='test-7b-gui.py' and (result.get('native_gui')!='PASS' or result.get('native_controller')!='PASS'):result['status']='INCOMPLETE'
    print(n,result.get('status'),flush=True)
    return result

def export(r,public):
    dest=pathlib.Path.home()/('EPBTC_RESULTADOS_7E_CONTINUACION_'+datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'-'+secrets.token_hex(3)+'.zip')
    b={'results.json':(json.dumps(r,indent=2,ensure_ascii=False)+'\n').encode()}
    b.update({'public/'+n:v for n,v in public.items()})
    b['SHA256SUMS']=''.join(digest(b[n])+'  '+n+'\n' for n in sorted(b)).encode()
    with zipfile.ZipFile(dest,'x',zipfile.ZIP_DEFLATED) as z:
        for n,data in b.items():z.writestr(n,data)
    print('ENVÍA ÚNICAMENTE:',dest,flush=True)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--report',type=pathlib.Path,default=pathlib.Path.home()/NAME)
    p.add_argument('--workspace',type=pathlib.Path)
    a=p.parse_args()
    need(os.getuid()!=0 and sys.platform=='linux','Ejecutar en Mint como usuario normal, sin sudo.')
    old,public=load_report(a.report.expanduser())
    r=dict(old);r['checks']=list(old['checks']);r['harnesses']={};r['status']='FAIL';r['stage']='resume_preflight'
    r['resumed_from']={'report_sha256':SHA,'inherited_checks':len(old['checks']),'original_error':old['error']}
    r.pop('error_type',None);r.pop('error',None)
    try:
        w=locate(a.workspace,public);print('Entorno encontrado:',w,flush=True)
        r['stage']='resume_existing_block_102'
        rt=inspect_existing(w,r,public)
        r['stage']='integrated_harnesses'
        for n in ('test-7b-gui.py','test-7c.py','test-7d.py'):
            r['harnesses'][n]=run_harness(rt,n)
        need(all(x['status']=='PASS' for x in r['harnesses'].values()),'Algún arnés pendiente no completó.')
        r['status']='PASS';r['stage']='local_rehearsal_complete'
    except (Exception,KeyboardInterrupt) as e:
        r['error_type']=type(e).__name__
        # No adjuntar logs del nodo, vaults, contraseñas ni cookies.
        r['error']=str(e).replace(str(pathlib.Path.home()),'<HOME>')[:300]
        print('ETAPA NO COMPLETADA:',r['stage'],r['error'],flush=True)
    finally:export(r,public)
    return 0 if r['status']=='PASS' else 1
if __name__=='__main__':
    try:sys.exit(main())
    except (ValueError,OSError) as e:print('NO SE INICIÓ:',str(e),file=sys.stderr);sys.exit(1)
