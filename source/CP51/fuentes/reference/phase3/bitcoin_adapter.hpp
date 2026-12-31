// Phase-3A adapter using actual Bitcoin Core types; NOT wired into consensus.
// The lookup must be supplied by the validating Chainstate, never by the peer.
#pragma once
#include "wire.hpp"
#include <coins.h>
#include <primitives/transaction.h>
#include <bit>
#include <cstddef>
#include <stdexcept>
#include <utility>
namespace epb3 {
inline Bytes ScriptBytes(const CScript& script) { return {script.begin(),script.end()}; }
inline Hash DisplayOrder(const Txid& id) {
    Hash h{};
    for(size_t k=0;k<h.size();++k) h[k]=std::to_integer<uint8_t>(id.begin()[h.size()-1-k]);
    return h;
}
template<class Lookup>
Request BuildRequest(const Hash& genesis,uint32_t height,const CTransaction& tx,uint32_t selected,Lookup&& lookup) {
    if(tx.IsCoinBase() || tx.vin.empty() || tx.vout.empty() || selected>=tx.vin.size() ||
        tx.vin.size()>MAX_ITEMS || tx.vout.size()>MAX_ITEMS) throw std::invalid_argument("tx shape");
    Request r{};
    r.genesis=genesis;r.height=height;r.version=std::bit_cast<int32_t>(tx.version);r.locktime=tx.nLockTime;r.selected=selected;
    r.inputs.reserve(tx.vin.size());r.outputs.reserve(tx.vout.size());
    for(const CTxIn& i:tx.vin){
        const Coin& c=lookup(i.prevout);
        if(c.IsSpent()) throw std::invalid_argument("missing or spent prevout");
        if(c.nHeight>height) throw std::invalid_argument("prevout height");
        auto script=ScriptBytes(c.out.scriptPubKey);
        if(!CreationAllowed(script,c.nHeight)) throw std::invalid_argument("prevout suite");
        r.inputs.push_back({DisplayOrder(i.prevout.hash),i.prevout.n,i.nSequence,c.out.nValue,c.nHeight,std::move(script)});
    }
    for(const CTxOut& o:tx.vout){
        auto script=ScriptBytes(o.scriptPubKey);
        if(!CreationAllowed(script,height)) throw std::invalid_argument("output suite");
        r.outputs.push_back({o.nValue,std::move(script)});
    }
    const auto suite=Classify(r.inputs[selected].script);
    if(suite!=Program::Ml && suite!=Program::Slh) throw std::invalid_argument("selected program");
    const auto& in=tx.vin[selected];
    if(!in.scriptSig.empty() || in.scriptWitness.stack.size()!=4) throw std::invalid_argument("witness shape");
    const auto& w=in.scriptWitness.stack;
    const size_t pk=suite==Program::Ml?1952:32, sig=suite==Program::Ml?3309:17088;
    if(w[0].size()!=32 || w[1].size()!=pk || w[2].size()!=64 || w[3].size()!=sig) throw std::invalid_argument("witness sizes");
    for(size_t k=0;k<4;++k)r.witness[k]=w[k];
    return r;
}
}
