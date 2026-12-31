"""New phase 4A checks; symbolic roles, option boundaries and draft gate only."""
import copy
import json
from pathlib import Path
import tempfile
import unittest
from reference import phase4_policy as p
from reference import monetary as m

class Phase4DraftTests(unittest.TestCase):
    def setUp(self):self.profile=p.load_profile()
    def test_only_two_symbolic_roles_no_keys(self):
        for option in ('A','B'):
            x=p.evaluate(self.profile,option,1,777)
            roles=x.logical_outputs()
            self.assertEqual([r['role_id'] for r in roles],['01','02','miner'])
            self.assertEqual(roles[0]['amount_polym'],x.creator_initial+x.creator_periodic)
            self.assertEqual(roles[1]['amount_polym'],x.custodian)
            self.assertEqual(roles[2]['amount_polym'],x.miner_subsidy+777)
        self.assertTrue(all(x['spending_script'] is None for x in self.profile['roles']))
    def test_no_role_duplicates_or_third_assignment(self):
        bad=copy.deepcopy(self.profile);bad['roles'].append(copy.deepcopy(bad['roles'][0]))
        with self.assertRaises(ValueError):p.validate(bad)
        bad=copy.deepcopy(self.profile);bad['roles'][1]['id']='01'
        with self.assertRaises(ValueError):p.validate(bad)
    def test_role_zero_outputs_omitted(self):
        self.assertEqual(p.evaluate(self.profile,'A',0).logical_outputs(),[])
        for opt in ('A','B'):
            o=p.get_option(self.profile,opt)
            self.assertEqual([r['role_id'] for r in p.evaluate(self.profile,opt,o['creator_stop_exclusive']).logical_outputs()],['02','miner'])
            self.assertEqual([r['role_id'] for r in p.evaluate(self.profile,opt,o['custodian_stop_exclusive']).logical_outputs()],['miner'])
            self.assertEqual(p.evaluate(self.profile,opt,10_000_000,1).logical_outputs(),[{'role_id':'miner','amount_polym':1}])
    def test_cp16_option_compatibility_on_affected_layout_boundaries(self):
        for h in (0,1,2,209999,210000,210001,262799,262800,419999,420000):
            old=m.allocate(h);new=p.evaluate(self.profile,'A',h)
            self.assertEqual((new.personal,new.custodian,new.miner_subsidy,new.issuance),(old.creator_initial+old.creator_periodic,old.custodian,old.miner_subsidy,old.issuance))
    def test_full_365_day_target_terms_option_b(self):
        o=p.get_option(self.profile,'B')
        self.assertEqual(o['creator_stop_exclusive']-1,5*365*144)
        self.assertEqual(o['custodian_stop_exclusive']-1,8*365*144)
        for k in ('creator','custodian'):
            h=o[k+'_stop_exclusive']
            attr='creator_periodic' if k=='creator' else 'custodian'
            self.assertGreater(getattr(p.evaluate(self.profile,'B',h-1),attr),0)
            self.assertEqual(getattr(p.evaluate(self.profile,'B',h),attr),0)
    def test_different_duration_same_total_and_exact_delta(self):
        a=p.aggregate(self.profile,'A')['polym'];b=p.aggregate(self.profile,'B')['polym']
        self.assertEqual(a['issuance'],b['issuance'])
        self.assertEqual(a['creator_initial'],b['creator_initial'])
        self.assertEqual(b['personal']-a['personal'],25_000_000)
        self.assertEqual(b['custodian']-a['custodian'],481*(m.nominal_subsidy(420000)//100))
        self.assertEqual(a['miner_subsidy']-b['miner_subsidy'],b['personal']-a['personal']+b['custodian']-a['custodian'])
    def test_no_automatic_ratification_genesis_or_scripts(self):
        for field,value in (('network_activation',True),('genesis','fake'),('network_identifiers',{}),('consensus_suite_schedule',[]),('ratification','fake'),('status','approved')):
            z=copy.deepcopy(self.profile);z[field]=value
            with self.subTest(field=field),self.assertRaises(ValueError):p.validate(z)
        z=copy.deepcopy(self.profile);z['proposal']['selected_option']='A'
        with self.assertRaises(ValueError):p.validate(z)
        z=copy.deepcopy(self.profile);z['roles'][0]['spending_script']='51'
        with self.assertRaises(ValueError):p.validate(z)
    def test_no_privileged_role_changes(self):
        for k in ('extension_of_duration','percentage_changes','privileged_consensus_authority'):
            z=copy.deepcopy(self.profile);z['role_transition'][k]=True
            with self.subTest(k=k),self.assertRaises(ValueError):p.validate(z)
        for k in ('future_custodian_flows_only','already_paid_outputs_unchanged'):
            z=copy.deepcopy(self.profile);z['role_transition'][k]=False
            with self.subTest(k=k),self.assertRaises(ValueError):p.validate(z)
    def test_parameter_types_and_inexact_recovery_rejected(self):
        for value in (True,0,-1,1.0,1):
            z=copy.deepcopy(self.profile);z['proposal']['initial_allocation_polym']=value
            with self.subTest(value=value),self.assertRaises(ValueError):p.validate(z)
        z=copy.deepcopy(self.profile);z['fixed_reference']['creator_bps']=200
        with self.assertRaises(ValueError):p.validate(z)
        z=copy.deepcopy(self.profile);z['proposal']['options'][0]['creator_stop_exclusive']=True
        with self.assertRaises(ValueError):p.validate(z)
    def test_fingerprint_stable_and_option_sensitive(self):
        self.assertEqual(p.fingerprint(self.profile,'A'),p.fingerprint(json.loads(json.dumps(self.profile,sort_keys=True)),'A'))
        self.assertNotEqual(p.fingerprint(self.profile,'A'),p.fingerprint(self.profile,'B'))
        other=copy.deepcopy(self.profile);other['proposal']['options'][0]['custodian_stop_exclusive']+=1
        self.assertNotEqual(p.fingerprint(self.profile,'A'),p.fingerprint(other,'A'))
    def test_duplicate_key_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'bad.json';path.write_text('{"schema":"x","schema":"y"}')
            with self.assertRaises(ValueError):p.load_profile(path)
if __name__=='__main__':unittest.main(verbosity=2)
