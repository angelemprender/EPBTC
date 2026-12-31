// Offline CP28 probe using the exact linked Bitcoin Core implementation.
#include <kernel/chainparams.h>
#include <chainparamsbase.h>
#include <epb/regtest_identity.hpp>
#include <epb/coinbase_contract.hpp>
#include <pow.h>
#include <streams.h>
#include <util/strencodings.h>
#include <util/chaintype.h>
#include <iostream>
int main() {
    const auto p=CChainParams::RegTest();
    const auto base=CreateBaseChainParams(ChainType::REGTEST);
    const auto& g=p->GenesisBlock();
    const auto& c=p->GetConsensus();
    DataStream stream;
    stream << TX_WITH_WITNESS(g);
    std::cout << "hash=" << g.GetHash().GetHex() << '\n'
              << "merkle=" << g.hashMerkleRoot.GetHex() << '\n'
              << "block=" << HexStr(stream) << '\n'
              << "profile=" << HexStr(epb4live::PROFILE_BYTES) << '\n'
              << "pow_limit=" << c.powLimit.GetHex() << '\n'
              << "pow_valid=" << CheckProofOfWork(g.GetHash(),g.nBits,c) << '\n'
              << "bits=" << std::hex << g.nBits << std::dec << '\n'
              << "time=" << g.nTime << '\n'
              << "nonce=" << g.nNonce << '\n'
              << "reward=" << g.vtx[0]->GetValueOut() << '\n'
              << "magic=" << HexStr(p->MessageStart()) << '\n'
              << "rpc_port=" << base->RPCPort() << '\n'
              << "p2p_port=" << p->GetDefaultPort() << '\n'
              << "datadir=" << base->DataDir() << '\n'
              << "selector=" << p->GetChainTypeString() << '\n'
              << "selector_parses=" << (ChainTypeFromString("epbtc-candidate")==ChainType::REGTEST) << '\n'
              << "hrp=" << p->Bech32HRP() << '\n'
              << "base58_pubkey=" << unsigned(p->Base58Prefix(CChainParams::PUBKEY_ADDRESS).at(0)) << '\n'
              << "base58_script=" << unsigned(p->Base58Prefix(CChainParams::SCRIPT_ADDRESS).at(0)) << '\n'
              << "base58_secret=" << unsigned(p->Base58Prefix(CChainParams::SECRET_KEY).at(0)) << '\n'
              << "ext_pub=" << HexStr(p->Base58Prefix(CChainParams::EXT_PUBLIC_KEY)) << '\n'
              << "ext_secret=" << HexStr(p->Base58Prefix(CChainParams::EXT_SECRET_KEY)) << '\n'
              << "dns_seeds=" << p->DNSSeeds().size() << '\n'
              << "fixed_seeds=" << p->FixedSeeds().size() << '\n'
              << "snapshots=" << p->GetAvailableSnapshotHeights().size() << '\n'
              << "spacing=" << c.nPowTargetSpacing << '\n'
              << "timespan=" << c.nPowTargetTimespan << '\n'
              << "interval=" << c.DifficultyAdjustmentInterval() << '\n'
              << "no_retarget=" << c.fPowNoRetargeting << '\n'
              << "minimum_exception=" << c.fPowAllowMinDifficultyBlocks << '\n'
              << "halving=" << c.nSubsidyHalvingInterval << '\n'
              << "mockable=" << p->IsMockableChain() << '\n'
              << "epb_lab=" << c.epb_lab << '\n';
    for(int h:{0,1,2,209999,210000,210001,262800,262801,420480,420481,840000}) {
        const auto r=epb4::RewardAt(h).value();
        std::cout << "reward_" << h << '=' << r.miner << ',' << r.creator << ',' << r.custodian << ',' << r.initial << '\n';
    }
}
