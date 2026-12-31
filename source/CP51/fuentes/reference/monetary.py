"""Offline research reference, no network, wallet, signing or consensus integration.
Candidate only. Values are integer Polym. Never use as a production validator.
"""
from dataclasses import dataclass
from pathlib import Path
import json

P = json.loads((Path(__file__).resolve().parents[1] / 'spec' / 'policy-candidate.json').read_text())
A = P['agreed']
C = P['candidate_for_simulation_only']
COIN = A['atomic_units_per_coin']
MAX_SUPPLY = C['maximum_supply_polym']
HALVING = C['halving_interval']
INITIAL = C['nominal_initial_subsidy_polym']
CREATOR_END = C['creator_end_height_exclusive']
CUSTODIAN_END = C['custodian_end_height_exclusive']
RESERVE = C['founder_initial_allocation_polym']
RESERVE_END = C['reserve_recovery_end_height_inclusive']
RECOVERY = C['reserve_recovery_per_block_polym']

@dataclass(frozen=True)
class Reward:
    height: int
    nominal_subsidy: int
    reserve_offset: int
    miner_subsidy: int
    creator_periodic: int
    custodian: int
    creator_initial: int
    fees: int

    @property
    def issuance(self) -> int:
        return self.miner_subsidy + self.creator_periodic + self.custodian + self.creator_initial

    @property
    def miner_total(self) -> int:
        return self.miner_subsidy + self.fees

    @property
    def total_payout(self) -> int:
        return self.issuance + self.fees

def nonnegative_int(name: str, value: int) -> None:
    if type(value) is not int or not 0 <= value <= 2**63-1:
        raise ValueError(f'{name}: expected a nonnegative signed 64-bit integer')

def nominal_subsidy(height: int) -> int:
    nonnegative_int('height', height)
    if height == 0:
        return 0  # model of spendable issuance; no funds from the genesis output
    halvings = height // HALVING
    return INITIAL >> halvings if halvings < INITIAL.bit_length() else 0

def allocate(height: int, fees: int = 0) -> Reward:
    nonnegative_int('height', height)
    nonnegative_int('fees', fees)
    if fees > MAX_SUPPLY or (height == 0 and fees):
        raise ValueError('invalid fees in reference model')
    nominal = nominal_subsidy(height)
    offset = RECOVERY if C['reserve_recovery_start_height'] <= height <= RESERVE_END else 0
    if offset > nominal:
        raise ValueError('candidate reserve schedule exceeds subsidy')
    ordinary = nominal - offset
    creator = ordinary * A['creator_bps'] // 10000 if 0 < height < CREATOR_END else 0
    fund = ordinary * A['custodian_bps'] // 10000 if 0 < height < CUSTODIAN_END else 0
    initial = RESERVE if height == C['founder_initial_allocation_height'] else 0
    return Reward(height, nominal, offset, ordinary - creator - fund, creator, fund, initial, fees)

def nominal_total() -> int:
    # Exactly all spendable scheduled subsidies, excluding genesis height 0.
    return HALVING * sum(INITIAL >> i for i in range(INITIAL.bit_length())) - INITIAL

def candidate_total() -> int:
    return nominal_total() + RESERVE - RECOVERY * RESERVE_END
