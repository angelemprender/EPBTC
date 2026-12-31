#!/usr/bin/env python3
"""Test del génesis real en dos nodos nuevos de loopback; no modifica el nodo CP43."""
import argparse, datetime, importlib.util, json, os, pathlib, secrets, signal, socket, subprocess, sys, tempfile, time
sys.dont_write_bytecode=True
import verify_launcher as V
HOME=pathlib.Path.home()
def need(b,m):
    if not b:raise RuntimeError(m)
def port(used):
    while True:
        with socket.socket() as s:s.bind(('127.0.0.1',0));p=s.getsockname()[1]
        if p not in used:used.add(p);return p
def wait(fn,ps,seconds):
    end=time.monotonic()+seconds
    while time.monotonic()<end:
        need(all(p.poll() is None for p in ps),'un supervisor se detuvo')
        try:
            if fn():return
        except (OSError,ValueError,RuntimeError,subprocess.SubprocessError):pass
        time.sleep(1)
    raise RuntimeError('tiempo de espera agotado')
def load(runtime):
    spec=importlib.util.spec_from_file_location('cp44',runtime/'cp44.py')
    m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
def main():
    os.umask(0o077)
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--runtime',type=pathlib.Path,default=HOME/'EPBTC_CP44_RUNTIME');p.add_argument('--node',type=pathlib.Path,default=HOME/'EPBTC_LOCAL_CP43/node');z=p.parse_args()
    runtime=z.runtime.expanduser().resolve();source=z.node.expanduser().resolve();V.verify(runtime);M=load(runtime)
    report={'schema':'epbtc-cp44-local-network-v1','genesis':M.GEN,'profile':M.PROFILE,'status':'FAIL','internet':'NOT_TESTED','public_launch':False,'checks':[]}
    def ck(n,**kw):report['checks'].append({'check':n,'status':'PASS',**kw});print('PASS:',n,flush=True)
    work=pathlib.Path(tempfile.mkdtemp(prefix='epb44-',dir=HOME));print('Laboratorio independiente:',work,flush=True)
    ps=[];streams=[]
    def stopall():
        for q in ps:
            if q.poll() is None:q.terminate()
        for q in ps:
            try:q.wait(timeout=45)
            except subprocess.TimeoutExpired:
                os.killpg(q.pid,signal.SIGKILL);q.wait()
            need(q.returncode==0,'supervisor no terminó limpiamente')
        ps.clear()
        for f in streams:f.close()
        streams.clear()
    def launch(n):
        f=(work/(n.name+'.log')).open('a');streams.append(f)
        q=subprocess.Popen([runtime/'epbtc','run',n],stdout=f,stderr=subprocess.STDOUT,start_new_session=True);ps.append(q)
        wait(lambda:M.RPC(n).info()['blocks']>=0,ps,120)
    def cmd(*args):subprocess.run([runtime/'epbtc',*map(str,args)],check=True,timeout=120)
    try:
        chain=work/'chain-public.jsonl';r=M.RPC(source);M.export_chain(r,chain)
        header=json.loads(chain.open().readline());ck('founder_chain_export_read_only',height=header['height'],tip=header['tip'])
        A=work/'a';B=work/'b';used={r.d['rpc_port']};pa,pb,wire=(port(used) for _ in range(3))
        for n,rpc in [(A,pa),(B,pb)]:cmd('init',n,'--rpc-port',rpc)
        need((A/'peer.pub.json').read_bytes()!=(B/'peer.pub.json').read_bytes(),'claves de par iguales')
        ck('two_independent_nodes_and_public_peer_credentials')
        launch(A);M.import_chain(M.RPC(A),chain);ck('node_a_revalidates_public_blocks',height=header['height']);stopall()
        # Only loopback, explicit public-key pins; founder is never a peer in this test.
        cmd('peer-add',A,'b',B/'peer.pub.json','dial',f'127.0.0.1:{wire}')
        cmd('peer-add',B,'a',A/'peer.pub.json','accept',f'127.0.0.1:{wire}')
        launch(B);launch(A);ra,rb=M.RPC(A),M.RPC(B)
        def synced():
            ai,bi=ra.info(),rb.info()
            return ai['bestblockhash']==bi['bestblockhash']==header['tip'] and ai['blocks']==bi['blocks']==header['height'] and all(any(x.get('version',0)>0 for x in r.call('getpeerinfo')) for r in (ra,rb))
        wait(synced,ps,300);ck('node_b_syncs_through_authenticated_loopback',height=header['height'],tip=header['tip'])
        ua,ub=(r.call('gettxoutsetinfo') for r in (ra,rb))
        keys=('height','bestblock','txouts','total_amount')
        need(all(ua[k]==ub[k] for k in keys),'UTXO distinto')
        hashkey=next((k for k in ('hash_serialized_3','hash_serialized_2','muhash') if k in ua and k in ub),None)
        need(hashkey and ua[hashkey]==ub[hashkey],'compromiso UTXO distinto/ausente')
        ck('independent_utxo_commitments_equal',height=ua['height'],txouts=ua['txouts'],total_amount=str(ua['total_amount']),utxo_commitment=ua[hashkey])
        stopall();report['status']='PASS'
    except (Exception,KeyboardInterrupt) as e:report['error']=str(e).replace(str(HOME),'<HOME>')[:350];print('PRUEBA NO COMPLETADA:',report['error'],flush=True)
    finally:
        if ps:
            try:stopall()
            except Exception:pass
        for f in streams:f.close()
        out=HOME/('EPBTC_CP44_RESULTADOS_'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S')+'-'+secrets.token_hex(3)+'.json')
        with out.open('x') as f:json.dump(report,f,indent=2)
        print('ENVÍA ÚNICAMENTE EL INFORME:',out,flush=True)
        print('Los nodos de laboratorio quedan detenidos. No se copiaron claves del fundador.',flush=True)
    return 0 if report['status']=='PASS' else 1
if __name__=='__main__':sys.exit(main())
