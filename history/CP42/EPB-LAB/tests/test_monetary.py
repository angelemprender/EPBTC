import random
import unittest
from reference.monetary import (allocate, nominal_subsidy, nominal_total, candidate_total,
                                 COIN, HALVING, MAX_SUPPLY, RESERVE, RECOVERY,
                                 RESERVE_END, CREATOR_END, CUSTODIAN_END)

class MonetaryCandidateTests(unittest.TestCase):
    def test_atomic_unit(self): self.assertEqual(COIN, 100_000_000)
    def test_genesis_excluded(self): self.assertEqual(allocate(0).issuance, 0)
    def test_initial_single_allocation(self):
        self.assertEqual(allocate(1).creator_initial, RESERVE)
        for h in (0, 2, 100, CREATOR_END, CUSTODIAN_END): self.assertEqual(allocate(h).creator_initial, 0)
    def test_initial_exact(self): self.assertEqual(RESERVE, 10_500 * COIN)
    def test_recovery_exact(self): self.assertEqual(RECOVERY * RESERVE_END, RESERVE)
    def test_recovery_window(self):
        self.assertEqual(allocate(1).reserve_offset, RECOVERY)
        self.assertEqual(allocate(RESERVE_END).reserve_offset, RECOVERY)
        self.assertEqual(allocate(RESERVE_END+1).reserve_offset, 0)
    def test_halvings(self):
        self.assertEqual(nominal_subsidy(1), 50 * COIN)
        self.assertEqual(nominal_subsidy(HALVING-1), 50*COIN)
        self.assertEqual(nominal_subsidy(HALVING), 25*COIN)
        self.assertEqual(nominal_subsidy(2*HALVING), 1250000000)
    def test_creator_expiry(self):
        self.assertGreater(allocate(CREATOR_END-1).creator_periodic, 0)
        self.assertEqual(allocate(CREATOR_END).creator_periodic, 0)
    def test_custodian_expiry(self):
        self.assertGreater(allocate(CUSTODIAN_END-1).custodian, 0)
        self.assertEqual(allocate(CUSTODIAN_END).custodian, 0)
    def test_all_fees_to_miner(self):
        r = allocate(1, 1234567)
        self.assertEqual(r.miner_total-r.miner_subsidy, 1234567)
        self.assertEqual(r.total_payout-r.issuance, 1234567)
    def test_no_discretionary_allocations_after_sunsets(self):
        r = allocate(CUSTODIAN_END, 9)
        self.assertEqual(r.miner_subsidy, r.nominal_subsidy)
        self.assertEqual((r.creator_periodic, r.custodian, r.creator_initial), (0,0,0))
    def test_no_overissuance_over_entire_schedule(self):
        self.assertEqual(candidate_total(), nominal_total())
        self.assertLess(candidate_total(), MAX_SUPPLY)
    def test_first_block_explicit_advance(self):
        r=allocate(1)
        self.assertEqual(r.issuance, r.nominal_subsidy - RECOVERY + RESERVE)
    def test_percentages_round_down(self):
        for h in (1, 100, RESERVE_END, RESERVE_END+1, CREATOR_END-1):
            r=allocate(h); ordinary=r.nominal_subsidy-r.reserve_offset
            self.assertEqual(r.creator_periodic, ordinary//100)
            self.assertEqual(r.custodian, ordinary//100)
    def test_integer_bounds(self):
        for h in (-1, 0.1, True, '1', 2**63):
            with self.assertRaises(ValueError): allocate(h)
        for f in (-1, 1.5, MAX_SUPPLY+1):
            with self.assertRaises(ValueError): allocate(1,f)
        with self.assertRaises(ValueError): allocate(0,1)
    def test_conservation_sampled(self):
        rng=random.Random(442)
        for _ in range(20000):
            h=rng.randrange(1,8000000); fees=rng.randrange(1000000)
            r=allocate(h,fees)
            self.assertEqual(r.issuance, r.nominal_subsidy-r.reserve_offset+r.creator_initial)
            self.assertEqual(r.total_payout,r.miner_total+r.creator_periodic+r.custodian+r.creator_initial)
            self.assertGreaterEqual(min(r.miner_subsidy,r.creator_periodic,r.custodian),0)
    def test_zero_subsidy_fees_unchanged(self):
        r=allocate(10_000_000,3)
        self.assertEqual(r.issuance,0)
        self.assertEqual(r.miner_total,3)

if __name__ == '__main__': unittest.main()
