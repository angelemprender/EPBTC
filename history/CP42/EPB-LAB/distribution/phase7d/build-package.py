#!/usr/bin/env python3
import argparse,base64,hashlib,io,pathlib,zipfile
R=pathlib.Path(__file__).resolve().parents[2];D=R/'distribution/phase7d';C=R/'distribution/phase7c';G=R/'distribution/phase7b-gui';B=R/'distribution/phase7b';A=R/'distribution/phase7a';S=R/'distribution/phase5c'
p=argparse.ArgumentParser();p.add_argument('--output',type=pathlib.Path,required=True);a=p.parse_args()
files={'epbtc':(D/'epbtc').read_bytes(),'LEEME.md':(D/'LEEME.md').read_bytes(),'node/epb-node.py':(A/'epb-node.py').read_bytes()}
files['public-net/epb-discovery-public-rehearsal']=(A/'bin/epb-discovery-public-rehearsal').read_bytes()
files['public-net/epb-peer-public-rehearsal']=(A/'bin/epb-peer-public-rehearsal').read_bytes()
files['explorer/explorer.py']=(A/'explorer.py').read_bytes()
files['test/test-7b-gui.py']=(G/'test-7b-gui.py').read_bytes()
files['test/test-7c.py']=(C/'test-7c.py').read_bytes()
files['lab/network_report.py']=(C/'network_report.py').read_bytes()
files['INTERNET.md']=(C/'INTERNET.md').read_bytes()
for name,source in [('test/test-7d.py','test-7d.py'),('lab/crypto-lab.py','crypto-lab.py'),('lab/bin/epb-crypto-benchmark-rehearsal','bin/epb-crypto-benchmark-rehearsal'),('lab/QUANTUM_EVALUATION.md','QUANTUM_EVALUATION.md'),('lab/quantum-assessment-template.json','quantum-assessment-template.json')]:
    files[name]=(D/source).read_bytes()
for n in ('wallet_model.py','wallet_gui.py'):
    files['wallet/'+n]=(G/n).read_bytes()
for n in ('wallet.py','epbtc_sdk.py','segwit_addr.py','SDK.md','bin/epb-wallet-rehearsal'):
    files['wallet/'+n]=(B/n).read_bytes()
execs={'lab/bin/epb-crypto-benchmark-rehearsal','wallet/bin/epb-wallet-rehearsal','epbtc','public-net/epb-discovery-public-rehearsal','public-net/epb-peer-public-rehearsal'}
for group in ('bin','public','licenses'):
    for f in sorted((S/group).iterdir()):
        assert f.is_file() and not f.is_symlink()
        name='node/'+group+'/'+f.name;files[name]=f.read_bytes()
        if group=='bin' and f.name!='SHA256SUMS' and not f.name.endswith('.sha256'):execs.add(name)
files['SHA256SUMS']=''.join(hashlib.sha256(files[n]).hexdigest()+'  '+n+'\n' for n in sorted(files)).encode()
buf=io.BytesIO()
with zipfile.ZipFile(buf,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
    for n in sorted(files):
        info=zipfile.ZipInfo(n,date_time=(2026,12,27,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED
        z.writestr(info,files[n],compresslevel=6)
raw=buf.getvalue();digest=hashlib.sha256(raw).hexdigest()
body=(D/'installer.py').read_text()
# Set constants before main, outside source content.
constants='PAYLOAD_SHA='+repr(digest)+'\nPAYLOAD_NAMES='+repr(sorted(files))+'\nEXEC_NAMES='+repr(sorted(execs))+'\n'
runner='#!/bin/bash\n# EPBTC node rehearsal CP38; no network or production.\nset -euo pipefail\nexec python3 - "${BASH_SOURCE[0]}" "$@" <<\'PYEND\'\n'+constants+body+'\nPYEND\n: <<\'EPB6_END\'\n# EPB6_PAYLOAD\n'+base64.encodebytes(raw).decode()+'EPB6_END\n'
a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(runner);a.output.chmod(0o755)
print('payload',digest,'files',len(files),'script bytes',a.output.stat().st_size)
