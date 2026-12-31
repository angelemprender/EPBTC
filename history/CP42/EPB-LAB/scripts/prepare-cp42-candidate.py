#!/usr/bin/env python3
"""Generate candidate constants ONLY from a fully verified public candidate PoW."""
import argparse, importlib.util,pathlib,sys
R=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(R/'distribution/phase5b'))
import genesis as G
from final_genesis import match_candidate
sp=importlib.util.spec_from_file_location('phase5render',R/'scripts/prepare-phase5c-rehearsal.py')
m=importlib.util.module_from_spec(sp);sp.loader.exec_module(m)
def make(public,cpp,rust):
    G.check_hashes()
    if set(p.name for p in public.iterdir())!=G.PUBLIC_FILES:raise ValueError('Unexpected public bundle files')
    p,g=G.verify_directory(public);match_candidate(p)
    if g['bits']!='1d00ffff':raise ValueError('Candidate PoW not difficulty 1')
    m.render(p,g,cpp,rust)
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('--public',type=pathlib.Path,required=True);a.add_argument('--cpp',type=pathlib.Path,required=True);a.add_argument('--rust',type=pathlib.Path,required=True);z=a.parse_args();make(z.public,z.cpp,z.rust)
