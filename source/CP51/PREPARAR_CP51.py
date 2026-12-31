#!/usr/bin/env python3
"""EPBTC CP51: prepara una copia del software CP44, no inicia nodos ni toca datos."""
import argparse, hashlib, json, os, pathlib, platform, shutil, subprocess, sys, tempfile
sys.dont_write_bytecode=True
import verify_launcher as V
ROOT=pathlib.Path(__file__).resolve().parent
GEN='00000000d2cdbb180eaa2dacdf93f769665ad42c17f95dab995c72e07405cdea'
PROFILE='0364042391f42071b82e4aab02bdba5c8a0ce943031f0d3d02d705b6680d8347'
BINS={n:'node/bin/'+n for n in ('epb-peer-lab','epb-tunnel-lab','epb-policy-verify-lab')}
BINS.update({'epb-wallet-rehearsal':'wallet/bin/epb-wallet-rehearsal',
 'epb-peer-public-rehearsal':'public-net/epb-peer-public-rehearsal',
 'epb-discovery-public-rehearsal':'public-net/epb-discovery-public-rehearsal'})
REVISED=set(BINS.values())|{'node/bin/epb-policy-verify-lab.sha256','node/bin/SHA256SUMS','SHA256SUMS'}
FIXED={'epbtc','cp44.py','LEEME.txt','node/epb-node.py','node/bin/bitcoind','node/bin/bitcoin-cli','node/bin/epb-profile-probe',
 'node/public/SHA256SUMS','miner-bin/epb-genesis-mine','wallet/epbtc_sdk.py','wallet/wallet.py','wallet/segwit_addr.py','wallet/wallet_model.py','wallet/wallet_gui.py','wallet/SDK.md','explorer/explorer.py',
 *('node/licenses/'+n for n in ('BPQA-LICENSE.txt','PHASE5-EPB.txt','EPB-BPQA-GPL.txt','Bitcoin-MIT.txt'))}
def need(ok,msg):
    if not ok:raise ValueError(msg)
def h(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def hashes(root):
    return {p.relative_to(root).as_posix():h(p) for p in root.rglob('*') if p.is_file()}
def manifest(root):
    (root/'SHA256SUMS').write_text(''.join(f'{v}  {k}\n' for k,v in sorted(hashes(root).items()) if k!='SHA256SUMS'))
def check_identity(root):
    expected=json.loads((ROOT/'identidad-publica.json').read_text())
    for name,digest in expected.items():need(h(root/'node/public'/name)==digest,'identidad pública distinta: '+name)
    need(set(hashes(root))==FIXED|REVISED|{'node/public/'+n for n in expected},'estructura CP44 distinta; no copiar directorios de datos')
    raw=subprocess.run([root/'node/bin/epb-profile-probe'],capture_output=True,text=True,check=True,timeout=30).stdout
    d=dict(x.split('=',1) for x in raw.splitlines() if '=' in x)
    for k,v in {'hash':GEN,'profile':PROFILE,'bits':'1d00ffff','pow_valid':'1','mockable':'0','no_retarget':'0','reward_1':'4895100000,49950000,49950000,1050000000000','dns_seeds':'0','fixed_seeds':'0'}.items():
        need(d.get(k)==v,'parámetro nativo distinto: '+k)
    subprocess.run([root/'epbtc','verify'],check=True,timeout=90)
def stage(src,dest):
    before=hashes(src)
    shutil.copytree(src,dest,dirs_exist_ok=True)
    for name,rel in BINS.items():
        shutil.copyfile(ROOT/'binaries'/name,dest/rel);(dest/rel).chmod(0o700)
    (dest/'node/bin/epb-policy-verify-lab.sha256').write_text(h(dest/'node/bin/epb-policy-verify-lab')+'\n')
    manifest(dest/'node/bin');manifest(dest)
    after=hashes(dest)
    need(set(after)==set(before),'estructura de archivos cambió')
    need(all(before[p]==after[p] for p in before if p not in REVISED),'archivo fuera del alcance CP51 cambió')
    need(hashes(src)==before,'origen modificado durante preparación')
    V.verify(dest)
    return before,after
def main():
    os.umask(0o077)
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--runtime',type=pathlib.Path,default=pathlib.Path.home()/'EPBTC_CP44_RUNTIME')
    p.add_argument('--dest',type=pathlib.Path,default=pathlib.Path.home()/'EPBTC_CP51_RUNTIME')
    a=p.parse_args()
    need(os.getuid()!=0 and sys.platform=='linux' and platform.machine()=='x86_64','Linux x86_64, sin sudo')
    need(tuple(map(int,os.confstr('CS_GNU_LIBC_VERSION').split()[1].split('.'))) >= (2,34),'GLIBC 2.34 o posterior requerida')
    V.verify(ROOT)
    src=a.runtime.expanduser().absolute();dest=a.dest.expanduser().absolute()
    need(src==src.resolve() and src.is_dir() and dest==dest.resolve() and not dest.exists() and dest!=src and src not in dest.parents and dest not in src.parents,'origen o destino no independiente, o destino existente')
    need(dest.parent.is_dir() and ROOT not in dest.parents and dest not in ROOT.parents,'destino fuera del kit')
    V.verify(src);check_identity(src)
    temp=pathlib.Path(tempfile.mkdtemp(prefix='.cp51-stage-',dir=dest.parent))
    try:
        before,after=stage(src,temp)
        check_identity(temp)
        # Exercise the installed signing program with a disposable encrypted wallet, never a real vault.
        sys.path.insert(0,str(temp/'wallet'))
        import wallet as W, epbtc_sdk as S, secrets
        with tempfile.TemporaryDirectory(prefix='epb-cp51-check-') as d:
            pw=secrets.token_urlsafe(32);v=pathlib.Path(d)/'wallet'
            doc=W.create(v,3,pw);need(W.unlock(v,pw)['script']==doc['script'],'billetera sintética no recuperada')
            coin={'txid':hashlib.sha256(b'CP51 local synthetic coin').hexdigest(),'vout':0,'amount_polym':100000000,'created':1,'script':doc['script'],'coinbase':True}
            plan=S.plan_from_coins(doc,[coin],S.address(S.public_script(doc)),40000000,100000,102)
            w=W.unlock(v,pw,S.request(plan,0))
            r=subprocess.run([temp/'node/bin/epb-policy-verify-lab'],input=S.request(plan,0,w),capture_output=True,timeout=30)
            need(r.returncode==0 and r.stdout==b'VALID\n','verificador local rechazó la firma sintética')
        V.verify(temp);need(hashes(src)==before and not dest.exists(),'origen o destino cambió')
        temp.rename(dest)
        print('PASS CP51: copia preparada:',dest)
        print('Core, génesis, datos y billeteras originales intactos. Nodo NO iniciado. Sin minería ni publicación.')
    finally:
        if temp.exists():shutil.rmtree(temp)
if __name__=='__main__':
    try:main()
    except (Exception,KeyboardInterrupt) as e:print('CP51 NO COMPLETADO:',str(e),file=sys.stderr);sys.exit(1)
