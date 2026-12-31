#!/usr/bin/env python3
"""Derive private CP22 testnet genesis from PUBLIC deterministic test state, no real keys."""
from pathlib import Path
import hashlib,json,struct
root=Path(__file__).resolve().parents[1]
raw=json.loads((root/'evidence/phase4c/initial-public.json').read_text())
state=bytes.fromhex(raw['state']);assert len(state)==400 and state[:5]==b'EPBS\x01'
profile_bytes=(root/'spec/phase4c-testnet-profile.json').read_bytes().rstrip(b'\n')
profile=json.loads(profile_bytes);ph=hashlib.sha256(profile_bytes).hexdigest()
proof=json.loads((root/'evidence/phase4c/genesis-possession.json').read_text())
assert proof['profile']==ph and proof['state']==state.hex()
timestamp=(profile['genesis']['timestamp_prefix']+ph).encode()
def compact(n):
 return bytes([n]) if n<253 else b'\xfd'+struct.pack('<H',n)
def hash256(x):return hashlib.sha256(hashlib.sha256(x).digest()).digest()
script=b'\x04\xff\xff\x00\x1d\x01\x04'+(bytes([len(timestamp)]) if len(timestamp)<=75 else b'\x4c'+bytes([len(timestamp)]))+timestamp
output=b'\x6a\x4d'+struct.pack('<H',len(state))+state
tx=struct.pack('<i',1)+b'\x01'+b'\x00'*32+b'\xff'*4+compact(len(script))+script+b'\xff'*4+b'\x01'+b'\x00'*8+compact(len(output))+output+b'\x00'*4
merkle=hash256(tx)
time=profile['genesis']['time'];bits=0x207fffff;target=0x7fffff << (8*(0x20-3))
for nonce in range(100000):
 header=struct.pack('<i',1)+b'\x00'*32+merkle+struct.pack('<III',time,bits,nonce)
 h=hash256(header)
 if int.from_bytes(h,'little')<=target:break
else:raise RuntimeError('no nonce')
genesis=h[::-1].hex()
result={'genesis':genesis,'profile':ph,'merkle':merkle[::-1].hex(),'time':time,'nonce':nonce,'bits':hex(bits),'timestamp':timestamp.decode(),'state':state.hex(),'warning':'PUBLIC TEST KEYS; private testnet candidate only'}
(root/'evidence/phase4c/genesis.json').write_text(json.dumps(result,indent=2)+'\n')
p=root/'reference/phase4'
(p/'testnet_identity.hpp').write_text('#pragma once\n#include <array>\n#include <cstdint>\n#include <string_view>\nnamespace epb4live {\ninline constexpr std::string_view GENESIS="'+genesis+'";\ninline constexpr std::array<uint8_t,32> GENESIS_BYTES{'+','.join('0x'+genesis[i:i+2] for i in range(0,64,2))+'};\ninline constexpr std::array<uint8_t,32> PROFILE_BYTES{'+','.join('0x'+ph[i:i+2] for i in range(0,64,2))+'};\ninline constexpr std::string_view MERKLE="'+result['merkle']+'";\ninline constexpr std::string_view STATE="'+state.hex()+'";\ninline constexpr char TIMESTAMP[]="'+timestamp.decode()+'";\ninline constexpr uint32_t TIME='+str(time)+', NONCE='+str(nonce)+';\n}\n')
(p/'testnet_genesis_array.in').write_text('['+','.join('0x'+genesis[i:i+2] for i in range(0,64,2))+']\n')
(p/'testnet_genesis_string.in').write_text('"'+genesis+'"\n')
print(genesis)
