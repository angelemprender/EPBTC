// CP41: fixed economic destinations committed to the compiled genesis.
// No authority, succession action, mutable parent state or verifier process.
#pragma once
#include <epb/coinbase_contract.hpp>
#include <epb/regtest_identity.hpp>
#include <util/strencodings.h>
#include <algorithm>

namespace epb4live {
enum class Verdict { Valid, Invalid, Unavailable };
inline std::optional<epb4::Destinations> ParseFixedDestinations(const std::vector<unsigned char>& v) {
    constexpr std::array<unsigned char,5> magic{'E','P','B','S',2};
    if(v.size()!=75||!std::equal(magic.begin(),magic.end(),v.begin()))return std::nullopt;
    const auto valid=[&](size_t i){
        return v[i]==0x52&&v[i+1]==0x21&&v[i+2]==3&&
          std::any_of(v.begin()+i+3,v.begin()+i+35,[](auto b){return b!=0;});
    };
    if(!valid(5)||!valid(40))return std::nullopt;
    epb4::Destinations d{CScript(v.begin()+5,v.begin()+40),CScript(v.begin()+40,v.end())};
    if(d.personal==d.custodian||!epb4::ProtectedShape(d.personal)||!epb4::ProtectedShape(d.custodian))return std::nullopt;
    return d;
}
inline const std::optional<epb4::Destinations>& FixedDestinations() {
    static const auto result=ParseFixedDestinations(ParseHex(STATE));
    return result;
}
inline bool FixedCreationAllowed(const CScript& s,int h){return h>=1&&epb4::ProtectedShape(s);}
inline bool Reserved(const CScript& script){
    auto pc=script.begin();opcodetype op;std::vector<unsigned char> b;
    if(!script.GetOp(pc,op)||op!=OP_RETURN||!script.GetOp(pc,op,b)||b.size()<4)return false;
    const std::string_view prefix(reinterpret_cast<const char*>(b.data()),4);
    return prefix=="EPBS"||prefix=="EPBC";
}
inline Verdict Check(const CTransaction& cb,int height,const uint256& genesis,CAmount fees){
    const auto& d=FixedDestinations();
    if(!d||genesis!=uint256{GENESIS})return Verdict::Unavailable;
    if(height<1)return Verdict::Invalid;
    for(const auto& o:cb.vout)if(Reserved(o.scriptPubKey))return Verdict::Invalid;
    return epb4::Check(cb,height,fees,*d,FixedCreationAllowed)==epb4::Result::Ok?Verdict::Valid:Verdict::Invalid;
}
}
