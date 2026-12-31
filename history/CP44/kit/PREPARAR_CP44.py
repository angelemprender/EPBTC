#!/usr/bin/env python3
"""Prepara distribución CP44 local, sin iniciar red ni copiar bases de datos o billeteras."""
import argparse, hashlib, json, os, pathlib, shutil, subprocess, sys, tempfile
sys.dont_write_bytecode=True
import verify_launcher as V
ROOT=pathlib.Path(__file__).resolve().parent
GEN='00000000d2cdbb180eaa2dacdf93f769665ad42c17f95dab995c72e07405cdea'
PROFILE='0364042391f42071b82e4aab02bdba5c8a0ce943031f0d3d02d705b6680d8347'
def need(b,m):
    if not b:raise ValueError(m)
def h(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def default_runtime():
    choices=[]
    for p in pathlib.Path.home().glob('epb42-build-*/runtime-candidate'):
        try:
            if json.loads((p/'node/public/genesis.json').read_text())['genesis']==GEN:choices.append(p)
        except (OSError,ValueError,KeyError):pass
    need(len(choices)==1,'usa --runtime con la ruta exacta del candidato CP42')
    return choices[0]
def replace(p,changes):
    s=p.read_text()
    for source,dst in changes:
        need(source in s,'incompatible con CP42: '+p.name)
        s=s.replace(source,dst)
    if p.suffix=='.py' or p.name=='epbtc':compile(s,str(p),'exec')
    p.write_text(s)
def main():
    os.umask(0o077)
    a=argparse.ArgumentParser(description=__doc__);a.add_argument('--runtime',type=pathlib.Path);a.add_argument('--dest',type=pathlib.Path,default=pathlib.Path.home()/'EPBTC_CP44_RUNTIME');z=a.parse_args()
    src=(z.runtime or default_runtime()).expanduser().resolve();dst=z.dest.expanduser().absolute()
    need(dst==dst.resolve() and not dst.exists() and dst!=src and src not in dst.parents and dst not in src.parents,'destino existente o no independiente')
    V.verify(src)
    need(set(p.name for p in (ROOT/'public').iterdir())=={'genesis.json','genesis-possession.json','profile.json','reward-addresses.json','role-01.json','role-02.json'},'identidad pública incompleta')
    for p in (ROOT/'public').iterdir():need(p.read_bytes()==(src/'node/public'/p.name).read_bytes(),'documento público distinto: '+p.name)
    g=json.loads((src/'node/public/genesis.json').read_text());need(g['genesis']==GEN and g['profile']==PROFILE and g['bits']=='1d00ffff','génesis incorrecto')
    raw=subprocess.run([src/'node/bin/epb-profile-probe'],capture_output=True,text=True,timeout=60,check=True).stdout
    fields=dict(l.split('=',1) for l in raw.splitlines() if '=' in l)
    for k,v in {'hash':GEN,'profile':PROFILE,'bits':'1d00ffff','pow_valid':'1','mockable':'0','no_retarget':'0','reward_1':'4895100000,49950000,49950000,1050000000000','dns_seeds':'0','fixed_seeds':'0'}.items():need(fields.get(k)==v,'parámetro nativo distinto: '+k)
    subprocess.run([src/'epbtc','verify'],check=True,timeout=120)
    print('PASS: CP42 original y génesis verificados',flush=True)
    stage=pathlib.Path(tempfile.mkdtemp(prefix='.cp44-stage-',dir=dst.parent))
    try:
        shutil.copytree(src,stage,dirs_exist_ok=True)
        node=stage/'node/epb-node.py'
        replace(node,[("    if a.cmd!='verify':fail('Candidato compilado: arranque bloqueado hasta validar despliegue')\n",''),("READY CP34 REHEARSAL","READY CP44 CANDIDATE"),("EPBTC public-capable TEST node, NO VALUE","EPBTC CP44 candidato local; pares autenticados explícitos"),("        print(rpc(n,d,'generatetodescriptor',a.count,json.loads(rpc(n,d,'getdescriptorinfo','raw(51)'))['descriptor']))","        fail('Utiliza epbtc mine con dirección minera y confirmación explícita.')")])
        sdk=stage/'wallet/epbtc_sdk.py'
        replace(sdk,[(",'generatetodescriptor'",""),("        self.check();script=decode_address(dest);integer(count,1,150)\n        desc=self.call('getdescriptorinfo','raw('+script.hex()+')')['descriptor']\n        return self.call('generatetodescriptor',count,desc,timeout=120)","        raise ValueError('Utiliza epbtc mine con dirección y confirmación explícita.')")])
        replace(stage/'wallet/wallet_gui.py',[
            ('Billetera de ensayo · sin valor real','Billetera local · candidata EPBTC'),
            ('EPBTC Wallet — ensayo','EPBTC Wallet — candidato CP44'),
            ('RED DE ENSAYO','RED CANDIDATA'),('Sin valor real.\\nCustodia local. Sin cuenta central.','Sin lanzamiento público.\\nCustodia local. Sin cuenta central.'),
            ("'ENSAYO'","'CANDIDATO'"),('Dirección de ensayo Bech32m · no válida en Bitcoin ni en una futura red definitiva.','Dirección EPBTC Bech32m · no válida en Bitcoin.'),
            ('Dirección de destino (EPBTC de ensayo)','Dirección de destino (EPBTC)'),('Nodo local de ensayo','Nodo local EPBTC'),
            ('Solo credenciales económicas de ensayo 01 o 02; no importar credenciales definitivas ni de autoridad. ¿Continuar?','Solo credenciales económicas 01 o 02 del génesis EPBTC; mantén tus copias cifradas. ¿Continuar?'),
            (' · ensayo',' · EPBTC'),('transacción firmada de ensayo','transacción firmada EPBTC'),('Billetera gráfica de ensayo EPBTC (sin valor real)','Billetera gráfica del candidato EPBTC')])
        replace(stage/'explorer/explorer.py',[('Registro independiente · ensayo sin valor','Registro independiente · candidato EPBTC')])
        # Keep all original native binaries and public identity intact.
        miner=stage/'miner-bin';miner.mkdir(mode=0o700)
        need(h(ROOT/'overlay/epb-genesis-mine')=='5c1854176e784122403aced532ba73b8c4282e6a412e7be118ab2ce5492860e8','hash minero CP42 incorrecto')
        shutil.copy2(ROOT/'overlay/epb-genesis-mine',miner/'epb-genesis-mine');(miner/'epb-genesis-mine').chmod(0o700)
        shutil.copy2(ROOT/'overlay/cp44.py',stage/'cp44.py')
        shutil.copy2(ROOT/'verify_launcher.py',stage/'epbtc')
        replace(stage/'epbtc',[("    args=sys.argv[1:]","    args=sys.argv[1:]\n    if args and args[0] in ('mine','export-chain','import-chain'):\n        os.execv(sys.executable,[sys.executable,'-B',str(ROOT/'cp44.py'),*args])"),("EPBTC ensayo:","EPBTC CP44:")])
        (stage/'epbtc').chmod(0o700)
        (stage/'LEEME.txt').write_text('CP44 candidato local. Mismo génesis y binarios CP42. No activación pública automática. Conservar el datadir y respaldos CP43. Consulte LEEME.md del kit.\n')
        (stage/'SHA256SUMS').write_text(''.join(f'{h(p)}  {p.relative_to(stage)}\n' for p in sorted(stage.rglob('*')) if p.is_file() and p!=stage/'SHA256SUMS'))
        V.verify(stage);subprocess.run([stage/'epbtc','verify'],check=True,timeout=120)
        need(not dst.exists(),'el destino apareció durante preparación')
        stage.rename(dst)
        print('PASS: distribución CP44 preparada, CP42 intacto, nodo NO iniciado:',dst,flush=True)
    finally:
        if stage.exists():shutil.rmtree(stage)
if __name__=='__main__':
    try:main()
    except (Exception,KeyboardInterrupt) as e:print('CP44 no completado:',e,file=sys.stderr);sys.exit(1)
