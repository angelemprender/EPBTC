// 4B1 offline prototype with genuine Bitcoin types; NOT linked into the node.
// Economic constants ratified by the research project's owner. Destination state
// is currently supplied only by the test harness, never by node config or RPC.
#pragma once
#include <consensus/amount.h>
#include <primitives/transaction.h>
#include <epb/wire.hpp>
#include <optional>
#include <vector>

namespace epb4 {
constexpr int CREATOR_END = 262801;
constexpr int CUSTODIAN_END = 420481;
constexpr int RECOVERY_END = 210000;
constexpr CAmount INITIAL = 10500 * COIN;
constexpr CAmount RECOVERY = 5000000;
static_assert(RECOVERY * RECOVERY_END == INITIAL);

struct Reward {
    CAmount miner{};
    CAmount creator{};
    CAmount custodian{};
    CAmount initial{};
    CAmount Personal() const { return creator + initial; }
    CAmount Issuance() const { return miner + Personal() + custodian; }
};

inline std::optional<Reward> RewardAt(int height) {
    if (height < 0) return std::nullopt;
    if (height == 0) return Reward{};
    const int halvings = height / 210000;
    const CAmount nominal = halvings >= 64 ? 0 : (50 * COIN) >> halvings;
    const CAmount ordinary = nominal - (height <= RECOVERY_END ? RECOVERY : 0);
    const CAmount creator = height < CREATOR_END ? ordinary / 100 : 0;
    const CAmount custodian = height < CUSTODIAN_END ? ordinary / 100 : 0;
    return Reward{ordinary-creator-custodian,creator,custodian,height==1 ? INITIAL : 0};
}

struct Destinations { CScript personal; CScript custodian; };
inline epb3::Bytes Bytes(const CScript& s) { return {s.begin(),s.end()}; }
inline bool ProtectedShape(const CScript& s) {
    return epb3::ProtectedSuite(epb3::Classify(Bytes(s))) != nullptr;
}
// Temporary CP16 lab creation policy for the demonstrator. Final schedule
// and chain-derived destination transition must be designed and ratified.
inline bool ActiveDestinationAllowed(const CScript& s,int height) {
    return ProtectedShape(s) && epb3::CreationAllowed(Bytes(s), static_cast<uint32_t>(height));
}

// Explicit policy allows a separate fixture profile without changing the CP18 default.
using CreationPolicy=bool(*)(const CScript&,int);
inline std::optional<std::vector<CTxOut>> Required(int height,const Destinations& d,CreationPolicy allowed=ActiveDestinationAllowed) {
    const auto r=RewardAt(height);
    if(!r || height==0 || d.personal==d.custodian || !ProtectedShape(d.personal) || !ProtectedShape(d.custodian))return std::nullopt;
    std::vector<CTxOut> out;
    if(r->Personal()>0) {
        if(!allowed(d.personal,height))return std::nullopt;
        out.emplace_back(r->Personal(),d.personal);
    }
    if(r->custodian>0) {
        if(!allowed(d.custodian,height))return std::nullopt;
        out.emplace_back(r->custodian,d.custodian);
    }
    return out;
}

enum class Result { Ok, InvalidContext, NotCoinbase, WrongRequiredOutputs, InvalidTotal };
inline Result Check(const CTransaction& tx,int height,CAmount fees,const Destinations& d,CreationPolicy allowed=ActiveDestinationAllowed) {
    const auto r=RewardAt(height);
    const auto required=Required(height,d,allowed);
    if(!r || !required || !MoneyRange(fees))return Result::InvalidContext;
    if(!tx.IsCoinBase())return Result::NotCoinbase;
    const CAmount issuance=r->Issuance();
    if(!MoneyRange(issuance) || fees>MAX_MONEY-issuance)return Result::InvalidTotal;
    const CAmount budget=issuance+fees;
    CAmount paid=0;
    for(const auto& o:tx.vout) {
        if(!MoneyRange(o.nValue) || o.nValue>budget-paid)return Result::InvalidTotal;
        paid+=o.nValue;
    }
    for(const auto& req:*required) {
        unsigned count=0;
        for(const auto& o:tx.vout) {
            if(o.scriptPubKey!=req.scriptPubKey)continue;
            if(o.nValue!=req.nValue)return Result::WrongRequiredOutputs;
            if(++count>1)return Result::WrongRequiredOutputs;
        }
        if(count!=1)return Result::WrongRequiredOutputs;
    }
    // Bitcoin permits the miner to claim less than the maximum. The compulsory
    // roles, unlike the miner remainder, must be paid exactly once while active.
    // The expired role has no mandatory-output constraint (standard script
    // creation/gate rules still apply in the future real ConnectBlock path).
    return Result::Ok;
}
} // namespace epb4
