#!/usr/bin/env python3
"""Generate build constants from a validated, PUBLIC, non-production 5B rehearsal."""
import argparse,json,pathlib,sys
R=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(R/'distribution/phase5b'))
import genesis as G

def arr(h):
    return ",".join("0x"+h[i:i+2] for i in range(0,len(h),2))
def make(public,cpp,rust):
    G.check_hashes()
    if set(x.name for x in public.iterdir())!=G.PUBLIC_FILES:
        raise ValueError("unexpected public bundle files")
    p,g=G.verify_directory(public)
    if (p["purpose"]!="rehearsal" or p["public_launch"] is not False or p["value"] is not False
        or p["consensus"]["genesis_bits"]!="207fffff" or p["core_chain_selector"]!="epbtc-candidate"):
        raise ValueError("5C cannot compile any deployment or real genesis")
    n=p["network_parameters"]
    if n["dns_seeds"] or n["fixed_seeds"] or g["reward_polym"]!=0:
        raise ValueError("not a closed rehearsal")
    render(p,g,cpp,rust)

def render(p,g,cpp,rust):
    n=p["network_parameters"]
    candidate=p["purpose"]=="deployment-candidate"
    cpp.parent.mkdir(parents=True,exist_ok=True)
    cpp.write_text(f"""// Generated from the verified public ceremony. Scope: {p["purpose"]}.
{("#define EPB_DEPLOYMENT_CANDIDATE 1" if candidate else "")}
#pragma once
#include <array>
#include <cstdint>
#include <string_view>
namespace epb4live {{
inline constexpr std::string_view GENESIS="{g['genesis']}";
inline constexpr std::array<uint8_t,32> GENESIS_BYTES{{{arr(g['genesis'])}}};
inline constexpr std::array<uint8_t,32> PROFILE_BYTES{{{arr(g['profile'])}}};
inline constexpr std::string_view MERKLE="{g['merkle']}";
inline constexpr std::string_view STATE="{g['state']}";
inline constexpr char TIMESTAMP[]="{g['timestamp']}";
inline constexpr uint32_t TIME={g['time']}, NONCE={g['nonce']}, BITS=0x{g['bits']};
inline constexpr std::string_view POW_LIMIT="{p['consensus']['pow_limit']}";
inline constexpr std::array<uint8_t,4> MAGIC{{{arr(n['magic'])}}};
inline constexpr uint16_t RPC_PORT={n['rpc_port']}, P2P_PORT={n['p2p_port']}, WIRE_PORT={n['wire_port']};
inline constexpr char DATADIR[]="{n['datadir']}", HRP[]="{n['bech32_hrp']}", SELECTOR[]="{p['core_chain_selector']}";
inline constexpr uint8_t BASE58_PUBKEY={n['base58_pubkey']}, BASE58_SCRIPT={n['base58_script']}, BASE58_SECRET={n['base58_secret']};
inline constexpr std::array<uint8_t,4> EXT_PUB{{{arr(n['ext_pub'])}}}, EXT_SECRET{{{arr(n['ext_secret'])}}};
}}
""")
    rust.mkdir(parents=True,exist_ok=True)
    for name,value in (("genesis_string.in",json.dumps(g["genesis"])),("profile_string.in",json.dumps(g["profile"])),("genesis_array.in","["+arr(g["genesis"])+"]"),("p2p_port.in",str(n["p2p_port"]))):
        (rust/name).write_text(value+"\n")
    print("Verified profile:",g["genesis"],g["profile"])
if __name__=="__main__":
    a=argparse.ArgumentParser();a.add_argument("--public",type=pathlib.Path,required=True);a.add_argument("--cpp",type=pathlib.Path,required=True);a.add_argument("--rust",type=pathlib.Path,required=True);args=a.parse_args()
    make(args.public,args.cpp,args.rust)
