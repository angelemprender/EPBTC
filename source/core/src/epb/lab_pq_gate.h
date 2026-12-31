// EPB phase 3B4 private laboratory ONLY. MIT-compatible native gate.
// No public network or production funds; phase 3B2 adds lab relay policy.
#ifndef BITCOIN_EPB_LAB_PQ_GATE_H
#define BITCOIN_EPB_LAB_PQ_GATE_H
#include <epb/bitcoin_adapter.hpp>
#include <crypto/sha256.h>
#include <coins.h>
#include <primitives/transaction.h>
#include <filesystem>
#include <fstream>
#include <string>
#include <array>
#include <algorithm>
#include <system_error>
#ifdef __linux__
#include <epb/worker_linux.hpp>
#include <sys/stat.h>
#endif
namespace epb3 {
constexpr unsigned MAX_PQ_INPUTS_PER_TX=16, MAX_PQ_INPUTS_PER_BLOCK=64;
static_assert(MAX_PQ_INPUTS_PER_TX==MAX_BATCH_ITEMS);
enum class Gate { Valid, Creation, Authorization, Limit, Unavailable };
inline bool Reserved(const CScript& s) {
    return Classify(ScriptBytes(s))!=Program::Unreserved;
}
inline bool TouchesReserved(const CTransaction& tx,const CCoinsViewCache& view) {
    for(const auto& o:tx.vout)if(Reserved(o.scriptPubKey))return true;
    if(!tx.IsCoinBase())for(const auto& i:tx.vin)if(Reserved(view.AccessCoin(i.prevout).out.scriptPubKey))return true;
    return false;
}
inline const char* Reason(Gate g) {
    switch(g){
        case Gate::Creation:return "bad-epb-pq-creation";
        case Gate::Authorization:return "bad-epb-pq-authorization";
        case Gate::Limit:return "bad-epb-pq-limit";
        case Gate::Unavailable:return "epb-pq-verifier-unavailable";
        default:return "";
    }
}
// Relay predicts confirmation at the next block for the exact Bitcoin
// mempool-height sentinel, as Bitcoin already does for sequence locks.
// The height is policy context, not a signed fact. Consensus uses actual heights.
inline Gate MempoolShape(const CTransaction& tx,const CCoinsViewCache& view,uint32_t height,uint32_t mempool_marker) {
    for(const auto& o:tx.vout)if(!CreationAllowed(ScriptBytes(o.scriptPubKey),height))return Gate::Creation;
    unsigned protected_inputs=0;
    for(const auto& i:tx.vin){
        const Coin& c=view.AccessCoin(i.prevout);
        if(c.IsSpent())return Gate::Unavailable;
        auto p=Classify(ScriptBytes(c.out.scriptPubKey));
        if(p==Program::ReservedInvalid)return Gate::Authorization;
        uint32_t created=c.nHeight==mempool_marker ? height : c.nHeight;
        if(created>height)return Gate::Unavailable;
        if(!CreationAllowed(ScriptBytes(c.out.scriptPubKey),created))return Gate::Creation;
        if(p!=Program::Unreserved && ++protected_inputs>MAX_PQ_INPUTS_PER_TX)return Gate::Limit;
    }
    return Gate::Valid;
}
inline bool OutputsAllowed(const CTransaction& tx,uint32_t height) {
    for(const auto& o:tx.vout)if(!CreationAllowed(ScriptBytes(o.scriptPubKey),height))return false;
    return true;
}
inline std::optional<unsigned> CountProtectedInputs(const CTransaction& tx,const CCoinsView& view) {
    unsigned count=0;
    for(const auto& i:tx.vin){
        const auto c=view.GetCoin(i.prevout);
        if(!c || c->IsSpent())return std::nullopt;
        if(Reserved(c->out.scriptPubKey))++count;
    }
    return count;
}
#ifdef __linux__
inline bool TrustedLocalFile(const std::filesystem::path& p) {
    struct stat st{};
    // Local installation is trusted like the node itself. Do not accept symlinks,
    // group/world-writeable workers/manifest, or unexpected ownership.
    return lstat(p.c_str(),&st)==0 && S_ISREG(st.st_mode) &&
           (st.st_mode&(S_IWGRP|S_IWOTH))==0 && (st.st_uid==0 || st.st_uid==geteuid());
}
inline bool WorkerIntegrity(const std::filesystem::path& p) {
    auto manifest=p;manifest+=".sha256";
    if(!TrustedLocalFile(p)||!TrustedLocalFile(manifest))return false;
    std::ifstream expected{manifest}; std::string hash;
    if(!(expected>>hash) || hash.size()!=64 ||
        hash.find_first_not_of("0123456789abcdef")!=std::string::npos)return false;
    std::string extra;if(expected>>extra)return false;
    std::ifstream f{p,std::ios::binary}; if(!f)return false;
    CSHA256 sha;std::array<unsigned char,32768> buf{}; size_t total=0;
    while(f){
        f.read(reinterpret_cast<char*>(buf.data()),buf.size());
        auto n=f.gcount();if(n<0)return false;
        total+=static_cast<size_t>(n);if(total>64*1024*1024)return false;
        sha.Write(buf.data(),static_cast<size_t>(n));
    }
    if(!f.eof() || f.bad() || total==0)return false;
    std::array<unsigned char,32> digest{};sha.Finalize(digest.data());
    constexpr char HEX[]="0123456789abcdef";std::string actual;
    for(auto b:digest){actual+=HEX[b>>4];actual+=HEX[b&15];}
    return actual==hash;
}
inline Gate VerifyBatch(const Bytes& data,size_t count) {
    std::error_code ec;
    auto exe=std::filesystem::read_symlink("/proc/self/exe",ec);
    if(ec || !exe.is_absolute())return Gate::Unavailable;
    auto worker=exe.parent_path()/"epb-policy-verify-lab";
    if(!WorkerIntegrity(worker))return Gate::Unavailable;
    if(count==0 || count>MAX_BATCH_ITEMS)return Gate::Unavailable;
    // Keep a scaled local deadline, bounded by the existing supervisor cap.
    const auto budget=std::chrono::milliseconds{static_cast<int64_t>(std::min<size_t>(count*1000,10000))};
    switch(InvokeWorker(worker,data,budget,MAX_BATCH)){
        case Verdict::Valid:return Gate::Valid;
        case Verdict::Invalid:return Gate::Authorization;
        default:return Gate::Unavailable;
    }
}
#else
inline Gate VerifyBatch(const Bytes&,size_t) {return Gate::Unavailable;}
#endif
// Must be called after CheckTxInputs (except coinbase), before UpdateCoins, always
// outside script execution caches and assumevalid. No change to normal scripts.
inline Gate CheckTx(const CTransaction& tx,const CCoinsViewCache& view,
                    const uint256& genesis,uint32_t height,unsigned& used,
                    std::optional<uint32_t> mempool_marker) {
    for(const auto& o:tx.vout)if(!CreationAllowed(ScriptBytes(o.scriptPubKey),height))return Gate::Creation;
    if(tx.IsCoinBase())return Gate::Valid;
    std::vector<uint32_t> selected;
    for(size_t i=0;i<tx.vin.size();++i){
        const Coin& c=view.AccessCoin(tx.vin[i].prevout);
        if(c.IsSpent())return Gate::Unavailable; // violates caller invariant
        const auto p=Classify(ScriptBytes(c.out.scriptPubKey));
        if(p==Program::ReservedInvalid)return Gate::Authorization;
        if(p!=Program::Unreserved){
            if(selected.size()>=MAX_PQ_INPUTS_PER_TX || used>=MAX_PQ_INPUTS_PER_BLOCK-selected.size())return Gate::Limit;
            selected.push_back(static_cast<uint32_t>(i));
        }
    }
    if(selected.empty())return Gate::Valid;
    used+=static_cast<unsigned>(selected.size());
    Hash g{};for(size_t i=0;i<32;++i)g[i]=genesis.begin()[31-i];
    // Reconstruct all selected inputs; exactly one bounded request for each.
    // Worker verifies every item in order, with no authorization result cache.
    std::vector<Bytes> requests;
    try{
        requests.reserve(selected.size());
        for(uint32_t i:selected){
            auto r=BuildRequest(g,height,tx,i,[&](const COutPoint& p)->const Coin&{return view.AccessCoin(p);},mempool_marker);
            requests.push_back(Encode(r));
        }
    } catch(const std::invalid_argument&) {return Gate::Authorization;}
      catch(const std::exception&) {return Gate::Unavailable;}
    try { return VerifyBatch(EncodeBatch(requests),requests.size()); }
    catch(const std::exception&) { return Gate::Unavailable; }
}
inline Gate CheckBlockTx(const CTransaction& tx,const CCoinsViewCache& view,
                         const uint256& genesis,uint32_t height,unsigned& used) {
    return CheckTx(tx,view,genesis,height,used,std::nullopt);
}
inline Gate CheckMempoolTx(const CTransaction& tx,const CCoinsViewCache& view,
                           const uint256& genesis,uint32_t height,uint32_t mempool_marker) {
    unsigned used{0};
    return CheckTx(tx,view,genesis,height,used,mempool_marker);
}
}
#endif
