#!/usr/bin/env python3
"""Check local evidence: script shape, distinctness, result counts and economics."""
import json
from pathlib import Path
root=Path(__file__).resolve().parents[1]
ev=root/'evidence/phase4b2'
rlog=(ev/'rust-succession.log').read_text().splitlines()
clog=(ev/'cpp-coinbase.log').read_text().splitlines()
rust=[x.removesuffix(' PASS') for x in rlog if x.endswith(' PASS')]
cpp=[x.removesuffix(' PASS') for x in clog if x.endswith(' PASS')]
assert len(rust)==35 and len(set(rust))==35
assert len(cpp)==8 and len(set(cpp))==8 and len(clog)==8
v=[x.split()[1:] for x in rlog if x.startswith('VECTOR ')]
assert len(v)==1 and len(v[0])==3 and len(set(v[0]))==3
assert all(len(bytes.fromhex(x))==35 and bytes.fromhex(x)[:3]==b'\x52\x21\x03' for x in v[0])
e=json.loads((root/'spec/phase4-economic-ratification.json').read_text())
assert e['draft_option_sha256']=='abb6a216f0559c0c67c710f3f90a07fb3da724abbe042fbaab290069aa0173e9'
assert e['economic']['creator_end_height_exclusive']==262801 and e['economic']['custodian_end_height_exclusive']==420481
result={'status':'PASS','scope':'offline synthetic block history, real disposable hybrid signatures and public script commitments; no node integration, no UTXO spend or network tests','rust_state_checks':rust,'cpp_coinbase_checks':cpp,'economic_profile_match':True,'public_scripts_shape_match':True,'private_keys_exported':False}
(ev/'results.json').write_text(json.dumps(result,indent=2)+'\n')
print(f'{len(rust)} Rust checks + {len(cpp)} C++ checks PASS; public script and economic profile cross-check PASS')
