#!/usr/bin/env python3
"""Create canonical candidate profile and deterministic generated constants."""
from pathlib import Path
import hashlib,json
r=Path(__file__).resolve().parents[1]
rat=(r/'spec/phase4-economic-ratification.json').read_bytes()
e=json.loads(rat)
p={'schema':'epb-private-testnet-profile-v1','network':'EPBTC-PRIVATE-TESTNET-CP22','public_launch':False,'value':False,'core_chain_selector':'regtest','policy_ratification_sha256':hashlib.sha256(rat).hexdigest(),'ratified_option_sha256':e['draft_option_sha256'],'economics':e['economic'],
'network_parameters':{'magic':'e7504322','rpc_port':29643,'p2p_port':29644,'datadir':'epb-private-testnet-cp22','bech32_hrp':'epbtest','base58_pubkey':96,'base58_script':116,'base58_secret':232,'ext_pub':'04e9c422','ext_secret':'04e9c423','dns_seeds':[],'fixed_seeds':[]},
'consensus':{'pow':'sha256d','pow_limit':'7fffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff','genesis_bits':'207fffff','target_spacing_seconds':600,'target_timespan_seconds':1209600,'retarget_interval':2016,'retarget_clamp':[0.25,4],'retarget_arithmetic':'exact floor(target*elapsed/timespan), cap at pow limit; overflow-safe for high test limit','allow_min_difficulty_exception':False,'no_retarget':False,'bip94':False,'maturity_blocks':100,'bip34_height':1,'bip65_height':1,'bip66_height':1,'csv_height':1,'segwit_height':0,'testdummy':'never-active','activation_overrides':False,'pruning':False,'snapshots':False},
'authorization':{'creation_start':1,'creation_end_exclusive':None,'suites':[{'id':1,'classical':'Ed25519','pq':'ML-DSA-65','pq_public_bytes':1952,'pq_signature_bytes':3309},{'id':2,'classical':'Ed25519','pq':'SLH-DSA-SHAKE-128f','pq_public_bytes':32,'pq_signature_bytes':17088},{'id':3,'classical':'Ed25519','pq':'ML-DSA-87','pq_public_bytes':2592,'pq_signature_bytes':4627}],'retirement':'none-in-candidate; changes require compatible consensus adoption, continuity and review','old_outputs':'historical suite remains verifiable','initial_identity_suite':3,'custodian_designation_last_inclusion':420479,'carrier_end_exclusive':420481,'recovery':'no master key; backup/rotation only pending review'},
'transport':{'version':1,'suite':1,'epoch':1,'scope':'exact genesis and this profile hash','identity':['Ed25519','ML-DSA-65'],'kem':['DHKEM-X25519-HKDF-SHA256','ML-KEM-768'],'kdf':'HKDF-SHA256','aead':'ChaCha20-Poly1305','negotiation_fallback':False,'peer_keys':'pinned local public credentials','enforcement':'mandatory within bridge only; raw Core P2P is NOT yet prohibited; 4D deployment review'},
'genesis':{'time':1766707202,'version':1,'reward_polym':0,'timestamp_prefix':'EPBTC TESTNET CP22 ','initial_keys':'PUBLIC TEST FIXTURES distinct from CP21; no value','state_proof':'hybrid proof of possession for each of 3 credentials over profile hash, state, role index'}}
b=json.dumps(p,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()
f=r/'spec/phase4c-testnet-profile.json';f.write_bytes(b+b'\n')
digest=hashlib.sha256(b).hexdigest()
q=r/'reference/phase4'
(q/'testnet_profile_string.in').write_text('"'+digest+'"\n')
print(digest)
