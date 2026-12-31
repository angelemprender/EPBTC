// EPB research candidate, not production economics. MIT, compatible with Bitcoin Core.
#ifndef BITCOIN_EPB_LAB_REWARDS_H
#define BITCOIN_EPB_LAB_REWARDS_H
#include <consensus/amount.h>
#include <primitives/transaction.h>
#include <script/script.h>
#include <array>
#include <vector>
namespace epb {
struct LabReward {
    CAmount miner;
    CAmount creator;
    CAmount custodian;
    CAmount initial;
    constexpr CAmount Total() const { return miner + creator + custodian + initial; }
};
// Candidate schedule: the initial allocation is offset against the first 210000 subsidies.
constexpr LabReward Rewards(int height) {
    if (height <= 0) return {};
    const int halvings = height / 210000;
    const CAmount nominal = halvings >= 64 ? 0 : (50 * COIN) >> halvings;
    const CAmount ordinary = nominal - (height <= 210000 ? 5000000 : 0);
    const CAmount creator = height < 262800 ? ordinary / 100 : 0;
    const CAmount custodian = height < 420000 ? ordinary / 100 : 0;
    return {ordinary - creator - custodian, creator, custodian, height == 1 ? 10500 * COIN : 0};
}
// These scripts are intentionally PUBLIC, anyone-can-spend placeholders, only for lab testing.
// They must never be used on a chain with monetary value. Not a custody/succession implementation.
inline CScript LabRoleScript(unsigned char tag) {
    return CScript() << std::vector<unsigned char>{'E','P','B','L','A','B',tag} << OP_DROP << OP_TRUE;
}
inline std::array<CAmount,3> RoleAmounts(int height) {
    const auto reward = Rewards(height);
    return {reward.creator, reward.custodian, reward.initial};
}
inline std::vector<CTxOut> RequiredOutputs(int height) {
    std::vector<CTxOut> outputs;
    const auto amounts = RoleAmounts(height);
    for (unsigned i = 0; i < amounts.size(); ++i) {
        if (amounts[i] > 0) outputs.emplace_back(amounts[i], LabRoleScript(static_cast<unsigned char>(i+1)));
    }
    return outputs;
}
inline bool CheckRequiredOutputs(const CTransaction& coinbase, int height) {
    const auto amounts = RoleAmounts(height);
    for (unsigned i = 0; i < amounts.size(); ++i) {
        const auto script = LabRoleScript(static_cast<unsigned char>(i+1));
        unsigned count = 0;
        for (const auto& out : coinbase.vout) {
            if (out.scriptPubKey != script) continue;
            if (out.nValue != amounts[i] || amounts[i] == 0) return false;
            ++count;
        }
        if (count != (amounts[i] > 0 ? 1U : 0U)) return false;
    }
    return true;
}
static_assert(Rewards(1).Total() == 1054995000000LL);
static_assert(Rewards(262800).creator == 0);
static_assert(Rewards(420000).custodian == 0);
} // namespace epb
#endif
