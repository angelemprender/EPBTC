#!/usr/bin/env python3
"""EPBTC CP44 launcher. Installed files are immutable by convention."""
import hashlib, os, pathlib, re, sys
ROOT=pathlib.Path(__file__).resolve().parent
def verify(root):
    found=set(); expected=set(); dirs=set()
    manifest=root/'SHA256SUMS'
    if manifest.is_symlink() or not manifest.is_file():raise ValueError("manifest absent")
    for line in manifest.read_text().splitlines():
        digest,name=line.split(maxsplit=1)
        p=pathlib.PurePosixPath(name)
        if not re.fullmatch('[0-9a-f]{64}',digest) or p.is_absolute() or '..' in p.parts or str(p)!=name or name in expected or name=='SHA256SUMS':raise ValueError("invalid manifest")
        expected.add(name)
        for parent in p.parents:
            if str(parent)!='.':dirs.add(str(parent))
        q=root/p
        if q.is_symlink() or not q.is_file() or hashlib.sha256(q.read_bytes()).hexdigest()!=digest:raise ValueError("changed file: "+name)
    seen_dirs=set()
    for base,sub,files in os.walk(root,followlinks=False):
        for n in sub+files:
            q=pathlib.Path(base)/n
            if q.is_symlink():raise ValueError("symlink in installation")
            rel=str(q.relative_to(root))
            if n in sub:seen_dirs.add(rel)
            else:found.add(rel)
    if found!=expected|{'SHA256SUMS'} or seen_dirs!=dirs:raise ValueError("unexpected installation entries")
def main():
    verify(ROOT)
    args=sys.argv[1:]
    if args and args[0]=='wallet-gui':
        os.execv(sys.executable,[sys.executable,'-B',str(ROOT/'wallet/wallet_gui.py'),*args[1:]])
    if args and args[0]=='wallet':
        os.execv(sys.executable,[sys.executable,'-B',str(ROOT/'wallet/wallet.py'),*args[1:]])
    if args and args[0]=='discover':
        binary=ROOT/'public-net/epb-discovery-public-rehearsal'
        os.execv(str(binary),[str(binary),*args[1:]])
    if args and args[0]=='explorer':
        os.execv(sys.executable,[sys.executable,'-B',str(ROOT/'explorer/explorer.py'),*args[1:]])
    if args and args[0] not in ('verify','-h','--help'):
        if len(args)<2:raise ValueError("node directory required")
        path=pathlib.Path(args[1]).expanduser().resolve()
        if path==ROOT or ROOT in path.parents or path in ROOT.parents:raise ValueError("node data must be separate from installation")
    sys.stdout.flush()
    os.execv(sys.executable,[sys.executable,'-B',str(ROOT/'node/epb-node.py'),*(args or ['--help'])])
if __name__=='__main__':
    try:main()
    except (ValueError,OSError) as e:print('EPBTC ensayo:',e,file=sys.stderr);sys.exit(1)
