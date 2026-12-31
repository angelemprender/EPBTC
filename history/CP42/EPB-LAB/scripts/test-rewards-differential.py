#!/usr/bin/env python3
"""Compare native C++ lab reward math to independent integer reference."""
import pathlib, subprocess, sys, random
ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'reference'))
from monetary import allocate, nominal_total
rng=random.Random(20261226)
boundaries={0,1,2,210000,262800,420000,2**31-1}
for n in range(65):boundaries.add(n*210000)
heights=sorted({n+d for n in boundaries for d in (-1,0,1) if 0<=n+d<2**31})
heights += [rng.randrange(0,14_000_001) for _ in range(20000)]
# Partition all issuance into intervals with constant allocation.
starts=sorted({0,1,2,210001,262800,420000,*[n*210000 for n in range(1,35)]})
heights+=starts
lines=subprocess.run([str(ROOT/'.build/differential/rewards')],input=''.join(f'{h}\n' for h in heights),capture_output=True,text=True,check=True).stdout.splitlines()
assert len(lines)==len(heights)
values={}
for height,line in zip(heights,lines):
    r=allocate(height)
    expected=(height,r.miner_subsidy,r.creator_periodic,r.custodian,r.creator_initial,r.issuance)
    actual=tuple(map(int,line.split()));assert actual==expected,(actual,expected)
    values[height]=actual[-1]
total=sum((b-a)*values[a] for a,b in zip(starts,starts[1:]))
assert values[starts[-1]]==0 and total==nominal_total(),total
print(f'PASS {len(heights)} C++/Python comparisons (including 20000 sampled heights)')
print(f'PASS exact C++ scheduled issuance: {total} Polym')
