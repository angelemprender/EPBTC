// CP51 synthetic integration harness, not a daemon or a new consensus feature.
// Uses the unchanged CP42 production gate with a disposable in-memory coin view.
#include <epb/lab_pq_gate.h>
#include <streams.h>
#include <util/strencodings.h>
#include <iostream>
#include <span>
#include <string>
#include <string_view>
using namespace epb3;
template<class T> T Get(){ T t{}; if(!(std::cin>>t)) throw std::invalid_argument("fixture input"); return t; }
Bytes ReadHex(size_t cap){
    auto s=Get<std::string>();
    if(s.empty() || s.size()%2 || s.size()>2*cap || !IsHex(s)) throw std::invalid_argument("hex");
    return ParseHex(s);
}
int main(){
    try {
        const auto genesis=uint256::FromHex(Get<std::string>()); if(!genesis)throw std::invalid_argument("genesis");
        const auto height=Get<uint32_t>();
        auto raw=ReadHex(MAX_REQUEST);
        DataStream ds{std::span<const uint8_t>{raw}};
        CTransaction tx{deserialize,TX_WITH_WITNESS,ds};
        if(!ds.empty())throw std::invalid_argument("trailing bytes");
        CCoinsViewCache view{&CoinsViewEmpty::Get(),true};
        const auto count=Get<uint32_t>();
        if(count!=tx.vin.size()||count>MAX_PQ_INPUTS_PER_TX)throw std::invalid_argument("fixture count");
        for(uint32_t i=0;i<count;i++){
            auto txid=Txid::FromHex(Get<std::string>());if(!txid)throw std::invalid_argument("txid");
            auto vout=Get<uint32_t>();auto amount=Get<int64_t>();auto created=Get<uint32_t>();
            auto script=ReadHex(MAX_SCRIPT);
            view.AddCoin(COutPoint{*txid,vout},Coin{CTxOut{amount,CScript{script.begin(),script.end()}},static_cast<int>(created),true},false);
        }
        std::string trailing;if(std::cin>>trailing)throw std::invalid_argument("trailing fixture");
        unsigned used=0;
        auto block=CheckBlockTx(tx,view,*genesis,height,used);
        auto relay=CheckMempoolTx(tx,view,*genesis,height,0x7fffffff);
        auto label=[](Gate g){return g==Gate::Valid?"VALID":g==Gate::Authorization?"INVALID":"UNAVAILABLE";};
        std::cout<<label(block)<<" "<<label(relay)<<" "<<used<<"\n";
        return 0;
    }catch(const std::exception& e){std::cerr<<e.what()<<"\n";return 1;}
}
