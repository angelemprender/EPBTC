#!/usr/bin/env python3
"""Validate the ratified economic proposal and compare native prototype vs Python offline."""
from pathlib import Path
import json,subprocess,sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'reference'))
from phase4_policy import load_profile,fingerprint,evaluate,aggregate
import monetary
p=load_profile()
r=json.loads((ROOT/'spec/phase4-economic-ratification.json').read_text())
assert r['network_activation'] is False and r['genesis'] is None
assert r['draft_option_sha256']==fingerprint(p,'B')
e=r['economic'];o=next(x for x in p['proposal']['options'] if x['id']=='B')
assert (e['creator_end_height_exclusive'],e['custodian_end_height_exclusive'])==(o['creator_stop_exclusive'],o['custodian_stop_exclusive'])
assert e['creator_initial_allocation_polym']==p['proposal']['initial_allocation_polym']
assert e['reserve_recovery_per_block_polym']*e['reserve_recovery_end_height_inclusive']==e['creator_initial_allocation_polym']
assert r['role_01']['public_spending_script'] is r['role_02']['public_spending_script'] is None
print('ratification_matches_exact_cp17_option_B PASS')
binary=ROOT/'.build/phase4b1/coinbase-contract'
proc=subprocess.run([str(binary)],check=True,capture_output=True,text=True)
lines=proc.stdout.splitlines()
assert len(lines)==22 and all(x.endswith(' PASS') for x in lines)
print(proc.stdout,end='')
heights=sorted({0,1,2,139,140,269,270,210000-1,210000,210001,262800,262801,420000,420480,420481,*[210000*i for i in range(1,34)],2**31-1})
outs=subprocess.run([str(binary),'--amounts'],input=''.join(f'{h}\n' for h in heights),check=True,capture_output=True,text=True).stdout.splitlines()
assert len(outs)==len(heights)
for h,row in zip(heights,outs):
    x=evaluate(p,'B',h)
    assert tuple(map(int,row.split()))==(h,x.miner_subsidy,x.creator_periodic,x.custodian,x.creator_initial,x.personal,x.issuance)
totals=aggregate(p,'B')['polym'];assert totals['issuance']==monetary.nominal_total()
report={'status':'PASS','scope':'offline Bitcoin types, not connected to ConnectBlock/miner, no custody or keys','native_transaction_checks':len(lines),'native_vs_python_vectors':len(heights),'ratification_profile_match':True,'totals_polym':totals}
(ROOT/'evidence/phase4b1/contract-results.json').write_text(json.dumps(report,indent=2)+'\n')
print(f'differential {len(heights)} boundary vectors PASS')
print(json.dumps(report))
