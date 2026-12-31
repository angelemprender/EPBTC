// Offline CP20 native carrier. NOT compiled into a node.
// Caller must provide actual validated parent state and chain context at integration.
#pragma once
#include "coinbase_contract.hpp"
#include <crypto/sha256.h>
#include <epb/lab_pq_gate.h>
#include <span>
#include <string_view>
#include <stdexcept>
#include <limits>
#ifdef EPB4_REGTEST
#include "regtest_identity.hpp"
#endif

namespace epb4wire {
using epb3::Bytes; using epb3::Hash;
constexpr size_t STATE_LEN=400, MAX_ACTION=48*1024, CHUNK=2048, MAX_CHUNKS=MAX_ACTION/CHUNK;
constexpr size_t MAX_REQUEST=5+3*32+4+2*STATE_LEN+4+MAX_ACTION;
inline constexpr std::array<uint8_t,5> STATE_MAGIC{'E','P','B','S',1}, CHUNK_MAGIC{'E','P','B','C',1}, ACTION_MAGIC{'E','P','B','A',1}, REQUEST_MAGIC{'E','P','B','W',1};
inline Hash FixtureChain(){
#ifdef EPB4_REGTEST
    return epb4live::GENESIS_BYTES;
#else
    Hash a{};a.fill(0x42);return a;
#endif
}
inline Bytes String(std::string_view s){return {s.begin(),s.end()};}
inline std::span<const uint8_t> View(std::string_view s){return {reinterpret_cast<const uint8_t*>(s.data()),s.size()};}
inline void Fail(const char* s){throw std::invalid_argument(s);}
inline bool Prefix(std::span<const uint8_t> s,std::span<const uint8_t> p){return s.size()>=p.size()&&std::equal(p.begin(),p.end(),s.begin());}
inline void Add(Bytes& b,std::span<const uint8_t> x){b.insert(b.end(),x.begin(),x.end());}
template<typename T> inline Bytes Big(T v){Bytes b;epb3::Append(b,v);return b;}
inline Hash Digest(std::string_view domain,std::initializer_list<std::span<const uint8_t>> parts) {
    CSHA256 h;
    auto part=[&](std::span<const uint8_t> s){auto len=Big(static_cast<uint64_t>(s.size()));h.Write(len.data(),len.size());if(!s.empty())h.Write(s.data(),s.size());};
    part(View(domain));for(auto x:parts)part(x);
    Hash out{};h.Finalize(out.data());return out;
}
inline Bytes Hex(std::string_view s){
    if(s.size()%2)Fail("hex length");
    auto digit=[](char c)->unsigned{if(c>='0'&&c<='9')return c-'0';if(c>='a'&&c<='f')return c-'a'+10;Fail("hex");return 0;};
    Bytes b;for(size_t i=0;i<s.size();i+=2)b.push_back(static_cast<uint8_t>((digit(s[i])<<4)|digit(s[i+1])));return b;
}
inline Hash Profile(){
    const auto e=Hex("abb6a216f0559c0c67c710f3f90a07fb3da724abbe042fbaab290069aa0173e9");
    const auto creator=Big(uint32_t{262801}),custodian=Big(uint32_t{420481});
    return Digest("EPB/4B2/profile/v1",{e,creator,custodian,View("KNOWN-SUITES-1-2-3-FIXTURE-NO-RETIREMENT")});
}
struct Reader{
    std::span<const uint8_t> data;
    std::span<const uint8_t> Take(size_t n){if(n>data.size())Fail("truncated");auto p=data.first(n);data=data.subspan(n);return p;}
    template<typename T> T Int(){T v=0;for(auto c:Take(sizeof(T)))v=static_cast<T>((v<<8)|c);return v;}
    Hash H(){Hash h{};auto p=Take(h.size());std::copy(p.begin(),p.end(),h.begin());return h;}
    void Magic(std::span<const uint8_t> m){if(!Prefix(Take(m.size()),m))Fail("version");}
    void End(){if(!data.empty())Fail("trailing bytes");}
};
struct Descriptor{
    uint8_t suite{};Hash id{},classical{},pq{},program{};
    bool operator==(const Descriptor&)const=default;
    bool Distinct(const Descriptor& x)const{return id!=x.id&&classical!=x.classical&&pq!=x.pq&&(suite!=x.suite||program!=x.program);}
    CScript Script()const{Bytes v{suite};Add(v,program);return CScript()<<OP_2<<v;}
    static Descriptor Read(Reader& r){
        Descriptor d{r.Int<uint8_t>(),r.H(),r.H(),r.H(),r.H()};
        if(!epb3::FindSuite(d.suite)||d.id==Hash{}||d.classical==Hash{}||d.pq==Hash{}||d.program==Hash{})Fail("descriptor");
        return d;
    }
    void Write(Bytes& b)const{b.push_back(suite);Add(b,id);Add(b,classical);Add(b,pq);Add(b,program);}
};
struct Context{
    Hash chain{},profile{},parent{};uint32_t height{};
    bool Valid()const{return chain==FixtureChain()&&profile==Profile()&&parent!=Hash{}&&(height>=1||parent==chain)&&height<static_cast<uint32_t>(std::numeric_limits<int>::max());}
};
struct State{
    uint64_t seq{};std::array<Descriptor,3> roles;
    bool operator==(const State&)const=default;
    static State Parse(std::span<const uint8_t> b){
        if(b.size()!=STATE_LEN)Fail("state size");
        Reader r{b};r.Magic(STATE_MAGIC);State s{r.Int<uint64_t>(),{Descriptor::Read(r),Descriptor::Read(r),Descriptor::Read(r)}};r.End();
        for(size_t i=0;i<s.roles.size();++i)for(size_t j=0;j<i;++j)if(!s.roles[i].Distinct(s.roles[j]))Fail("role collision");
        return s;
    }
    Bytes Encode()const{Bytes b;Add(b,STATE_MAGIC);Add(b,Big(seq));for(const auto& d:roles)d.Write(b);return b;}
    Hash Commitment(const Context& c)const{
        const auto h=Big(c.height),n=Big(seq);
        return Digest("EPB/4B2/state/v1",{c.chain,c.profile,c.parent,h,n,roles[0].id,roles[1].id,roles[2].id});
    }
    epb4::Destinations Destinations()const{return {roles[0].Script(),roles[1].Script()};}
};
struct ActionHeader{
    Hash chain,profile,parent,prior;uint64_t seq;uint32_t inclusion;uint8_t kind;
    static ActionHeader Parse(std::span<const uint8_t> b){
        if(b.empty()||b.size()>MAX_ACTION)Fail("action size");
        Reader r{b};r.Magic(ACTION_MAGIC);
        ActionHeader h{r.H(),r.H(),r.H(),r.H(),r.Int<uint64_t>(),r.Int<uint32_t>(),r.Int<uint8_t>()};
        if(h.kind!=1&&h.kind!=2)Fail("action kind");
        auto identity=[&](){const auto* s=epb3::FindSuite(r.Int<uint8_t>());if(!s)Fail("suite");r.Take(32+s->pk);return s;};
        const auto* a=identity();const auto* n=identity();r.Take(64+a->sig);r.Take(64+n->sig);r.End();return h;
    }
};
inline CScript Script(const Bytes& b){return CScript()<<OP_RETURN<<b;}
inline std::optional<Bytes> Tagged(const CScript& script) {
    auto pc=script.begin();opcodetype op;Bytes b;
    if(!script.GetOp(pc,op)||op!=OP_RETURN||!script.GetOp(pc,op,b))return std::nullopt;
    const bool reserved=Prefix(b,std::span{STATE_MAGIC}.first(4))||Prefix(b,std::span{CHUNK_MAGIC}.first(4));
    if(!reserved)return std::nullopt;
    if(pc!=script.end()||script!=Script(b))Fail("noncanonical carrier");
    return b;
}
inline std::vector<CTxOut> Outputs(const State& s,std::span<const uint8_t> action){
    if(action.size()>MAX_ACTION)Fail("action size");
    std::vector<CTxOut> out;out.emplace_back(0,Script(s.Encode()));
    const auto count=(action.size()+CHUNK-1)/CHUNK;
    for(size_t i=0;i<count;++i){
        Bytes p;Add(p,CHUNK_MAGIC);Add(p,Big(static_cast<uint16_t>(i)));Add(p,Big(static_cast<uint16_t>(count)));Add(p,Big(static_cast<uint32_t>(action.size())));
        Add(p,action.subspan(i*CHUNK,std::min(CHUNK,action.size()-i*CHUNK)));
        out.emplace_back(0,Script(p));
    }
    return out;
}
struct Carrier{
    State state;Bytes action;
    static Carrier Parse(const CTransaction& cb){
        if(!cb.IsCoinBase()||cb.vout.size()<2)Fail("coinbase shape");
        if(Tagged(cb.vout[0].scriptPubKey))Fail("miner carrier");
        auto v=Tagged(cb.vout[1].scriptPubKey);
        if(!v||cb.vout[1].nValue!=0)Fail("missing state");
        Carrier c{State::Parse(*v),{}};
        size_t i=2;
        if(i<cb.vout.size()){
            auto p=Tagged(cb.vout[i].scriptPubKey);
            if(p){
                Reader first{*p};first.Magic(CHUNK_MAGIC);if(first.Int<uint16_t>()!=0)Fail("chunk zero");
                const auto count=first.Int<uint16_t>();const auto total=first.Int<uint32_t>();
                if(total==0||total>MAX_ACTION||count!=(total+CHUNK-1)/CHUNK||count>MAX_CHUNKS||count>cb.vout.size()-i)Fail("chunk bound");
                c.action.reserve(total);
                for(size_t j=0;j<count;++j,++i){
                    p=Tagged(cb.vout[i].scriptPubKey);if(!p||cb.vout[i].nValue!=0)Fail("missing chunk");
                    Reader r{*p};r.Magic(CHUNK_MAGIC);
                    if(r.Int<uint16_t>()!=j||r.Int<uint16_t>()!=count||r.Int<uint32_t>()!=total)Fail("chunk order");
                    Add(c.action,r.Take(std::min(CHUNK,static_cast<size_t>(total)-j*CHUNK)));r.End();
                }
                ActionHeader::Parse(c.action);
            }
        }
        for(;i<cb.vout.size();++i)if(Tagged(cb.vout[i].scriptPubKey))Fail("extra carrier");
        return c;
    }
};
inline Bytes Request(const Context& c,const State& before,const State& after,std::span<const uint8_t> action){
    if(action.empty()||action.size()>MAX_ACTION)Fail("action size");
    Bytes b;Add(b,REQUEST_MAGIC);Add(b,c.chain);Add(b,c.profile);Add(b,c.parent);Add(b,Big(c.height));
    Add(b,before.Encode());Add(b,after.Encode());Add(b,Big(static_cast<uint32_t>(action.size())));Add(b,action);return b;
}
// This profile is intentionally isolated from CP16 height-based suite retirements.
inline bool FixtureCreationAllowed(const CScript& script,int height){return height>=1&&epb4::ProtectedShape(script);}
enum class Verdict{Valid,Invalid,Unavailable};
inline Verdict Verify(const CTransaction& cb,const Context& c,const State& before,CAmount fees,const std::filesystem::path& worker){
    if(!c.Valid())return Verdict::Unavailable;
    // BEFORE must be recovered from a validated parent; failure is local.
    try { if(State::Parse(before.Encode())!=before)return Verdict::Unavailable; }
    catch(const std::exception&){return Verdict::Unavailable;}
    try{
        const auto now=Carrier::Parse(cb);
        const auto height=c.height+1;
        if(epb4::Check(cb,static_cast<int>(height),fees,before.Destinations(),FixtureCreationAllowed)!=epb4::Result::Ok)return Verdict::Invalid;
        if(now.action.empty())return now.state==before?Verdict::Valid:Verdict::Invalid;
        const auto h=ActionHeader::Parse(now.action);
        if(height>=epb4::CUSTODIAN_END-1||h.chain!=c.chain||h.profile!=c.profile||h.parent!=c.parent||h.prior!=before.Commitment(c)||
           h.inclusion!=height||before.seq==std::numeric_limits<uint64_t>::max()||h.seq!=before.seq+1||now.state.seq!=h.seq)return Verdict::Invalid;
        const auto changed=h.kind==1?1U:2U;
        for(size_t i=0;i<before.roles.size();++i)if((i==changed)==(now.state.roles[i]==before.roles[i]))return Verdict::Invalid;
#ifdef __linux__
        if(!epb3::WorkerIntegrity(worker))return Verdict::Unavailable;
        switch(epb3::InvokeWorker(worker,Request(c,before,now.state,now.action),std::chrono::milliseconds{3000},MAX_REQUEST)){
            case epb3::Verdict::Valid:return Verdict::Valid;
            case epb3::Verdict::Invalid:return Verdict::Invalid;
            default:return Verdict::Unavailable;
        }
#else
        (void)worker;return Verdict::Unavailable;
#endif
    }catch(const std::invalid_argument&){return Verdict::Invalid;}
    catch(const std::exception&){return Verdict::Unavailable;}
}
}
