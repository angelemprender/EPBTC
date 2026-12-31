"""Aggregate monetary-policy candidate over constant subsidy intervals, offline."""
from decimal import Decimal
import json
from monetary import (C, COIN, HALVING, INITIAL, CREATOR_END, CUSTODIAN_END,
                      RESERVE, RESERVE_END, allocate, nominal_total, candidate_total)


def totals():
    cuts = sorted({1, C['founder_initial_allocation_height'],
                   C['founder_initial_allocation_height'] + 1,
                   C['reserve_recovery_start_height'], RESERVE_END + 1,
                   CREATOR_END, CUSTODIAN_END,
                   *[HALVING * i for i in range(1, INITIAL.bit_length() + 1)]})
    fields = ['nominal_subsidy', 'reserve_offset', 'miner_subsidy',
              'creator_periodic', 'custodian', 'creator_initial']
    sums = dict.fromkeys(fields, 0)
    for lo, hi in zip(cuts, cuts[1:]):
        reward = allocate(lo)
        for key in fields:
            sums[key] += getattr(reward, key) * (hi - lo)
    total = sum(sums[key] for key in ('miner_subsidy', 'creator_periodic',
                                      'custodian', 'creator_initial'))
    assert total == nominal_total() == candidate_total()
    assert sums['reserve_offset'] == sums['creator_initial'] == RESERVE
    combined = sums['creator_periodic'] + sums['creator_initial']
    return {'status': 'simulation only; assumes every scheduled subsidy is fully claimed, excludes transaction fees and unspendable genesis reward',
            'units': 'Polym, and EPBTC display as decimal strings',
            'total_polym': total, 'totals_polym': sums,
            'totals_epbtc': {key: str(Decimal(value) / COIN) for key, value in sums.items()},
            'creator_combined_polym': combined,
            'creator_combined_epbtc': str(Decimal(combined) / COIN)}


if __name__ == '__main__':
    print(json.dumps(totals(), indent=2))
