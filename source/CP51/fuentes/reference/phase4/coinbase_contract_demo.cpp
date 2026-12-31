// All program digests are fabricated fixture bytes, not keys or usable wallets.
// No block, node, network or signing. Genuine Bitcoin CTransaction/CTxOut types.
#include "coinbase_contract.hpp"
#include <iostream>
#include <stdexcept>
#include <string_view>
#include <climits>

using namespace epb4;
CScript Fixture(unsigned char suite,unsigned char marker) {
    std::vector<unsigned char> payload(33,marker);
    payload[0]=suite;
    return CScript() << OP_2 << payload;
}
Destinations D(unsigned char suite) { return {Fixture(suite,0x11),Fixture(suite,0x22)}; }
CMutableTransaction Make(int height,CAmount fees,const Destinations& d) {
    auto r=RewardAt(height);auto required=Required(height,d);
    if(!r||!required)throw std::runtime_error("invalid fixture");
    CMutableTransaction tx;
    tx.vin.resize(1);
    tx.vin[0].prevout.SetNull();
    tx.vin[0].scriptSig=CScript()<<OP_1<<OP_1;
    tx.vout.emplace_back(r->miner+fees,CScript()<<OP_TRUE);
    tx.vout.insert(tx.vout.end(),required->begin(),required->end());
    return tx;
}
void Expect(std::string_view name,bool cond) {
    if(!cond)throw std::runtime_error(std::string(name));
    std::cout<<name<<" PASS\n";
}
int main(int argc,char** argv) {
    try {
        if(argc==2 && std::string_view(argv[1])=="--amounts") {
            int h;
            while(std::cin>>h) {
                const auto r=RewardAt(h);
                if(!r)return 2;
                std::cout<<h<<" "<<r->miner<<" "<<r->creator<<" "<<r->custodian<<" "<<r->initial<<" "<<r->Personal()<<" "<<r->Issuance()<<"\n";
            }
            return std::cin.eof()?0:2;
        }
        if(argc!=1)return 2;
        const auto d1=D(1),d2=D(2),d3=D(3);
        const CAmount fee=1234;
        auto t=Make(1,fee,d1);
        Expect("first_block_two_roles_one_personal_aggregate",t.vout.size()==3 && t.vout[1].nValue==1050049950000LL && t.vout[2].nValue==49950000 && Check(CTransaction(t),1,fee,d1)==Result::Ok);
        auto t2=Make(2,0,d1);
        Expect("block_two_no_repeated_initial",t2.vout[1].nValue==49950000 && Check(CTransaction(t2),2,0,d1)==Result::Ok);
        auto missing=t;missing.vout[0].nValue+=missing.vout[1].nValue;missing.vout.erase(missing.vout.begin()+1);
        Expect("missing_personal_rejected",Check(CTransaction(missing),1,fee,d1)==Result::WrongRequiredOutputs);
        auto wrong=t;wrong.vout[1].nValue--;wrong.vout[0].nValue++;
        Expect("one_polym_wrong_rejected",Check(CTransaction(wrong),1,fee,d1)==Result::WrongRequiredOutputs);
        auto split=t;const CAmount half=split.vout[1].nValue/2;split.vout[1].nValue-=half;split.vout.emplace_back(half,d1.personal);
        Expect("split_mandatory_role_rejected",Check(CTransaction(split),1,fee,d1)==Result::WrongRequiredOutputs);
        auto duplicate=t2;duplicate.vout[0].nValue-=duplicate.vout[1].nValue;duplicate.vout.push_back(duplicate.vout[1]);
        Expect("duplicate_role_rejected",Check(CTransaction(duplicate),2,0,d1)==Result::WrongRequiredOutputs);
        auto redirect=t;redirect.vout[2].scriptPubKey=Fixture(1,0x33);
        Expect("redirect_custodian_rejected",Check(CTransaction(redirect),1,fee,d1)==Result::WrongRequiredOutputs);
        auto over=t;over.vout[0].nValue++;
        Expect("one_polym_overissue_rejected",Check(CTransaction(over),1,fee,d1)==Result::InvalidTotal);
        auto neg=t;neg.vout.emplace_back(-1,CScript()<<OP_TRUE);
        Expect("negative_output_rejected",Check(CTransaction(neg),1,fee,d1)==Result::InvalidTotal);
        auto under=t;under.vout[0].nValue-=fee;
        Expect("miner_optional_underclaim_keeps_roles",Check(CTransaction(under),1,fee,d1)==Result::Ok);
        auto nofee=t;nofee.vout[0].nValue=0;
        Expect("zero_miner_claim_does_not_waive_roles",Check(CTransaction(nofee),1,fee,d1)==Result::Ok);
        auto noncb=t;noncb.vin[0].prevout.n=1;
        Expect("ordinary_tx_not_coinbase",Check(CTransaction(noncb),1,fee,d1)==Result::NotCoinbase);
        Expect("same_destination_rejected",!Required(1,{d1.personal,d1.personal}));
        Expect("ordinary_unprotected_role_rejected",!Required(1,{CScript()<<OP_TRUE,d1.custodian}));
        Expect("no_genesis_payment_or_negative_height",!Required(0,d1)&&!RewardAt(-1));
        Expect("incompatible_lab_suite_blocks_role_creation",!Required(140,d1)&&Required(140,d2)&&!Required(270,d2)&&Required(270,d3));
        auto before=Make(CREATOR_END-1,0,d3),after=Make(CREATOR_END,0,d3);
        Expect("creator_sunset_exact_height",before.vout.size()==3 && after.vout.size()==2 && after.vout[1].scriptPubKey==d3.custodian && Check(CTransaction(before),CREATOR_END-1,0,d3)==Result::Ok && Check(CTransaction(after),CREATOR_END,0,d3)==Result::Ok);
        auto last=Make(CUSTODIAN_END-1,0,d3),expired=Make(CUSTODIAN_END,0,d3);
        Expect("custodian_sunset_exact_height",last.vout.size()==2 && expired.vout.size()==1 && Check(CTransaction(last),CUSTODIAN_END-1,0,d3)==Result::Ok && Check(CTransaction(expired),CUSTODIAN_END,0,d3)==Result::Ok);
        expired.vout[0].scriptPubKey=d3.personal;
        Expect("expired_role_not_privileged_or_banned_as_miner",Check(CTransaction(expired),CUSTODIAN_END,0,d3)==Result::Ok);
        auto miner_same=Make(2,0,d1);miner_same.vout[0].scriptPubKey=d1.personal;
        Expect("active_role_accounting_not_ambiguous",Check(CTransaction(miner_same),2,0,d1)==Result::WrongRequiredOutputs);
        Expect("invalid_fee_context",Check(CTransaction(t),1,-1,d1)==Result::InvalidContext && Check(CTransaction(t),1,MAX_MONEY,d1)==Result::InvalidTotal);
        auto end=Make(INT_MAX,1,d3);
        Expect("zero_subsidy_fees_only",end.vout.size()==1 && end.vout[0].nValue==1 && Check(CTransaction(end),INT_MAX,1,d3)==Result::Ok);
        return 0;
    } catch(const std::exception& e) {std::cerr<<"FAIL: "<<e.what()<<"\n";return 1;}
}
