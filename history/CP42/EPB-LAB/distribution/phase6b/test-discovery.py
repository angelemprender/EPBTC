#!/usr/bin/env python3
"""Finite discovery test: actual private loopback sockets, no Internet, no real funds."""
import argparse, hashlib, json, os, pathlib, select, signal, socket, subprocess, tempfile, time, traceback
a=argparse.ArgumentParser();a.add_argument('--package',type=pathlib.Path,required=True);opt=a.parse_args()
epb=opt.package/'epbtc';rows=[];native='NOT_RUN';kids=[]
def check(ok,name,**kw):
    if not ok:raise RuntimeError(name)
    row={'check':name,'status':'PASS',**kw};rows.append(row);print(json.dumps(row),flush=True)
def run(*args,ok=True,timeout=20):
    q=subprocess.run([str(epb),*map(str,args)],text=True,capture_output=True,timeout=timeout)
    if ok and q.returncode:raise RuntimeError(f'{args[0]}: '+q.stderr[-400:])
    return q
def d(*args,**kw):return run('discover',*args,**kw)
def port():
    with socket.socket() as s:s.bind(('127.0.0.1',0));return s.getsockname()[1]
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text())
def listids(n):return {x['id'] for x in json.loads(d('list',n/'store.json').stdout)}
def exchange(server,client,server_pin,client_pin,expected=True):
    q=subprocess.Popen([str(epb),'discover','serve',str(server/'peer.key'),str(server/'self.json'),str(server/'store.json'),str(server_pin)],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,start_new_session=True)
    kids.append(q)
    try:
        ready,_,_=select.select([q.stderr],[],[],10)
        if not ready:raise RuntimeError('discovery listener not ready')
        line=q.stderr.readline()
        if 'discovery ready' not in line:raise RuntimeError('listener rejected: '+line.strip())
        c=d('sync',client/'peer.key',client/'self.json',client/'store.json',client_pin,ok=False,timeout=25)
        out,err=q.communicate(timeout=30)
        if expected:
            if c.returncode or q.returncode:raise RuntimeError('exchange failed '+c.stderr[-200:]+err[-200:])
        else:
            if c.returncode==0 or q.returncode==0:raise RuntimeError('unexpected authentication')
        return c.returncode,q.returncode
    finally:
        if q.poll() is None:q.terminate();q.wait(timeout=5)
def wait(fn,seconds=45):
    end=time.monotonic()+seconds
    while time.monotonic()<end:
        try:
            if fn():return
        except (OSError,ValueError,subprocess.SubprocessError,RuntimeError):pass
        time.sleep(.2)
    raise RuntimeError('native timeout')
def node_start(n):
    q=subprocess.Popen([str(epb),'run',str(n)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,start_new_session=True)
    kids.append(q);return q
def status(n):return json.loads(run('status',n).stdout)
def native_path():
    try:
        with tempfile.TemporaryDirectory(prefix="epb6b-sock-") as t:
            with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as sock:
                sock.bind(str(pathlib.Path(t)/"probe.sock"));sock.listen(1)
    except OSError as e:return 'BLOCKED_AF_UNIX:'+type(e).__name__
    return 'AVAILABLE'
def main():
    global native
    with tempfile.TemporaryDirectory(prefix='epb6b-graph-') as tmp:
        p=pathlib.Path(tmp);A,B,C=[p/x for x in 'abc'];nodes=[A,B,C]
        used=set()
        def alloc():
            for _ in range(100):
                x=port()
                if x not in used:used.add(x);return x
            raise RuntimeError('port allocation')
        ids={}
        for n in nodes:
            run('init',n,'--rpc-port',alloc())
            ids[n]=d('card',n/'peer.key','127.0.0.1:'+str(alloc()),n/'self.json').stdout.strip()
            d('init',n/'store.json',n/'self.json')
        allids=set(ids.values())
        check(len(allids)==3 and all(listids(n)=={ids[n]} for n in nodes),'01_tres_contactos_reales_directorios_independientes')
        check(all(json.loads(d('verify',n/'self.json').stdout)['id']==ids[n] for n in nodes),'02_contactos_con_doble_firma_verificada')
        exchange(C,B,B/'self.json',C/'self.json')
        check(listids(B)==listids(C)=={ids[B],ids[C]},'03_intercambio_hibrido_B_C')
        exchange(B,A,A/'self.json',B/'self.json')
        check(listids(A)==listids(B)==allids,'04_A_descubre_C_por_B_sin_conectarlo')
        exchange(C,B,B/'self.json',C/'self.json')
        check(listids(C)==allids,'05_C_descubre_A_por_B')
        d('export',A/'store.json',ids[C],A/'learned-c.json')
        d('export',C/'store.json',ids[A],C/'learned-a.json')
        check(read(A/'learned-c.json')==read(C/'self.json') and read(C/'learned-a.json')==read(A/'self.json'),'06_tarjetas_originales_retransmitidas_sin_modificacion')
        # B is not running and is not used in this exchange.
        exchange(C,A,C/'learned-a.json',A/'learned-c.json')
        check(listids(A)==listids(C)==allids,'07_intercambio_directo_A_C_sin_B')
        prev=[digest(n/'store.json') for n in nodes]
        exchange(C,A,B/'self.json',A/'learned-c.json',False)
        check([digest(n/'store.json') for n in nodes]==prev,'08_pin_distinto_rechazado_sin_cambiar_directorios')
        bad=read(C/'self.json');old_port=int(bad['endpoint'].rsplit(':',1)[1]);bad['endpoint']='127.0.0.1:'+str(45678 if old_port!=45678 else 45679)
        (A/'altered.json').write_text(json.dumps(bad))
        check(d('import',A/'store.json',A/'altered.json',ok=False).returncode!=0 and digest(A/'store.json')==prev[0],'09_endpoint_alterado_no_se_admite')
        bad=read(C/'self.json');bad['scope']['epoch']=2
        (A/'wrong-scope.json').write_text(json.dumps(bad))
        check(d('import',A/'store.json',A/'wrong-scope.json',ok=False).returncode!=0 and digest(A/'store.json')==prev[0],'10_otro_ambito_rechazado')
        check(d('card',A/'peer.key','203.0.113.1:39656',A/'outside.json',ok=False).returncode!=0 and not (A/'outside.json').exists(),'11_perfil_ensayo_no_emite_contacto_publico')
        d('pin',A/'store.json',ids[C],A/'c-pin.json')
        d('pin',C/'store.json',ids[A],C/'a-pin.json')
        wire='127.0.0.1:'+str(alloc())
        run('peer-add',A,'c',A/'c-pin.json','dial',wire)
        run('peer-add',C,'a',C/'a-pin.json','accept',wire)
        check(read(A/'epb-c.invalid.pub.json')==read(C/'peer.pub.json') and read(C/'epb-a.invalid.pub.json')==read(A/'peer.pub.json') and read(B/'node.json')['peers']==[],'12_contactos_descubiertos_se_convierten_en_pines_CP28_por_decision_explicita')
        native=native_path()
        if native=='AVAILABLE':
            qs=[node_start(C),node_start(A)]
            try:
                wait(lambda:all(status(n)['chain']=='epbtc-candidate' for n in (A,C)))
                wait(lambda:all(len(json.loads(run('peers',n).stdout))==1 for n in (A,C)))
                target=json.loads(run('mine',A,1).stdout)[0]
                wait(lambda:status(C)['bestblockhash']==target)
                check(status(A)['bestblockhash']==target and status(C)['blocks']==1,'13_nueva_ruta_A_C_en_Core_real_sin_intermediario')
                native='PASS'
            finally:
                for q in reversed(qs):
                    if q.poll() is None:
                        q.terminate();q.wait(timeout=30)
        print(json.dumps({'status':'PASS','checks':rows,'discovery_checks':12,'native_route':native,'scope':'private loopback rehearsal; no production'}),flush=True)
try:main()
except Exception as e:
    print(json.dumps({'status':'FAIL','checks':rows,'native_route':native,'error':str(e)}),flush=True)
    raise
finally:
    for q in reversed(kids):
        if q.poll() is None:
            try:os.killpg(q.pid,signal.SIGTERM);q.wait(timeout=10)
            except (OSError,subprocess.TimeoutExpired):
                try:os.killpg(q.pid,signal.SIGKILL);q.wait()
                except OSError:pass
