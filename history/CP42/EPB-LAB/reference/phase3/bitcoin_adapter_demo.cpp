// Receives synthetic serialized transactions and fixture coins only. Not a node.
#include "bitcoin_adapter.hpp"
#include "worker_linux.hpp"
#include <streams.h>
#include <algorithm>
#include <iostream>
#include <map>
#include <span>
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
int main(int argc,char** argv){
    try {
        if(argc!=1 && (argc!=3 || std::string_view(argv[1])!="--verify")) return 1;
        Hash genesis{}; auto g=ReadHex(32);if(g.size()!=32)throw std::invalid_argument("genesis length");std::copy(g.begin(),g.end(),genesis.begin());
        auto height=Get<uint32_t>(),selected=Get<uint32_t>();
        auto bytes=ReadHex(MAX_REQUEST);
        DataStream ds{std::span<const uint8_t>{bytes}};CTransaction tx{deserialize,TX_WITH_WITNESS,ds};
        if(!ds.empty())throw std::invalid_argument("trailing tx bytes");
        auto n=Get<uint32_t>();if(n>MAX_ITEMS)throw std::invalid_argument("item count");
        std::map<COutPoint,Coin> coins;
        for(uint32_t k=0;k<n;++k){
            auto txid=Txid::FromHex(Get<std::string>());if(!txid)throw std::invalid_argument("invalid txid");
            auto vout=Get<uint32_t>();auto amount=Get<int64_t>();auto created=Get<int>();
            if(created<0)throw std::invalid_argument("negative height");
            auto script=ReadHex(MAX_SCRIPT);
            if(!coins.emplace(COutPoint{*txid,vout},Coin{CTxOut{amount,CScript{script.begin(),script.end()}},created,false}).second)throw std::invalid_argument("duplicate fixture coin");
        }
        std::string trailing;if(std::cin>>trailing)throw std::invalid_argument("trailing fixture");
        auto r=BuildRequest(genesis,height,tx,selected,[&](const COutPoint& p)->const Coin& {return coins.at(p);});
        auto enc=Encode(r);
        if(argc==3){auto v=InvokeWorker(std::filesystem::path(argv[2]),enc);std::cout<<Name(v)<<"\n";return v==Verdict::Valid?0:v==Verdict::Invalid?2:1;}
        std::cout.write(reinterpret_cast<const char*>(enc.data()),static_cast<std::streamsize>(enc.size()));
        return std::cout ? 0:1;
    }catch(const std::exception& e){ std::cerr<<e.what()<<"\n";return 2;}
}
