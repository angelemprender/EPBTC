// Standalone cross-language fixture adapter, no node, network or subprocess execution.
#include "wire.hpp"
#include <algorithm>
#include <iostream>
#include <string>
#include <string_view>
using namespace epb3;
template<class T> T Get(){T t{}; if(!(std::cin>>t)) throw std::invalid_argument("fixture input");return t;}
Bytes ReadHex(size_t cap){
    auto s=Get<std::string>();
    if(s=="-") return {};
    if(s.size()%2 || s.size()>2*cap) throw std::invalid_argument("hex length");
    Bytes v; v.reserve(s.size()/2);
    const std::string_view digits="0123456789abcdef";
    for(size_t i=0;i<s.size();i+=2){
        auto high=digits.find(s[i]),low=digits.find(s[i+1]);
        if(high==digits.npos || low==digits.npos) throw std::invalid_argument("hex digit");
        v.push_back(static_cast<uint8_t>(high*16+low));
    }
    return v;
}
Hash ReadHash(){auto v=ReadHex(32);if(v.size()!=32) throw std::invalid_argument("hash length");Hash h{};std::copy(v.begin(),v.end(),h.begin());return h;}
int main(int argc,char**argv){
    try {
        if(argc==2 && std::string_view(argv[1])=="schedule"){
            for(uint32_t h=0;h<=200;++h) for(unsigned suite=0;suite<=2;++suite){
                Bytes s(35,0);s[0]=0x52;s[1]=0x21;s[2]=static_cast<uint8_t>(suite);
                std::cout<<h<<" "<<suite<<" "<<CreationAllowed(s,h)<<"\n";
            }
            return 0;
        }
        if(argc!=1) return 1;
        Request r; r.genesis=ReadHash(); r.height=Get<uint32_t>();r.version=Get<int32_t>();
        r.locktime=Get<uint32_t>();r.selected=Get<uint32_t>();
        auto n=Get<uint32_t>(); if(n>MAX_ITEMS) throw std::invalid_argument("item count");
        for(uint32_t x=0;x<n;++x) r.inputs.push_back({ReadHash(),Get<uint32_t>(),Get<uint32_t>(),Get<int64_t>(),Get<uint32_t>(),ReadHex(MAX_SCRIPT)});
        n=Get<uint32_t>();if(n>MAX_ITEMS) throw std::invalid_argument("item count");
        for(uint32_t x=0;x<n;++x)r.outputs.push_back({Get<int64_t>(),ReadHex(MAX_SCRIPT)});
        constexpr std::array<size_t,4> caps{32,1952,64,17088};
        for(size_t x=0;x<4;++x)r.witness[x]=ReadHex(caps[x]);
        std::string trailing;if(std::cin>>trailing)throw std::invalid_argument("trailing fixture");
        auto b=Encode(r);std::cout.write(reinterpret_cast<const char*>(b.data()),static_cast<std::streamsize>(b.size()));
        return std::cout ? 0:1;
    }catch(const std::exception& e){std::cerr<<e.what()<<"\n";return 1;}
}
