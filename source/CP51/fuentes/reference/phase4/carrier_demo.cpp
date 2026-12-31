// Native CTransaction carrier + inherited process supervisor tests, no network.
#include "carrier.hpp"
#include <consensus/merkle.h>
#include <primitives/block.h>
#include <iostream>
#include <map>
#include <fstream>

using namespace epb4wire;
static void Expect(const char* n,bool b){if(!b)throw std::runtime_error(n);std::cout<<n<<" PASS\n";}
static CMutableTransaction Make(const State& payment,const State& after,std::span<const uint8_t> action,int h=300){
    auto r=epb4::RewardAt(h);auto required=epb4::Required(h,payment.Destinations(),FixtureCreationAllowed);
    if(!r||!required)throw std::runtime_error("reward context");
    CMutableTransaction tx;tx.vin.resize(1);tx.vin[0].prevout.SetNull();tx.vin[0].scriptSig=CScript()<<h;
    tx.vout.emplace_back(r->miner+1234,CScript()<<OP_TRUE);
    for(const auto& o:Outputs(after,action))tx.vout.push_back(o);
    tx.vout.insert(tx.vout.end(),required->begin(),required->end());return tx;
}
int main(int argc,char** argv){
    if(argc!=2)return 2;
    try{
        std::map<std::string,Bytes> f;std::string name,hex;
        while(std::cin>>name>>hex)if(!f.emplace(name,Hex(hex)).second)Fail("duplicate fixture");
        if(!std::cin.eof()||f.size()!=13)Fail("fixture input");
        const auto before=State::Parse(f.at("before")),after=State::Parse(f.at("after")),rotated=State::Parse(f.at("rotate_after"));
        Context c{FixtureChain(),Profile(),{},299};c.parent.fill(0x33);
        const auto& action=f.at("action");const auto& rot=f.at("rotate_action");
        const std::filesystem::path worker=std::filesystem::absolute(argv[1]);
        const auto missing=worker.parent_path()/"unavailable-fixture-worker";
        auto test=[&](const CMutableTransaction& t,const Context& ctx,const State& b){return Verify(CTransaction(t),ctx,b,1234,worker);};
        const auto cb=Make(before,after,action), normal=Make(before,before,{});
        const auto commit=before.Commitment(c);const auto profile=Profile();
        Expect("profile_byte_equality",Bytes(profile.begin(),profile.end())==f.at("profile"));
        Expect("native_state_commitment_equals_rust",Bytes(commit.begin(),commit.end())==f.at("parent_commitment"));
        Expect("native_worker_frame_byte_equality",Request(c,before,after,action)==f.at("request"));
        const auto decoded=Carrier::Parse(CTransaction(cb));
        Expect("native_carrier_roundtrip",decoded.state==after&&decoded.action==action);
        Expect("valid_coinbase_and_real_rust_worker",test(cb,c,before)==Verdict::Valid);
        Expect("normal_block_needs_no_worker",Verify(CTransaction(normal),c,before,1234,missing)==Verdict::Valid);
        Expect("authority_rotation_carrier",test(Make(before,rotated,rot),c,before)==Verdict::Valid);
        Expect("missing_worker_is_unavailable_not_invalid",Verify(CTransaction(cb),c,before,1234,missing)==Verdict::Unavailable);
        {auto corrupt=before;corrupt.roles[1]=corrupt.roles[0];Expect("parent_state_corruption_is_unavailable",test(cb,c,corrupt)==Verdict::Unavailable);}
        Expect("payment_cannot_change_in_confirmation_block",test(Make(after,after,action),c,before)==Verdict::Invalid);
        Context next=c;next.height=300;next.parent.fill(0x34);
        Expect("following_block_uses_authenticated_parent_state",test(Make(after,after,{},301),next,after)==Verdict::Valid);
        Expect("following_block_cannot_keep_old_payment",test(Make(before,after,{},301),next,after)==Verdict::Invalid);
        Expect("state_mutation_without_action_rejected",test(Make(before,after,{}),c,before)==Verdict::Invalid);
        {auto wrong=after;wrong.roles[1].program[0]^=1;Expect("worker_rejects_forged_candidate_descriptor",test(Make(before,wrong,action),c,before)==Verdict::Invalid);}
        {auto sig=action;sig.back()^=1;Expect("worker_rejects_bad_signature",test(Make(before,after,sig),c,before)==Verdict::Invalid);}
        {auto tx=cb;tx.vout.erase(tx.vout.begin()+1);Expect("missing_state_rejected",test(tx,c,before)==Verdict::Invalid);}
        {auto tx=cb;tx.vout[1].nValue=1;tx.vout[0].nValue--;Expect("nonzero_state_output_rejected",test(tx,c,before)==Verdict::Invalid);}
        {auto tx=cb;tx.vout[2].nValue=1;tx.vout[0].nValue--;Expect("nonzero_chunk_output_rejected",test(tx,c,before)==Verdict::Invalid);}
        {auto tx=cb;std::swap(tx.vout[2],tx.vout[3]);Expect("chunk_reorder_rejected",test(tx,c,before)==Verdict::Invalid);}
        {auto tx=cb;tx.vout.erase(tx.vout.begin()+3);Expect("missing_chunk_rejected",test(tx,c,before)==Verdict::Invalid);}
        {auto tx=cb;tx.vout.insert(tx.vout.begin()+3,tx.vout[2]);Expect("duplicate_chunk_rejected",test(tx,c,before)==Verdict::Invalid);}
        {auto tx=cb;tx.vout.push_back(tx.vout[1]);Expect("duplicate_state_rejected",test(tx,c,before)==Verdict::Invalid);}
        {auto tx=cb;tx.vout.push_back(tx.vout[2]);Expect("extra_carrier_rejected",test(tx,c,before)==Verdict::Invalid);}
        {auto tx=cb;auto d=before.Encode();d[4]=2;tx.vout[1].scriptPubKey=Script(d);Expect("unknown_state_version_rejected",test(tx,c,before)==Verdict::Invalid);}
        {auto tx=cb;auto d=*Tagged(tx.vout[2].scriptPubKey);d[9]=0xff;Expect("oversize_chunk_declaration_rejected",[&](){tx.vout[2].scriptPubKey=Script(d);return test(tx,c,before)==Verdict::Invalid;}());}
        {auto tx=cb;auto d=after.Encode();CScript s;s.push_back(OP_RETURN);s.push_back(OP_PUSHDATA4);s.push_back(0x90);s.push_back(0x01);s.push_back(0);s.push_back(0);s.insert(s.end(),d.begin(),d.end());tx.vout[1].scriptPubKey=s;Expect("nonminimal_push_rejected",test(tx,c,before)==Verdict::Invalid);}
        {auto tx=cb;tx.vout[1].scriptPubKey.push_back(OP_TRUE);Expect("trailing_opcode_rejected",test(tx,c,before)==Verdict::Invalid);}
        {auto d=action;d.push_back(0);Expect("trailing_action_byte_rejected",test(Make(before,after,d),c,before)==Verdict::Invalid);}
        {auto d=action;d[145]=255;Expect("unknown_action_type_rejected",test(Make(before,after,d),c,before)==Verdict::Invalid);}
        {auto d=action;d[146]=255;Expect("unknown_suite_rejected",test(Make(before,after,d),c,before)==Verdict::Invalid);}
        {auto ctx=c;ctx.parent[0]^=1;Expect("wrong_parent_rejected",test(cb,ctx,before)==Verdict::Invalid);}
        {auto ctx=c;ctx.chain[0]^=1;Expect("wrong_local_chain_scope_unavailable",test(cb,ctx,before)==Verdict::Unavailable);}
        {auto ctx=c;ctx.height=420479;Expect("last_payment_height_still_rejects_action",test(Make(before,after,action,420480),ctx,before)==Verdict::Invalid);}
        {auto tx=cb;auto s=after.Encode();s[12]=2;tx.vout[1].scriptPubKey=Script(s);Expect("sequence_mismatch_rejected",test(tx,c,before)==Verdict::Invalid);}
        {auto tx=cb;auto x=after;x.roles[0]=rotated.roles[2];tx.vout[1].scriptPubKey=Script(x.Encode());Expect("additional_role_change_rejected",test(tx,c,before)==Verdict::Invalid);}
        {CBlock x,y;x.vtx.push_back(MakeTransactionRef(cb));y.vtx.push_back(MakeTransactionRef(normal));Expect("carrier_bound_by_coinbase_txid_and_native_merkle_root",x.vtx[0]->GetHash()!=y.vtx[0]->GetHash()&&BlockMerkleRoot(x)!=BlockMerkleRoot(y));}
        const auto large_b=State::Parse(f.at("large_before")),large_a=State::Parse(f.at("large_after"));
        const auto& large=f.at("large_action");
        Expect("largest_suite_native_worker_frame_equality",Request(c,large_b,large_a,large)==f.at("large_request"));
        Expect("largest_suite_chunked_rotation_with_real_worker",test(Make(large_b,large_a,large),c,large_b)==Verdict::Valid&&Outputs(large_a,large).size()>16);
        {Context initial{FixtureChain(),Profile(),FixtureChain(),0};Expect("fixture_first_block_exact_initial_and_role_payments",test(Make(before,before,{},1),initial,before)==Verdict::Valid);}
        {auto other=before;other.roles[1]=large_b.roles[2];Expect("fixture_no_retirement_profile_consistent_with_native_payout",test(Make(other,other,{}),c,other)==Verdict::Valid);}
        const auto empty=Outputs(before,{});const auto full=Outputs(after,action);
        auto wire_size=[](const auto& outputs){size_t size=0;for(const auto& o:outputs)size+=8+3+o.scriptPubKey.size();return size;};
        std::cout<<"METRIC state_output_bytes "<<wire_size(empty)<<" action_outputs_bytes "<<wire_size(full)-wire_size(empty)<<" chunks "<<full.size()-1<<"\n";
        return 0;
    }catch(const std::exception& e){std::cerr<<"FAIL: "<<e.what()<<"\n";return 1;}
}
