// CP41 standalone native checks against generated rehearsal genesis.
#include <epb/live_state.h>
#include <iostream>
#include <stdexcept>
using epb4live::Verdict;
int main(){
    unsigned n=0;
    auto check=[&](bool ok,const char* name){if(!ok)throw std::runtime_error(name);std::cout<<"PASS "<<name<<'\n';++n;};
    const auto& d=epb4live::FixedDestinations();
    check(d.has_value(),"genesis provides exactly two protected destinations");
    auto state=ParseHex(epb4live::STATE);
    auto bad=state;bad[4]=1;
    check(!epb4live::ParseFixedDestinations(bad),"legacy state refused");
    bad=state;std::copy(bad.begin()+5,bad.begin()+40,bad.begin()+40);
    check(!epb4live::ParseFixedDestinations(bad),"duplicate destinations refused");
    bad=state;bad[7]=0;
    check(!epb4live::ParseFixedDestinations(bad),"invalid script refused");
    const uint256 gen{epb4live::GENESIS};
    for(int h:{1,2,209999,210000,210001,262800,262801,420480,420481,840000}){
        const auto reward=epb4::RewardAt(h).value();
        CMutableTransaction m;
        m.vin.resize(1);m.vin[0].prevout.SetNull();
        m.vout.emplace_back(reward.miner,CScript()<<OP_TRUE);
        const auto payable=epb4::Required(h,*d,epb4live::FixedCreationAllowed).value();
        m.vout.insert(m.vout.end(),payable.begin(),payable.end());
        const auto v=[&](const auto& tx){return epb4live::Check(CTransaction(tx),h,gen,0);};
        check(v(m)==Verdict::Valid,("exact rewards height "+std::to_string(h)).c_str());
        auto modified=m;
        modified.vout.emplace_back(0,CScript()<<OP_RETURN<<std::vector<unsigned char>{'E','P','B','S',1});
        check(v(modified)==Verdict::Invalid,"obsolete carrier rejected");
        modified=m;modified.vout.emplace_back(0,CScript()<<OP_RETURN<<std::vector<unsigned char>{'E','P','B','C',1});
        check(v(modified)==Verdict::Invalid,"obsolete succession marker rejected");
        if(!payable.empty()){
            modified=m;modified.vout.back().scriptPubKey=CScript()<<OP_TRUE;
            check(v(modified)==Verdict::Invalid,"diverted mandatory reward rejected");
        }
    }
    check(epb4::RewardAt(1)->initial==10500*COIN,"initial allocation preserved");
    check(epb4::RewardAt(262800)->creator>0&&epb4::RewardAt(262801)->creator==0,"creator sunset");
    check(epb4::RewardAt(420480)->custodian>0&&epb4::RewardAt(420481)->custodian==0,"custodian sunset");
    std::cout<<"TOTAL "<<n<<'\n';
}
