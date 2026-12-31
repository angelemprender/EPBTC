// Adapter using actual Bitcoin Core types and validated UTXO view.
// The lookup must be supplied by the validating Chainstate, never by the peer.
#pragma once
#include "wire.hpp"
#include <coins.h>
#include <primitives/transaction.h>
#include <bit>
#include <cstddef>
#include <stdexcept>
#include <optional>
#include <utility>
namespace epb3 {
inline Bytes ScriptBytes(const CScript& script) { return {script.begin(),script.end()}; }
inline Hash DisplayOrder(const Txid& id) {
    Hash h{};
    for(size_t k=0;k<h.size();++k) h[k]=std::to_integer<uint8_t>(id.begin()[h.size()-1-k]);
    return h;
}
template<class Lookup>
Request BuildRequest(const Hash& genesis,uint32_t height,const CTransaction& tx,uint32_t selected,Lookup&& lookup,
                     std::optional<uint32_t> mempool_height_marker=std::nullopt) {
    if(tx.IsCoinBase() || tx.vin.empty() || tx.vout.empty() || selected>=tx.vin.size() ||
        tx.vin.size()>MAX_ITEMS || tx.vout.size()>MAX_ITEMS) throw std::invalid_argument("tx shape");
    Request r{};
    r.genesis=genesis;r.height=height;r.version=std::bit_cast<int32_t>(tx.version);r.locktime=tx.nLockTime;r.selected=selected;
    r.inputs.reserve(tx.vin.size());r.outputs.reserve(tx.vout.size());
    for(const CTxIn& i:tx.vin){
        const Coin& c=lookup(i.prevout);
        if(c.IsSpent()) throw std::invalid_argument("missing or spent prevout");
        // Only the relay path may normalize Bitcoin's exact mempool sentinel
        // to the next-block candidate height. Block validation never passes it.
        uint32_t created=c.nHeight;
        if(mempool_height_marker && created==*mempool_height_marker)created=height;
        if(created>height) throw std::invalid_argument("prevout height");
        auto script=ScriptBytes(c.out.scriptPubKey);
        if(!CreationAllowed(script,created)) throw std::invalid_argument("prevout suite");
        r.inputs.push_back({DisplayOrder(i.prevout.hash),i.prevout.n,i.nSequence,c.out.nValue,created,std::move(script)});
    }
    for(const CTxOut& o:tx.vout){
        auto script=ScriptBytes(o.scriptPubKey);
        if(!CreationAllowed(script,height)) throw std::invalid_argument("output suite");
        r.outputs.push_back({o.nValue,std::move(script)});
    }
    const auto* suite=ProtectedSuite(Classify(r.inputs[selected].script));
    if(!suite) throw std::invalid_argument("selected program");
    const auto& in=tx.vin[selected];
    if(!in.scriptSig.empty() || in.scriptWitness.stack.size()!=4) throw std::invalid_argument("witness shape");
    const auto& w=in.scriptWitness.stack;
    const size_t pk=suite->pk, sig=suite->sig;
    if(w[0].size()!=32 || w[1].size()!=pk || w[2].size()!=64 || w[3].size()!=sig) throw std::invalid_argument("witness sizes");
    for(size_t k=0;k<4;++k)r.witness[k]=w[k];
    return r;
}
}
