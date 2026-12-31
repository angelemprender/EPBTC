"""Read-only public-address query across the verified CP51 BPQA loopback tunnel.
No Internet listener, no wallet keys, no general RPC forwarding.
"""
import contextlib,json,os,pathlib,selectors,socket,socketserver,subprocess,tempfile,threading
import epbtc_sdk as S
LIMIT=1024*1024
def receive(sock,limit=LIMIT):
    r=bytearray()
    while True:
        b=sock.recv(min(8192,limit+1-len(r)))
        if not b:break
        r.extend(b);S.need(len(r)<=limit,'Respuesta supera límite')
    return bytes(r)
def free_ports():
    with socket.socket() as a,socket.socket() as b:
        a.bind(('127.0.0.1',0));b.bind(('127.0.0.1',0))
        return a.getsockname()[1],b.getsockname()[1]
def ready(p):
    with selectors.DefaultSelector() as sel:
        sel.register(p.stderr,selectors.EVENT_READ)
        S.need(bool(sel.select(5)),'El túnel BPQA no arrancó')
        S.need(b'bridge ready on loopback' in p.stderr.readline(),'El túnel BPQA no está preparado')
def query(address,db):
    S.decode_address(address)
    import sys
    sys.path.insert(0,str(S.ROOT/'explorer'))
    try:import explorer
    finally:sys.path.pop(0)
    db=pathlib.Path(db)
    class Server(socketserver.TCPServer):
        allow_reuse_address=False
    class Handler(socketserver.BaseRequestHandler):
        def handle(self):
            self.request.settimeout(10)
            try:
                req=json.loads(receive(self.request,256))
                S.need(isinstance(req,dict) and set(req)=={'address'},'Consulta no permitida')
                addr=req['address'];S.decode_address(addr)
                with contextlib.closing(explorer.ro(db)) as c:
                    c.execute('BEGIN')
                    data={'snapshot':explorer.query(c,['status']),'history':explorer.query(c,['address',addr])}
                out=json.dumps(data,separators=(',',':')).encode()
                S.need(len(out)<=LIMIT,'Respuesta supera límite')
            except Exception:
                out=b'{"error":"Consulta rechazada o indice no disponible"}'
            self.request.sendall(out);self.request.shutdown(socket.SHUT_WR)
    tunnel=S.ROOT/'node/bin/epb-tunnel-lab'
    procs=[]
    with tempfile.TemporaryDirectory(prefix='epbtc-bpqa-query-') as td,Server(('127.0.0.1',0),Handler) as server:
        p=pathlib.Path(td);server.timeout=20
        worker=threading.Thread(target=server.handle_request,daemon=True)
        for who in ('wallet','explorer'):
            out=subprocess.run([str(tunnel),'keygen',str(p/(who+'.key'))],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=10,check=True).stdout
            (p/(who+'.pub')).write_bytes(out);(p/(who+'.pub')).chmod(0o600)
        wire,local=free_ports()
        def start(mode,who,other,listen,backend):
            proc=subprocess.Popen([str(tunnel),mode,str(p/(who+'.key')),str(p/(other+'.pub')),S.GEN,S.PROFILE,'1',str(listen),str(backend)],stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
            procs.append(proc);ready(proc)
        try:
            start('accept','explorer','wallet',wire,server.server_address[1])
            start('connect','wallet','explorer',local,wire)
            worker.start()
            with socket.create_connection(('127.0.0.1',local),timeout=10) as c:
                c.settimeout(30);c.sendall(json.dumps({'address':address}).encode());c.shutdown(socket.SHUT_WR)
                out=receive(c)
            for proc in procs:
                S.need(proc.wait(timeout=10)==0,'Sesión BPQA rechazada')
            result=json.loads(out)
            S.need(set(result)=={'snapshot','history'} and result['snapshot']['genesis']==S.GEN and result['history']['address']==address,'Respuesta de consulta incompatible')
            result['transport']='BPQA CP51 / laboratorio local autenticado'
            return result
        finally:
            for proc in procs:
                if proc.poll() is None:proc.kill()
                proc.wait()
                proc.stderr.close()
            if worker.is_alive():worker.join(timeout=2)
