// Generated from the verified public ceremony. Scope: deployment-candidate.
#define EPB_DEPLOYMENT_CANDIDATE 1
#pragma once
#include <array>
#include <cstdint>
#include <string_view>
namespace epb4live {
inline constexpr std::string_view GENESIS="00000000d2cdbb180eaa2dacdf93f769665ad42c17f95dab995c72e07405cdea";
inline constexpr std::array<uint8_t,32> GENESIS_BYTES{0x00,0x00,0x00,0x00,0xd2,0xcd,0xbb,0x18,0x0e,0xaa,0x2d,0xac,0xdf,0x93,0xf7,0x69,0x66,0x5a,0xd4,0x2c,0x17,0xf9,0x5d,0xab,0x99,0x5c,0x72,0xe0,0x74,0x05,0xcd,0xea};
inline constexpr std::array<uint8_t,32> PROFILE_BYTES{0x03,0x64,0x04,0x23,0x91,0xf4,0x20,0x71,0xb8,0x2e,0x4a,0xab,0x02,0xbd,0xba,0x5c,0x8a,0x0c,0xe9,0x43,0x03,0x1f,0x0d,0x3d,0x02,0xd7,0x05,0xb6,0x68,0x0d,0x83,0x47};
inline constexpr std::string_view MERKLE="3bbc66d16242151b4193219bfeb02bedf64d56280dd1a097735d2d44dd6dc292";
inline constexpr std::string_view STATE="4550425302522103cea0a79aa40a40d1e75567dcb0435292a439e13ae6d0cfad20204e2a0f24e1405221033badc534e2d2849b4a2b06dad683a05b0faf357e371c2a2fab638c678fdcd3c5";
inline constexpr char TIMESTAMP[]="EPBTC GENESIS 0364042391f42071b82e4aab02bdba5c8a0ce943031f0d3d02d705b6680d8347";
inline constexpr uint32_t TIME=1798511867, NONCE=164717608, BITS=0x1d00ffff;
inline constexpr std::string_view POW_LIMIT="00000000ffffffffffffffffffffffffffffffffffffffffffffffffffffffff";
inline constexpr std::array<uint8_t,4> MAGIC{0x35,0x0c,0x9a,0x07};
inline constexpr uint16_t RPC_PORT=39643, P2P_PORT=39644, WIRE_PORT=39645;
inline constexpr char DATADIR[]="epbtc-mainnet-candidate", HRP[]="epb", SELECTOR[]="epbtc-candidate";
inline constexpr uint8_t BASE58_PUBKEY=37, BASE58_SCRIPT=87, BASE58_SECRET=165;
inline constexpr std::array<uint8_t,4> EXT_PUB{0x04,0xe9,0xc4,0x24}, EXT_SECRET{0x04,0xe9,0xc4,0x25};
}
