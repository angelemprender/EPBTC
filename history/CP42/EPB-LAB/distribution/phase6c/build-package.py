#!/usr/bin/env python3
"""Build trusted, offline CP32/CP33 dual-release installer from the fixed input."""
import argparse,base64,hashlib,io,json,pathlib,zipfile
R=pathlib.Path(__file__).resolve().parents[2]
D=R/'distribution/phase6c'
B=R/'distribution/phase6b'
S=R/'distribution/phase5c'
def sha(x):return hashlib.sha256(x).hexdigest()
def make_manifest(files):
    return ''.join(f'{sha(files[n])}  {n}\n' for n in sorted(files) if n!='SHA256SUMS').encode()
def main():
    p=argparse.ArgumentParser();p.add_argument('--output',type=pathlib.Path,required=True);a=p.parse_args()
    base={'epbtc':(B/'epbtc').read_bytes(),'LEEME.md':(B/'LEEME.md').read_bytes(),
          'node/epb-node.py':(S/'epb-node.py').read_bytes(),
          'discovery/epb-discovery-lab':(B/'bin/epb-discovery-lab').read_bytes(),
          'discovery/test-discovery.py':(B/'test-discovery.py').read_bytes()}
    execs={'epbtc','discovery/epb-discovery-lab'}
    for g in ('bin','public','licenses'):
        for f in sorted((S/g).iterdir()):
            if not f.is_file() or f.is_symlink():raise ValueError('invalid input')
            n='node/'+g+'/'+f.name;base[n]=f.read_bytes()
            if g=='bin' and f.name!='SHA256SUMS' and not f.name.endswith('.sha256'):execs.add(n)
    base['SHA256SUMS']=make_manifest(base)
    genesis=json.loads(base['node/public/genesis.json'])
    profile=json.loads(base['node/public/profile.json'])
    common={n:sha(v) for n,v in base.items() if n.startswith(('node/','discovery/'))}
    meta={'schema':'epbtc-local-release-v1','release':33,'compatible_release':32,
          'genesis':genesis['genesis'],'profile':genesis['profile'],'storage_epoch':'cp28-rehearsal',
          'network':profile['network'],'public_launch':False,'value':False,'runtime_sha256':common}
    delta={'ACTUALIZACION.md':(D/'LEEME.md').read_bytes(),
           'release.json':(json.dumps(meta,sort_keys=True,indent=2)+'\n').encode()}
    new=base|delta
    new['SHA256SUMS']=make_manifest(new)
    data={'base/'+n:v for n,v in base.items()}|{'delta/'+n:v for n,v in delta.items()}|{'delta/SHA256SUMS':new['SHA256SUMS']}
    b=io.BytesIO()
    with zipfile.ZipFile(b,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for n in sorted(data):
            i=zipfile.ZipInfo(n,(2026,12,27,0,0,0));i.compress_type=zipfile.ZIP_DEFLATED
            z.writestr(i,data[n],compress_type=zipfile.ZIP_DEFLATED,compresslevel=6)
    raw=b.getvalue()
    constants=f'PAYLOAD_SHA={sha(raw)!r}\nPAYLOAD_NAMES={sorted(data)!r}\nEXEC_NAMES={sorted(execs)!r}\nBASE_MANIFEST_SHA={sha(base["SHA256SUMS"])!r}\nNEW_MANIFEST_SHA={sha(new["SHA256SUMS"])!r}\n'
    body=(D/'installer.py').read_text()
    script="#!/bin/bash\n# EPBTC CP33 rehearsal only\nset -euo pipefail\nexec python3 - \"${BASH_SOURCE[0]}\" \"$@\" <<'PYEND'\n"+constants+body+"\nPYEND\n: <<'EPB6C_END'\n# EPB6C_PAYLOAD\n"+base64.encodebytes(raw).decode()+"EPB6C_END\n"
    a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(script);a.output.chmod(0o755)
    print('payload',sha(raw),'base',len(base),'CP33',len(new),'bytes',a.output.stat().st_size)
if __name__=='__main__':main()
