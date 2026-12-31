// CP21 private regtest variant. State comes exclusively from authenticated parent block.
#pragma once
#define EPB4_REGTEST 1
#include "carrier.hpp"
#include <chain.h>
#include <consensus/merkle.h>
#include <node/blockstorage.h>

namespace epb4live {
inline epb3::Hash DisplayHash(const uint256& hash){epb3::Hash g{};for(size_t i=0;i<32;++i)g[i]=hash.begin()[31-i];return g;}
inline epb4wire::Context ParentContext(const CBlockIndex& parent,const uint256& genesis){
    return {DisplayHash(genesis),epb4wire::Profile(),DisplayHash(parent.GetBlockHash()),static_cast<uint32_t>(parent.nHeight)};
}
// ReadBlock verifies expected block hash; independently verify transaction Merkle root
// because disk corruption in the tx section need not change the header.
inline std::optional<epb4wire::State> ReadParent(const CBlockIndex& parent,const node::BlockManager& manager){
    try {
        CBlock block;
        if(!manager.ReadBlock(block,parent)||block.vtx.empty())return std::nullopt;
        bool mutated=false;
        if(BlockMerkleRoot(block,&mutated)!=block.hashMerkleRoot||mutated)return std::nullopt;
        if(parent.nHeight==0){
            if(DisplayHash(parent.GetBlockHash())!=GENESIS_BYTES||block.vtx[0]->vout.size()!=1)return std::nullopt;
            const auto state=epb4wire::Tagged(block.vtx[0]->vout[0].scriptPubKey);
            if(!state||*state!=epb4wire::Hex(STATE)||block.vtx[0]->vout[0].nValue!=0)return std::nullopt;
            return epb4wire::State::Parse(*state);
        }
        return epb4wire::Carrier::Parse(*block.vtx[0]).state;
    }catch(const std::exception&){return std::nullopt;}
}
inline std::optional<std::filesystem::path> WorkerPath(){
#ifdef __linux__
    std::error_code ec;const auto p=std::filesystem::read_symlink("/proc/self/exe",ec);
    if(ec||!p.is_absolute())return std::nullopt;
    return p.parent_path()/"epb-succession-verify-lab";
#else
    return std::nullopt;
#endif
}
inline epb4wire::Verdict Check(const CTransaction& cb,const CBlockIndex& parent,const node::BlockManager& manager,const uint256& genesis,CAmount fees){
    using epb4wire::Verdict;
    // No carrier after the last custodial payment; standard subsidy cap remains checked.
    if(parent.nHeight>=epb4::CUSTODIAN_END-1){
        try{for(const auto& o:cb.vout)if(epb4wire::Tagged(o.scriptPubKey))return Verdict::Invalid;}
        catch(const std::invalid_argument&){return Verdict::Invalid;}
        return Verdict::Valid;
    }
    const auto before=ReadParent(parent,manager);
    if(!before)return Verdict::Unavailable;
    const auto path=WorkerPath();
    // Empty path makes action verification unavailable, but main path needs no worker.
    return epb4wire::Verify(cb,ParentContext(parent,genesis),*before,fees,path.value_or(std::filesystem::path{}));
}
}
