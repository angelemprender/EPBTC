#!/usr/bin/env python3
"""Derive private regtest genesis from PUBLIC deterministic test state, no real keys."""
from pathlib import Path
import hashlib,json,struct
root=Path(__file__).resolve().parents[1]
raw=json.loads((root/'evidence/phase4b3b/initial-public.json').read_text())
state=bytes.fromhex(raw['state']);assert len(state)==400 and state[:5]==b'EPBS\x01'
timestamp=b'EPB CP21 PRIVATE REGTEST PUBLIC TEST KEYS NO VALUE'
def compact(n):
 return bytes([n]) if n<253 else b'\xfd'+struct.pack('<H',n)
def hash256(x):return hashlib.sha256(hashlib.sha256(x).digest()).digest()
script=b'\x04\xff\xff\x00\x1d\x01\x04'+bytes([len(timestamp)])+timestamp
output=b'\x6a\x4d'+struct.pack('<H',len(state))+state
tx=struct.pack('<i',1)+b'\x01'+b'\x00'*32+b'\xff'*4+compact(len(script))+script+b'\xff'*4+b'\x01'+b'\x00'*8+compact(len(output))+output+b'\x00'*4
merkle=hash256(tx)
time=1766707201;bits=0x207fffff;target=0x7fffff << (8*(0x20-3))
for nonce in range(100000):
 header=struct.pack('<i',1)+b'\x00'*32+merkle+struct.pack('<III',time,bits,nonce)
 h=hash256(header)
 if int.from_bytes(h,'little')<=target:break
else:raise RuntimeError('no nonce')
genesis=h[::-1].hex()
result={'genesis':genesis,'merkle':merkle[::-1].hex(),'time':time,'nonce':nonce,'bits':hex(bits),'timestamp':timestamp.decode(),'state':state.hex(),'warning':'PUBLIC TEST KEYS; private regtest only'}
(root/'evidence/phase4b3b/genesis.json').write_text(json.dumps(result,indent=2)+'\n')
p=root/'reference/phase4'
(p/'regtest_identity.hpp').write_text('#pragma once\n#include <array>\n#include <cstdint>\n#include <string_view>\nnamespace epb4live {\ninline constexpr std::string_view GENESIS="'+genesis+'";\ninline constexpr std::array<uint8_t,32> GENESIS_BYTES{'+','.join('0x'+genesis[i:i+2] for i in range(0,64,2))+'};\ninline constexpr std::string_view MERKLE="'+result['merkle']+'";\ninline constexpr std::string_view STATE="'+state.hex()+'";\ninline constexpr char TIMESTAMP[]="'+timestamp.decode()+'";\ninline constexpr uint32_t TIME='+str(time)+', NONCE='+str(nonce)+';\n}\n')
(p/'regtest_genesis_array.in').write_text('['+','.join('0x'+genesis[i:i+2] for i in range(0,64,2))+']\n')
(p/'regtest_genesis_string.in').write_text('"'+genesis+'"\n')
print(genesis)
