// C++20 EPB private laboratory wire contract.
// Inputs must ultimately come from the validated CTransaction and UTXO view.
#pragma once
#include "suite_registry.hpp"
#include <array>
#include <cstdint>
#include <stdexcept>
#include <type_traits>
#include <vector>
namespace epb3 {
using Bytes = std::vector<uint8_t>;
using Hash = std::array<uint8_t, 32>;
constexpr size_t MAX_ITEMS=4096, MAX_SCRIPT=10000, MAX_REQUEST=2*1024*1024;
constexpr size_t MAX_BATCH_ITEMS=16, MAX_BATCH=9+MAX_BATCH_ITEMS*(4+MAX_REQUEST);
enum class Program : uint8_t { Unreserved=0, ReservedInvalid=255 };
inline Program Classify(const Bytes& s) {
    if (s.size()==34 && s[0]==0x52 && s[1]==0x20) return Program::ReservedInvalid;
    if (s.size()!=35 || s[0]!=0x52 || s[1]!=0x21) return Program::Unreserved;
    return FindSuite(s[2]) ? static_cast<Program>(s[2]) : Program::ReservedInvalid;
}
inline const SuiteSpec* ProtectedSuite(Program p) {
    return FindSuite(static_cast<uint8_t>(p));
}
inline bool CreationAllowed(const Bytes& s, uint32_t height) {
    const auto p=Classify(s);
    if(p==Program::Unreserved)return true;
    const auto* row=ProtectedSuite(p);
    return row && height>=row->start && (row->end==0 || height<row->end);
}
inline bool CreationPolicyChanges(uint32_t before,uint32_t after) {
    Bytes p(35,0);p[0]=0x52;p[1]=0x21;
    for(const auto& row:SUITES){
        p[2]=row.id;
        if(CreationAllowed(p,before)!=CreationAllowed(p,after))return true;
    }
    return false;
}
struct Prevout { Hash txid{}; uint32_t vout{}, sequence{}; int64_t amount{}; uint32_t created{}; Bytes script; };
struct Output { int64_t amount{}; Bytes script; };
struct Request { Hash genesis{}; uint32_t height{}; int32_t version{}; uint32_t locktime{},selected{}; std::vector<Prevout> inputs; std::vector<Output> outputs; std::array<Bytes,4> witness; };
template<class T> void Append(Bytes& b,T x) {
    using U=std::make_unsigned_t<T>;
    U u=static_cast<U>(x);
    for (size_t i=sizeof(T); i>0; --i) b.push_back(static_cast<uint8_t>(u >> (8*(i-1))));
}
inline void Blob(Bytes& b,const Bytes& v,size_t cap) {
    if(v.size()>cap || b.size()+4+v.size()>MAX_REQUEST) throw std::invalid_argument("field length");
    Append(b,static_cast<uint32_t>(v.size())); b.insert(b.end(),v.begin(),v.end());
}
inline Bytes Encode(const Request& r) {
    if(r.inputs.size()>MAX_ITEMS || r.outputs.size()>MAX_ITEMS) throw std::invalid_argument("item count");
    Bytes b{'E','P','B','3',1};
    b.insert(b.end(),r.genesis.begin(),r.genesis.end());
    Append(b,r.height); Append(b,r.version); Append(b,r.locktime); Append(b,r.selected);
    Append(b,static_cast<uint32_t>(r.inputs.size()));
    for(const auto& i:r.inputs) {
        b.insert(b.end(),i.txid.begin(),i.txid.end()); Append(b,i.vout); Append(b,i.sequence);
        Append(b,i.amount); Append(b,i.created); Blob(b,i.script,MAX_SCRIPT);
    }
    Append(b,static_cast<uint32_t>(r.outputs.size()));
    for(const auto& o:r.outputs) {Append(b,o.amount); Blob(b,o.script,MAX_SCRIPT);}
    constexpr std::array<size_t,4> caps{32,MAX_PQ_KEY,64,MAX_PQ_SIGNATURE};
    for(size_t i=0;i<4;++i) Blob(b,r.witness[i],caps[i]);
    return b;
}
// Transport framing only: every request remains independently verified.
// Length and count bounds are explicit; no shared process memory.
inline Bytes EncodeBatch(const std::vector<Bytes>& requests) {
    if(requests.empty() || requests.size()>MAX_BATCH_ITEMS)throw std::invalid_argument("batch count");
    Bytes b{'E','P','B','B',1};
    Append(b,static_cast<uint32_t>(requests.size()));
    for(const auto& request:requests) {
        if(request.empty() || request.size()>MAX_REQUEST || b.size()+4+request.size()>MAX_BATCH)
            throw std::invalid_argument("batch length");
        Append(b,static_cast<uint32_t>(request.size()));
        b.insert(b.end(),request.begin(),request.end());
    }
    return b;
}
}
