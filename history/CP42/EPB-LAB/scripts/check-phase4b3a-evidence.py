#!/usr/bin/env python3
"""Check exact public vectors, worker exit protocol, and native result counts."""
import hashlib,json,pathlib,subprocess,sys
root=pathlib.Path(__file__).resolve().parents[1]
ev=root/'evidence/phase4b3a'
worker=root/'.build/phase4b3a/epb-succession-verify-lab'
lines=(ev/'rust-fixture.log').read_text().splitlines()
native=(ev/'native-carrier.log').read_text().splitlines()
checks=[s.removesuffix(' PASS') for s in lines if s.endswith(' PASS')]
cc=[s.removesuffix(' PASS') for s in native if s.endswith(' PASS')]
assert len(checks)==16 and len(set(checks))==16
assert len(cc)==40 and len(set(cc))==40
f={}
for l in lines:
    if l.startswith('FIXTURE '):
        _,name,value=l.split()
        assert name not in f
        f[name]=bytes.fromhex(value)
assert len(f)==13
assert len(f['before'])==len(f['after'])==len(f['large_before'])==400
assert f['request'].endswith(f['action']) and f['large_request'].endswith(f['large_action'])
cases=[]
def verify(name,data,expected,extra=()):
    p=subprocess.run([worker,*extra],input=data,capture_output=True,timeout=6)
    assert (p.returncode,p.stdout,p.stderr)==(expected[0],expected[1],b''),(name,p.returncode,p.stdout,p.stderr)
    cases.append(name);print(name,'PASS')
valid=(0,b'VALID\n');invalid=(2,b'INVALID\n');unavailable=(1,b'UNAVAILABLE\n')
verify('worker_real_action_valid',f['request'],valid)
verify('worker_large_slh_action_valid',f['large_request'],valid)
verify('worker_wrong_expected_state_invalid',f['bad_after_request'],invalid)
bad=bytearray(f['request']);bad[-1]^=1
verify('worker_signature_invalid',bad,invalid)
bad=bytearray(f['request']);bad[len(bad)-len(f['action'])+4]=2
verify('worker_malformed_action_invalid',bad,invalid)
verify('worker_malformed_outer_frame_unavailable',f['request'][:-1],unavailable)
verify('worker_outer_trailing_bytes_unavailable',f['request']+b'\0',unavailable)
bad=bytearray(f['request']);bad[5]^=1
verify('worker_wrong_local_scope_unavailable',bad,unavailable)
verify('worker_oversized_request_unavailable',b'\0'*(5+3*32+4+2*400+4+48*1024+1),unavailable)
verify('worker_arguments_unavailable',f['request'],unavailable,('--unexpected',))
metric=[x.split() for x in native if x.startswith('METRIC ')]
assert len(metric)==1 and metric[0]==['METRIC','state_output_bytes','415','action_outputs_bytes','13016','chunks','7']
result={'status':'PASS','scope':'offline native coinbase carrier and bounded Rust worker IPC; no live node, no real block acceptance, no UTXO spend/maturity','rust_checks':checks,'native_checks':cc,'worker_protocol_checks':cases,'state_payload_bytes':400,'state_output_serialized_bytes':415,'mixed_ml65_ml87_action_bytes':len(f['action']),'mixed_ml_action_output_serialized_bytes':13016,'large_slh_action_bytes':len(f['large_action']),'large_slh_chunks':(len(f['large_action'])+2047)//2048,'max_action_bytes':48*1024,'worker_sha256':hashlib.sha256(worker.read_bytes()).hexdigest(),'private_keys_exported':False}
(ev/'results.json').write_text(json.dumps(result,indent=2)+'\n')
print(f'{len(checks)} Rust + {len(cc)} native + {len(cases)} worker protocol checks PASS')
