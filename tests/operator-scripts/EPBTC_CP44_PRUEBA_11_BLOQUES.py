#!/usr/bin/env python3
"""CP44: 11 bloques canónicos, réplica LAN directa y reconexión. Solo laboratorio privado."""
import argparse, fcntl, hashlib, importlib.util, ipaddress, json, os, pathlib, re, secrets
import shlex, shutil, socket, subprocess, sys, tempfile, time
sys.dont_write_bytecode = True
HOME = pathlib.Path.home()
GEN = '00000000d2cdbb180eaa2dacdf93f769665ad42c17f95dab995c72e07405cdea'
PROFILE = '0364042391f42071b82e4aab02bdba5c8a0ce943031f0d3d02d705b6680d8347'
BLOCK102 = '0000000038fc0f00728e2f385441c6512107e4def7882a3105f2de89da6f8da2'
MINER = 'epb1zqvn2yxdnc7n4v7rzf6egsthpplj8jp26dwemjv9g4e3rl78l8j7cvdlm6rf'
ALLOWED = set('''epbtc cp44.py LEEME.txt
node/epb-node.py node/bin/bitcoind node/bin/bitcoin-cli node/bin/epb-peer-lab
node/bin/epb-tunnel-lab node/bin/epb-policy-verify-lab
node/bin/epb-policy-verify-lab.sha256 node/bin/epb-profile-probe node/bin/SHA256SUMS
node/public/genesis.json node/public/genesis-possession.json node/public/profile.json
node/public/reward-addresses.json node/public/role-01.json node/public/role-02.json node/public/SHA256SUMS
node/licenses/BPQA-LICENSE.txt node/licenses/Bitcoin-MIT.txt node/licenses/EPB-BPQA-GPL.txt node/licenses/PHASE5-EPB.txt
wallet/epbtc_sdk.py wallet/wallet.py wallet/segwit_addr.py wallet/SDK.md wallet/wallet_model.py wallet/wallet_gui.py
wallet/bin/epb-wallet-rehearsal explorer/explorer.py
public-net/epb-peer-public-rehearsal public-net/epb-discovery-public-rehearsal miner-bin/epb-genesis-mine'''.split())
def need(ok, msg):
    if not ok: raise RuntimeError(msg)
def sha(p):
    with p.open('rb') as f: return hashlib.file_digest(f, 'sha256').hexdigest()
def run(*args, capture=False, timeout=120):
    q = subprocess.run(list(map(str, args)), check=True, timeout=timeout, text=True,
                       stdout=subprocess.PIPE if capture else None)
    return q.stdout.strip() if capture else None
def verify(root):
    need(root.is_dir() and not root.is_symlink(), 'No se encuentra una distribución CP44 regular.')
    ps = list(root.rglob('*'))
    need(not any(p.is_symlink() or not (p.is_file() or p.is_dir()) for p in ps), 'Entradas no permitidas en distribución.')
    actual = {p.relative_to(root).as_posix() for p in ps if p.is_file()}
    need(actual == ALLOWED | {'SHA256SUMS'}, 'Distribución inesperada: no se copiará ningún archivo. Revisar lista de CP44.')
    found = set()
    for line in (root/'SHA256SUMS').read_text().splitlines():
        h, n = line.split(maxsplit=1)
        need(n in ALLOWED and n not in found and re.fullmatch('[0-9a-f]{64}', h) and sha(root/n)==h, 'Manifiesto incorrecto.')
        found.add(n)
    need(found == ALLOWED, 'Manifiesto incompleto.')
    g = json.loads((root/'node/public/genesis.json').read_text())
    need(g['genesis']==GEN and g['profile']==PROFILE, 'Identidad EPBTC distinta.')
def load(root, name):
    spec = importlib.util.spec_from_file_location(name, root/'cp44.py')
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
def lan_copy(src, dst):
    verify(src)
    shutil.copytree(src, dst)
    p = dst/'node/epb-node.py'
    s = p.read_text()
    old = "proxy=subprocess.Popen([R.parent/'public-net/epb-peer-public-rehearsal',n/'proxy.json']"
    need(s.count(old)==1 and 'public_rehearsal' in s and 'globally_routable' in s, 'Supervisor no corresponde a CP44.')
    s = s.replace(old, "proxy=subprocess.Popen([B/'epb-peer-lab',n/'proxy.json']")
    s = s.replace('public_rehearsal', 'private_lan').replace('--public-rehearsal','--private-lan')
    a, b = s.index('def wire('), s.index('def config(')
    s = s[:a]+'''def wire(s,lan,binding=False):
    host,port=s.rsplit(':',1);ip=ipaddress.IPv4Address(host)
    private=ip in ipaddress.IPv4Network('192.168.122.0/24')
    if not 1024<=int(port)<=65535 or not (ip.is_loopback or lan and private):fail('solo loopback o LAN de laboratorio 192.168.122.0/24')
'''+s[b:]
    s = s.replace('READY CP44 CANDIDATE','READY CP44 LAN LAB')
    compile(s,str(p),'exec');p.write_text(s)
    (dst/'LEEME.txt').write_text('CP44 LAN LAB: copia temporal. Usa epb-peer-lab existente; solo 192.168.122.0/24. Sin lanzamiento, sin cambios de consenso, no copiar billeteras.\n')
    (dst/'SHA256SUMS').write_text(''.join(f'{sha(dst/n)}  {n}\n' for n in sorted(ALLOWED)))
    verify(dst)
def freeport():
    with socket.socket() as s:
        s.bind(('127.0.0.1',0));return s.getsockname()[1]
def wait(fn, processes, seconds=150):
    end=time.monotonic()+seconds
    while time.monotonic()<end:
        need(all(p.poll() is None for p in processes),'Un supervisor se detuvo; revisar únicamente sus logs locales.')
        try:
            if fn(): return
        except (OSError, ValueError, RuntimeError, subprocess.SubprocessError): pass
        time.sleep(2)
    raise RuntimeError('Tiempo de sincronización agotado.')
def available_mib(meminfo):
    found = re.search(r'^MemAvailable:\s+(\d+) kB$', meminfo, re.M)
    need(found is not None, 'No se pudo medir memoria disponible.')
    return int(found.group(1)) // 1024

def miner_idle(node):
    fd = os.open(node/'mine.lock',os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
    try:
        try: fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError: raise RuntimeError('Hay otro minero CP44 ejecutándose. Detén solo esa minería y reintenta.')
    finally: os.close(fd)

def new_block(F, RA, M, previous_height, previous_hash, mine_one):
    # La única fuente de nuevos bloques es el nodo original, por su CLI existente.
    info = F.info()
    need(info['blocks']==previous_height and info['bestblockhash']==previous_hash,'Cambió la cadena original fuera de la prueba.')
    ai = RA.info()
    need(ai['blocks']==previous_height and ai['bestblockhash']==previous_hash,'La réplica A no tiene el padre previsto.')
    h = previous_height+1
    mine_one(h)
    info = F.info()
    need(info['blocks']==h,'Altura original inesperada después de minería.')
    bh=info['bestblockhash']
    raw=F.raw('getblock',bh,0); b=bytes.fromhex(raw)
    need(len(b)>80 and M.h256(b[:80])[::-1].hex()==bh and b[4:36][::-1].hex()==previous_hash,
         'Cabecera o padre del bloque original incorrectos.')
    need(int.from_bytes(M.h256(b[:80]),'little')<=M.target(int.from_bytes(b[72:76],'little')),'PoW incorrecta.')
    # Se suministra el bloque público únicamente a A. B debe recibirlo por P2P.
    t=time.monotonic()
    reply=RA.raw('submitblock',raw)
    need(reply in ('','null','duplicate') and RA.info()['bestblockhash']==bh and RA.info()['blocks']==h,'A no aceptó el bloque canónico.')
    return h,bh,t

def main():
    os.umask(0o077)
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--vm',default='192.168.122.191')
    ap.add_argument('--runtime',type=pathlib.Path,default=HOME/'EPBTC_CP44_RUNTIME')
    ap.add_argument('--node',type=pathlib.Path,default=HOME/'EPBTC_LOCAL_CP43/node')
    ap.add_argument('--confirm-11-blocks',action='store_true',required=True,help='Autoriza exactamente 11 bloques nuevos en el nodo original.')
    ap.add_argument('--threads',type=int,choices=range(1,5),default=4)
    z=ap.parse_args()
    report={'schema':'epbtc-cp44-vm-11blocks-v1','status':'FAIL','genesis':GEN,'profile':PROFILE,'public_launch':False,'internet_public':'NOT_TESTED','mining':'ORIGINAL_CANONICAL_ONLY','topology':'Original isolated -> public block via local RPC -> replica A -> BPQA TCP -> VM B','checks':[],'blocks':[],'threads':z.threads}
    def mark(n,**data):
        report['checks'].append(dict(check=n,status='PASS',**data)); print('PASS:',n,flush=True)
    a=b=None; streams=[]; master=False; remote_dir=None; work=None; sshbase=None
    try:
        need(os.getuid()!=0,'Ejecuta como usuario normal, sin sudo.')
        vm=str(ipaddress.IPv4Address(z.vm))
        need(ipaddress.IPv4Address(vm) in ipaddress.IPv4Network('192.168.122.0/24'),'Solo laboratorio privado Libvirt.')
        route=json.loads(run('ip','-j','route','get',vm,capture=True))[0]
        host=route.get('prefsrc',route.get('src',''))
        need(route.get('dev')=='virbr0' and ipaddress.IPv4Address(host) in ipaddress.IPv4Network('192.168.122.0/24') and host!=vm,'La VM debe estar en virbr0.')
        src=z.runtime.expanduser().absolute(); founder=z.node.expanduser().resolve()
        verify(src);run(src/'epbtc','verify')
        M=load(src,'cp44_original')
        F=M.RPC(founder)
        miner_idle(founder)
        fi=F.info(); h=fi['blocks']; tip=fi['bestblockhash']
        baseline_h,baseline_tip=h,tip
        report['baseline_height']=h;report['baseline_tip']=tip
        need(available_mib(pathlib.Path('/proc/meminfo').read_text())>=3072,'Menos de 3 GiB disponibles en Mint; cierra aplicaciones antes de probar.')
        print(f'Altura inicial {h}. Altura final prevista {h+11}. No iniciar otro minero.',flush=True)
        need(h>=102 and F.raw('getblockhash',102)==BLOCK102,'El nodo original debe conservar el bloque 102.')
        mark('founder_original_reads_verified_after_restart',height=h,tip=tip)
        work=pathlib.Path(tempfile.mkdtemp(prefix='epbvm-',dir=HOME))
        rt=work/'runtime'; lan_copy(src,rt); run(rt/'epbtc','verify')
        chain=work/'chain-public.jsonl'
        M.export_chain(F,chain)
        mark('original_runtime_unchanged_lan_copy_and_public_export',height=h)
        target='epbtc@'+vm
        sock=str(work/'ssh.sock')
        print('Conectando al servidor virtual; introduce su contraseña SSH.',flush=True)
        run('ssh','-M','-S',sock,'-o','StrictHostKeyChecking=yes','-o','ControlPersist=no','-o','ClearAllForwardings=yes','-N','-f',target,timeout=120)
        master=True
        sshbase=['ssh','-S',sock,'-o','ControlMaster=no','-o','BatchMode=yes',target]
        def remote(*args,capture=True,timeout=120):
            return run(*sshbase,shlex.join(list(map(str,args))),capture=capture,timeout=timeout)
        def scp(*args):
            run('scp','-p','-o','ControlPath='+sock,'-o','ControlMaster=no','-o','BatchMode=yes',*args,timeout=180)
        need(remote('hostname')=='epbtc-node-02','El servidor no tiene el nombre esperado.')
        remote_dir=remote('mktemp','-d','/home/epbtc/epbvm-XXXXXX')
        need(re.fullmatch(r'/home/epbtc/epbvm-[A-Za-z0-9]+',remote_dir),'Directorio remoto inesperado.')
        rr=remote_dir+'/runtime'; bn=remote_dir+'/b'
        # The only transferred local directory is the exact verified software distribution.
        run('scp','-r','-p','-o','ControlPath='+sock,'-o','ControlMaster=no','-o','BatchMode=yes',rt,target+':'+rr,timeout=180)
        remote(rr+'/epbtc','verify',capture=False)
        mark('independent_ubuntu_runtime_manifest_verified',host=host,guest=vm)
        A=work/'a'; R=load(rt,'cp44_lan')
        pa=freeport()
        def vmport():
            return int(remote('python3','-c',"import socket; s=socket.socket();s.bind(('127.0.0.1',0));print(s.getsockname()[1])"))
        pb=vmport(); wire=vmport()
        while pb==wire: wire=vmport()
        def lc(*args): run(rt/'epbtc',*args)
        def rc(*args,capture=True,timeout=120): return remote(rr+'/epbtc',*args,capture=capture,timeout=timeout)
        lc('init',A,'--rpc-port',pa,'--private-lan')
        rc('init',bn,'--rpc-port',pb,'--private-lan',capture=False)
        scp(target+':'+bn+'/peer.pub.json',work/'b.pub.json')
        scp(A/'peer.pub.json',target+':'+remote_dir+'/a.pub.json')
        need(sha(A/'peer.pub.json')!=sha(work/'b.pub.json'),'Identidades coinciden.')
        mark('distinct_peer_identities_public_pins_only')
        def startlocal():
            f=(work/'a-supervisor.log').open('a');streams.append(f)
            return subprocess.Popen([rt/'epbtc','run',A],stdout=f,stderr=subprocess.STDOUT,start_new_session=True)
        def startremote():
            f=(work/'b-supervisor.log').open('a');streams.append(f)
            # Bounded lifetime even if host or SSH stops unexpectedly.
            cmd='umask 077; printf "%s\\n" "$$" > '+shlex.quote(remote_dir+'/supervisor.pid')+'; exec '+shlex.join(['timeout','--signal=TERM','7200',rr+'/epbtc','run',bn])
            return subprocess.Popen(sshbase+[cmd],stdout=f,stderr=subprocess.STDOUT,start_new_session=True)
        def stoplocal(p):
            if p and p.poll() is None: p.terminate();p.wait(timeout=45)
        def stopremote(p):
            if p and p.poll() is None:
                # PID is written only by our private, per-test wrapper.
                pid=remote('cat',remote_dir+'/supervisor.pid')
                need(pid.isdigit() and int(pid)>1,'PID de laboratorio inválido.')
                remote('kill','-TERM',pid)
                p.wait(timeout=60)
        def bstatus(): return json.loads(rc('status',bn,timeout=30))
        # First show B starts from its own genesis, with no data imported.
        b=startremote()
        wait(lambda:bstatus()['blocks']==0 and bstatus()['bestblockhash']==GEN,[b])
        mark('ubuntu_node_starts_from_genesis_only')
        stopremote(b);b=None
        a=startlocal()
        wait(lambda:R.RPC(A).info()['blocks']==0,[a])
        R.import_chain(R.RPC(A),chain)
        need(R.RPC(A).info()['bestblockhash']==tip,'Importación A incorrecta.')
        stoplocal(a);a=None
        mark('mint_lab_node_revalidates_original_public_blocks',height=h)
        lc('peer-add',A,'ubuntu',work/'b.pub.json','dial',f'{vm}:{wire}')
        rc('peer-add',bn,'mint',remote_dir+'/a.pub.json','accept',f'{vm}:{wire}',capture=False)
        b=startremote()
        wait(lambda:bstatus()['blocks']==0,[b])
        a=startlocal()
        def synced():
            ai=R.RPC(A).info(); bi=bstatus()
            return ai['blocks']==bi['blocks']==h and ai['bestblockhash']==bi['bestblockhash']==tip and all(any(x.get('version',0)>0 for x in peers) for peers in (R.RPC(A).call('getpeerinfo'),json.loads(rc('peers',bn))))
        print('Esperando sincronización directa BPQA entre IP de Mint y Ubuntu...',flush=True)
        wait(synced,[a,b],300)
        def direct():
            lines=remote('ss','-tn','state','established').splitlines()
            return any(f'{vm}:{wire}' in line and host+':' in line for line in lines)
        need(direct(),'No se observó socket TCP directo entre las dos IP.')
        mark('direct_authenticated_bpqa_tcp_sync',height=h,tip=tip,host=host,guest=vm,port=wire)
        def utxos():
            u=R.RPC(A).call('gettxoutsetinfo')
            v=json.loads(remote(rr+'/node/bin/bitcoin-cli','-chain=epbtc-candidate','-conf='+bn+'/empty.conf','-datadir='+bn+'/data','-rpcconnect=127.0.0.1','-rpcport='+str(pb),'gettxoutsetinfo',timeout=120),parse_float=__import__('decimal').Decimal)
            key=next((k for k in ('hash_serialized_3','hash_serialized_2','muhash') if k in u and k in v),None)
            need(key is not None and all(u[k]==v[k] for k in ('height','bestblock','txouts','total_amount',key)),'Estado UTXO no coincide.')
            return dict(height=u['height'],txouts=u['txouts'],total_amount=str(u['total_amount']),utxo_commitment=u[key])
        mark('independent_utxo_state_equal',**utxos())
        RA=R.RPC(A)
        def peers_a(): return any(x.get('version',0)>0 for x in RA.call('getpeerinfo'))
        def resources(check_guest=True):
            host_free=available_mib(pathlib.Path('/proc/meminfo').read_text())
            vm_free=available_mib(remote('cat','/proc/meminfo')) if check_guest else None
            need(host_free>=2048,'RAM disponible de Mint inferior a 2 GiB; se detiene la prueba antes del siguiente bloque.')
            need(vm_free is None or vm_free>=256,'RAM disponible de Ubuntu inferior a 256 MiB.')
            return {'host_available_mib':host_free,'guest_available_mib':vm_free}
        def mine_one(height):
            miner_idle(founder)
            run(src/'epbtc','mine',founder,'--address',MINER,'--to-height',height,'--threads',z.threads,'--confirm-mining',timeout=1800)
        def advance(online):
            nonlocal h,tip
            need(a.poll() is None,'A se detuvo.')
            before=resources()
            if online:
                wait(synced,[a,b],300);need(direct(),'Falta TCP directo antes de minar.')
            else:
                need(b is None and not peers_a(),'B debe permanecer desconectado.')
            h,tip,t=new_block(F,RA,M,h,tip,mine_one)
            item={'height':h,'hash':tip,'guest_expected_online':online,'resources_before':before}
            report['blocks'].append(item)
            if online:
                wait(synced,[a,b],300)
                need(direct(),'Falta TCP directo después de propagar.')
                item['replica_to_vm_sync_seconds_upper_bound']=round(time.monotonic()-t,3)
                item['guest_received']=True;item['utxos']=utxos()
                print(f'PASS: bloque {h} recibido por B mediante BPQA',flush=True)
            else:
                need(not peers_a(),'Se detectó un par durante desconexión.')
                item['guest_received']=False
                print(f'PASS: bloque {h} aceptado en original y A mientras B está detenido',flush=True)
            item['resources_after']=resources()
        print('FASE 1/3: 5 bloques nuevos, ambos participantes LAN conectados.',flush=True)
        for _ in range(5):advance(True)
        mark('five_new_blocks_propagate_directly_a_to_b',height=h,tip=tip,**{'blocks_tested':5})
        offline_h,offline_tip=h,tip
        stopremote(b);b=None
        wait(lambda:not peers_a(),[a],90)
        print('FASE 2/3: 3 bloques, nodo B detenido (la VM sigue encendida).',flush=True)
        for _ in range(3):advance(False)
        mark('three_blocks_while_b_offline',height=h,tip=tip,guest_last_verified_height=offline_h,guest_last_verified_tip=offline_tip)
        print('FASE 3/3: reiniciando B, recuperación de los 3 bloques y otros 3 en directo.',flush=True)
        b=startremote();wait(synced,[a,b],300)
        need(direct(),'No se observa TCP directo después de reiniciar.')
        mark('ubuntu_catches_up_three_missed_blocks',**utxos())
        for _ in range(3):advance(True)
        mark('three_more_blocks_after_reconnection',height=h,tip=tip)
        need(h==baseline_h+11 and len(report['blocks'])==11,'La prueba no produjo exactamente 11 bloques.')
        need(F.info()['blocks']==h and F.info()['bestblockhash']==tip and F.raw('getblockhash',baseline_h)==baseline_tip,'La cadena original no conserva su prefijo inicial.')
        u=F.call('gettxoutsetinfo');v=RA.call('gettxoutsetinfo')
        key=next((k for k in ('hash_serialized_3','hash_serialized_2','muhash') if k in u and k in v),None)
        need(key is not None and all(u[k]==v[k] for k in ('height','bestblock','txouts','total_amount',key)),'Estado UTXO original/A no coincide.')
        mark('final_canonical_and_both_lab_states_equal',tip=tip,**utxos())
        stopremote(b);b=None;stoplocal(a);a=None
        verify(src)
        report['final_height']=h;report['final_tip']=tip
        mark('software_unchanged_original_chain_extended_only',height=h,tip=tip)
        report['status']='PASS'
    except (Exception,KeyboardInterrupt) as e:
        report['error']=str(e).replace(str(HOME),'<HOME>')[:350]
        print('PRUEBA INCOMPLETA:',report['error'],flush=True)
    finally:
        if b is not None and b.poll() is None:
            try: stopremote(b)
            except Exception: print('No se confirmó parada B; límite de tiempo remoto activo.',flush=True)
        if a is not None and a.poll() is None:
            try: stoplocal(a)
            except Exception: print('No se confirmó parada A; revisar supervisor local.',flush=True)
        for f in streams:f.close()
        if master:
            try:run('ssh','-S',sock,'-O','exit',target,timeout=20)
            except Exception:pass
        out=HOME/('EPBTC_CP44_11_BLOQUES_RESULTADOS_'+time.strftime('%Y%m%d-%H%M%S')+'-'+secrets.token_hex(3)+'.json')
        out.write_text(json.dumps(report,indent=2)+'\n')
        print('ENVÍA SOLO EL INFORME:',out,flush=True)
        print('Si la prueba no acaba, los bloques ya aceptados en el original se conservan. No reinicies el génesis.',flush=True)
        if work:print('Laboratorio local conservado (no compartir):',work,flush=True)
    return 0 if report['status']=='PASS' else 1
if __name__=='__main__':sys.exit(main())
