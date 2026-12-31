#!/usr/bin/env python3
"""Build only the epbtc-wallet overlay update; no binaries, credentials or chain data."""
import argparse,hashlib,pathlib,shutil,subprocess,tempfile
HERE=pathlib.Path(__file__).resolve().parent
VERSION='1.0.0~rc1+cp51.wallet2'
FILES=('launch.py','wallet_gui.py','wallet_model.py','wallet_store.py','bpqa_query.py','wallet_i18n.py','recovery_text.py')
def main():
    p=argparse.ArgumentParser();p.add_argument('--output',type=pathlib.Path,required=True);a=p.parse_args()
    out=a.output.absolute()
    if out.exists():raise SystemExit('El destino ya existe.')
    with tempfile.TemporaryDirectory(prefix='epbtc-wallet-package-') as t:
        root=pathlib.Path(t)/'pkg'
        def write(rel,b,mode=0o644):
            p=root/rel;p.parent.mkdir(parents=True,exist_ok=True)
            p.write_bytes(b);p.chmod(mode)
        for name in FILES:
            data=(HERE/'overlay'/name).read_bytes();compile(data,name,'exec')
            write('usr/lib/epbtc/wallet-cp51-correctivos/'+name,data)
        write('DEBIAN/control',f"""Package: epbtc-wallet
Version: {VERSION}
Section: net
Priority: optional
Architecture: amd64
Maintainer: ANGEL EMPRENDER LTD <soporte@angelemprender.com>
Depends: epbtc-node (= 1.0.0~rc1+cp51), python3-tk, gnupg
Description: EPBTC Wallet CP51 - custodia y recuperacion
 Actualiza solo la interfaz de billetera. Conserva el nodo y el consenso.
""".encode())
        write('usr/bin/epbtc-wallet',b'#!/bin/sh\nexec /usr/bin/python3 -I -B /usr/lib/epbtc/wallet-cp51-correctivos/launch.py "$@"\n',0o755)
        write('usr/share/applications/epbtc-wallet.desktop',b'[Desktop Entry]\nType=Application\nName=EPBTC Wallet\nComment=EPBTC Wallet - self-custody\nComment[es]=EPBTC Wallet - autocustodia\nExec=epbtc-wallet\nIcon=applications-office\nTerminal=false\nCategories=Office;Finance;\n')
        write('usr/share/doc/epbtc-wallet/README.md',(HERE/'LEEME.md').read_bytes())
        licenses=HERE/'LICENSES.txt'
        if licenses.exists():write('usr/share/doc/epbtc-wallet/copyright',licenses.read_bytes())
        for path in (root,*root.rglob('*')):
            if path.is_dir():path.chmod(0o755)
        subprocess.run(['dpkg-deb','--root-owner-group','-Zxz','--build',str(root),str(out)],check=True)
    print(hashlib.sha256(out.read_bytes()).hexdigest(),out.name)
if __name__=='__main__':main()
