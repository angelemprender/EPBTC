"""Independent serialization for the private EPB compatibility candidate only."""
import hashlib, struct, json
T = b'EPB LAB candidate v0 independent research only'
TIME = 1766707200
BITS = 0x207fffff

def dsha(x):return hashlib.sha256(hashlib.sha256(x).digest()).digest()
script = bytes.fromhex('04ffff001d0104') + bytes([len(T)]) + T
tx = struct.pack('<I',1)+b'\x01'+bytes(32)+bytes.fromhex('ffffffff')+bytes([len(script)])+script+bytes.fromhex('ffffffff')+b'\x01'+struct.pack('<q',0)+b'\x01\x6a'+bytes(4)
merkle = dsha(tx)
target=(BITS&0xffffff)<<(8*((BITS>>24)-3))
for nonce in range(2**32):
    header=struct.pack('<I',1)+bytes(32)+merkle+struct.pack('<III', TIME,BITS,nonce)
    digest=dsha(header)
    if int.from_bytes(digest,'little') <= target:
        print(json.dumps({'status':'private regtest candidate, never mainnet','timestamp':T.decode(),'time':TIME,'bits':f'{BITS:08x}','nonce':nonce,'genesis':digest[::-1].hex(),'merkle':merkle[::-1].hex(),'coinbase':tx.hex(),'header':header.hex(),'reward_polym':0},indent=2));break
else:raise RuntimeError('no nonce')
