#!/usr/bin/env python3
"""Independent canonical digest encoding, then CLI verification (same crypto provider)."""
import base64, copy, hashlib, json, pathlib, struct, subprocess
ROOT=pathlib.Path(__file__).resolve().parents[1]
vec=json.loads((ROOT/'evidence/epb-auth-vector.json').read_text())
req=vec['request']; c=req['context']; s=c['scope']
def frame(*parts):return b''.join(struct.pack('>Q',len(p))+p for p in parts)
def h(*parts):return hashlib.sha256(frame(*parts)).digest()
def script(v):
    v=base64.b64decode(v,validate=True)
    return struct.pack('>I',len(v))+v
scope=h(b'EPB/scope/v1',bytes(s['genesis']),bytes(s['policy']),struct.pack('>I',s['epoch']))
p=struct.pack('>iIII',c['tx_version'],c['lock_time'],c['selected_input'],len(c['inputs']))
for i in c['inputs']:
    p+=bytes(i['txid'])+struct.pack('>IIq',i['vout'],i['sequence'],i['amount'])+script(i['script'])
p+=struct.pack('>I',len(c['outputs']))
for o in c['outputs']:p+=struct.pack('>q',o['amount'])+script(o['script'])
assert h(b'EPB/proposed-witness-spend/v1',scope,p).hex()==vec['digest']
print('PASS independent canonical digest')
binary=ROOT/'.build/epb-sidecar-target/release/epb-verify-lab'
def verify(r,expected,scope_override=None):
    args=[str(binary),bytes(s['genesis']).hex(),bytes(s['policy']).hex(),str(s['epoch'])]
    if scope_override:args[1]=scope_override
    result=subprocess.run(args,input=json.dumps(r),text=True,capture_output=True,timeout=20)
    assert result.returncode==expected,(result.returncode,result.stdout,result.stderr)
verify(req,0);print('PASS valid request')
for name,mutate in [
    ('output amount',lambda r:r['context']['outputs'][0].update(amount=2899)),
    ('lock time',lambda r:r['context'].update(lock_time=43)),
    ('other prevout amount',lambda r:r['context']['inputs'][1].update(amount=2001)),
    ('unknown key',lambda r:r.update(unknown=1)),
    ('wrong format',lambda r:r.update(format_version=2)),
    ('missing signature',lambda r:r['signature'].pop('pq')),
]:
    bad=copy.deepcopy(req);mutate(bad);verify(bad,2);print('PASS rejected '+name)
verify(req,2,'ff'*32);print('PASS rejected wrong chain')
print('9/9 vector/CLI checks passed; cryptography is not independently implemented by this script.')
