"""Offline Phase 4A draft evaluator. No keys, scripts, chain activation or actual consensus.

Sample roles 01 and 02 are numerical identifiers, not addresses or spendable outputs.
The CP16 consensus and reference model are not modified. This module is independent
of any node configuration. Only draft profiles are accepted.
"""
from __future__ import annotations
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
import hashlib
import json
try:
    from .monetary import C, A, nominal_subsidy, nominal_total
except ImportError:
    from monetary import C, A, nominal_subsidy, nominal_total

ROOT=Path(__file__).resolve().parents[1]
DEFAULT=ROOT/'spec/phase4-profile-draft.json'
DOMAIN=b'EPB/phase4a/economic-draft/v1\x00'
FIXED={
    'atomic_units_per_coin':A['atomic_units_per_coin'],
    'target_block_seconds':C['target_block_seconds'],
    'halving_interval':C['halving_interval'],
    'initial_subsidy_polym':C['nominal_initial_subsidy_polym'],
    'nominal_ceiling_polym':C['maximum_supply_polym'],
    'creator_bps':A['creator_bps'],
    'custodian_bps':A['custodian_bps'],
    'allocation_height':1,'recovery_first_height':1,'all_fees_to_miner':True,
}
MANDATORY={'schema','status','source_checkpoint','network_activation','genesis','network_identifiers','consensus_suite_schedule','ratification','roles','fixed_reference','proposal','role_transition'}
ROLES=[
    {'id':'01','initial_allocation':True,'periodic_creator':True,'custodian':False,'spending_script':None},
    {'id':'02','initial_allocation':False,'periodic_creator':False,'custodian':True,'spending_script':None},
]
TRANSITION={
    'future_custodian_flows_only':True,'already_paid_outputs_unchanged':True,
    'extension_of_duration':False,'percentage_changes':False,'privileged_consensus_authority':False,
    'authorization_mechanism':None,
}
MAX_HEIGHT=2**31-1

def need(ok, why):
    if not ok:raise ValueError(why)

def integer(x, minimum, maximum, name):
    need(type(x) is int and minimum<=x<=maximum,f'{name}: not an integer within bounds')
    return x

def canonical(x):
    return json.dumps(x,separators=(',',':'),sort_keys=True,ensure_ascii=True,allow_nan=False).encode('ascii')

def exact(x,y):
    # Python bool == 1, so compare canonical types/values instead.
    return canonical(x)==canonical(y)

def no_duplicate_keys(items):
    result={}
    for k,v in items:
        need(k not in result,f'duplicate key: {k}')
        result[k]=v
    return result

def load_profile(path=DEFAULT):
    p=json.loads(Path(path).read_text(),object_pairs_hook=no_duplicate_keys)
    validate(p)
    return p

def validate(p):
    need(type(p) is dict and set(p)==MANDATORY,'unexpected profile fields')
    need(p['schema']=='epb-phase4a-economic-draft-v1' and p['status']=='draft-not-ratified-offline-only','not an offline draft')
    need(type(p['source_checkpoint']) is int and p['source_checkpoint']==16,'base checkpoint mismatch')
    need(p['network_activation'] is False and all(p[k] is None for k in ('genesis','network_identifiers','consensus_suite_schedule','ratification')),'network/ratification must remain unset')
    need(exact(p['roles'],ROLES),'exactly two symbolic roles; no scripts or reassignment in the draft')
    need(exact(p['fixed_reference'],FIXED),'fixed CP16 reference economics changed')
    need(exact(p['role_transition'],TRANSITION),'role-transition constraints changed')
    prop=p['proposal']
    need(type(prop) is dict and set(prop)=={'initial_allocation_polym','recovery_last_height_inclusive','selected_option','options'},'bad proposal fields')
    reserve=integer(prop['initial_allocation_polym'],1,FIXED['nominal_ceiling_polym'],'initial allocation')
    end=integer(prop['recovery_last_height_inclusive'],1,MAX_HEIGHT,'recovery end')
    need(reserve%end==0,'recovery must compensate reserve exactly in Polym')
    offset=reserve//end
    need(offset<=nominal_subsidy(end),'reserve offset exceeds subsidy')
    need(prop['selected_option'] is None,'user has not ratified the option in this offline artifact')
    opts=prop['options']
    need(type(opts) is list and len(opts)==2,'exactly two draft alternatives')
    seen=set()
    for o in opts:
        need(type(o) is dict and set(o)=={'id','creator_stop_exclusive','custodian_stop_exclusive'},'bad option fields')
        need(type(o['id']) is str and o['id'] in ('A','B') and o['id'] not in seen,'duplicate/unknown option')
        seen.add(o['id'])
        creator=integer(o['creator_stop_exclusive'],2,MAX_HEIGHT,'creator stop')
        custodian=integer(o['custodian_stop_exclusive'],2,MAX_HEIGHT,'custodian stop')
        need(creator<=custodian,'creator term exceeds custodial term')
    need(seen=={'A','B'},'missing alternatives')
    return p

def get_option(p,key):
    validate(p)
    need(key in ('A','B'),'unknown option')
    return next(x for x in p['proposal']['options'] if x['id']==key)

@dataclass(frozen=True)
class Payout:
    height:int
    nominal:int
    reserve_offset:int
    creator_periodic:int
    creator_initial:int
    custodian:int
    miner_subsidy:int
    fees:int

    @property
    def personal(self):return self.creator_periodic+self.creator_initial
    @property
    def miner_total(self):return self.miner_subsidy+self.fees
    @property
    def issuance(self):return self.personal+self.custodian+self.miner_subsidy

    def logical_outputs(self):
        # No physical scripts; omit zero amounts.
        out=[]
        if self.personal:out.append({'role_id':'01','amount_polym':self.personal})
        if self.custodian:out.append({'role_id':'02','amount_polym':self.custodian})
        if self.miner_total:out.append({'role_id':'miner','amount_polym':self.miner_total})
        return out

def evaluate(profile,key,height,fees=0):
    o=get_option(profile,key);p=profile['proposal']
    integer(height,0,MAX_HEIGHT,'height')
    integer(fees,0,FIXED['nominal_ceiling_polym'],'fees')
    need(height!=0 or fees==0,'genesis cannot have fees')
    nominal=nominal_subsidy(height)
    reserve=p['initial_allocation_polym'];end=p['recovery_last_height_inclusive']
    offset=reserve//end if 1<=height<=end else 0
    ordinary=nominal-offset
    c=(ordinary*FIXED['creator_bps'])//10000 if 1<=height<o['creator_stop_exclusive'] else 0
    u=(ordinary*FIXED['custodian_bps'])//10000 if 1<=height<o['custodian_stop_exclusive'] else 0
    r=Payout(height,nominal,offset,c,reserve if height==1 else 0,u,ordinary-c-u,fees)
    need(min(r.miner_subsidy,r.personal,r.custodian)>=0,'negative payout')
    need(r.issuance==nominal-offset+r.creator_initial,'issuance accounting mismatch')
    need(sum(v['amount_polym'] for v in r.logical_outputs())==r.issuance+fees,'role payout accounting mismatch')
    return r

def epbtc(polym):return str(Decimal(polym)/FIXED['atomic_units_per_coin'])

def aggregate(profile,key):
    o=get_option(profile,key);p=profile['proposal']
    end=p['recovery_last_height_inclusive']
    limit=FIXED['halving_interval']*FIXED['initial_subsidy_polym'].bit_length()
    cuts=sorted({1,2,end+1,o['creator_stop_exclusive'],o['custodian_stop_exclusive'],*[FIXED['halving_interval']*i for i in range(1,FIXED['initial_subsidy_polym'].bit_length()+1)]})
    fields=('nominal','reserve_offset','creator_periodic','creator_initial','personal','custodian','miner_subsidy','issuance')
    totals=dict.fromkeys(fields,0)
    for lo,hi in zip(cuts,cuts[1:]):
        r=evaluate(profile,key,lo)
        for f in fields:totals[f]+=getattr(r,f)*(hi-lo)
    need(limit in cuts and nominal_subsidy(max(cuts))==0,'schedule did not close')
    need(totals['reserve_offset']==totals['creator_initial']==p['initial_allocation_polym'],'advance not fully recovered')
    need(totals['issuance']==totals['nominal']==nominal_total()<=FIXED['nominal_ceiling_polym'],'whole schedule exceeds or changes base issuance')
    need(totals['personal']+totals['custodian']+totals['miner_subsidy']==totals['issuance'],'role total mismatch')
    return {'polym':totals,'epbtc':{k:epbtc(v) for k,v in totals.items()}}

def fingerprint(p,key):
    o=get_option(p,key)
    # No signatures, no actual chain ID; this identifies a decision proposal only.
    return hashlib.sha256(DOMAIN+canonical({'draft':p,'option':o})).hexdigest()

def analyze(p):
    validate(p)
    results={}
    for opt in p['proposal']['options']:
        k=opt['id'];end=p['proposal']['recovery_last_height_inclusive']
        boundaries=sorted({0,1,2,end-1,end,end+1,opt['creator_stop_exclusive']-1,opt['creator_stop_exclusive'],opt['custodian_stop_exclusive']-1,opt['custodian_stop_exclusive'],FIXED['halving_interval']-1,FIXED['halving_interval'],2*FIXED['halving_interval'],FIXED['halving_interval']*FIXED['initial_subsidy_polym'].bit_length()})
        vectors=[]
        for h in boundaries:
            r=evaluate(p,k,h)
            vectors.append({'height':h,'issuance_polym':r.issuance,'personal_polym':r.personal,'creator_periodic_polym':r.creator_periodic,
                'creator_initial_polym':r.creator_initial,'custodian_polym':r.custodian,'miner_subsidy_polym':r.miner_subsidy,
                'reserve_offset_polym':r.reserve_offset,'logical_outputs':r.logical_outputs()})
        count_c=opt['creator_stop_exclusive']-1;count_u=opt['custodian_stop_exclusive']-1
        results[k]={'fingerprint_sha256':fingerprint(p,k),
            'creator_reward_blocks':count_c,'custodian_reward_blocks':count_u,
            'creator_target_days':str(Decimal(count_c*600)/86400),'custodian_target_days':str(Decimal(count_u*600)/86400),
            'all_scheduled_subsidies_claimed':aggregate(p,k),'boundary_vectors':vectors}
    return {'status':'offline economic candidate, not ratified, no keys/scripts, no real value', 'network_activation':False, 'options':results}

if __name__=='__main__':
    print(json.dumps(analyze(load_profile()),indent=2))
