#!/usr/bin/env python3
"""Compare actual native helper against Python arbitrary-precision arithmetic."""
import pathlib,random,subprocess,json
root=pathlib.Path(__file__).resolve().parents[1]
limit=(1<<255)-1;span=1209600;r=random.Random(22)
cases=[(t,e,span) for t in (1,1<<220,limit//4,limit//2,limit-1,limit) for e in (span//4,span-1,span,span+1,span*4)]
cases.extend((r.randrange(1,limit+1),r.randrange(span//4,span*4+1),span) for _ in range(4096))
res=subprocess.run([root/'.build/phase4c/retarget-demo'],input=''.join(f'{t:064x} {e} {s}\n' for t,e,s in cases),capture_output=True,text=True,check=True)
xs=res.stdout.splitlines();assert len(xs)==len(cases)
for (t,e,s),x in zip(cases,xs):assert int(x,16)==min(limit,t*e//s),(t,e,s,x)
print(json.dumps({'status':'PASS','cases':len(cases),'method':'native EPBExactRetarget vs Python big integers; floor and saturation'}))
