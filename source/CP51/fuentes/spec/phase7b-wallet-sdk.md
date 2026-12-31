# 7B — wallet / SDK (CP35)
Scope: independent EPBTC rehearsal network with established CP34 chain and consensus.
No changes to Bitcoin Core, monetary rules, transport or explorer code.
No public launch, real coins, definitive keys, final genesis or investor solicitation.
Rust signer communicates by process pipes and canonical EPB3 requests, not FFI.
Public commitments independently recomputed by SDK. Only v2 protected outputs;
one wallet identity per spend, confirmed mature inputs; 16-input and two-output
limit, integer Polym, explicit fees, change, snapshot recheck, Core testmempoolaccept,
explicit broadcast approval. SDK source and documentation are in distribution/phase7b.
All three suites selectable while supported by the rehearsal consensus;
a migration is a signed transfer to a different suite's new identity. No automatic
upgrade of already-created UTXOs; no claim of quantified future quantum resistance.
Local encrypted wallet uses GnuPG + symmetric password, not mnemonic; keep private
backup of both files. Native GnuPG and consensus integration is still pending on
Mint, due unavailable AF_UNIX in the development sandbox. The CLI is a single-user
reference interface, not a GUI/mobile wallet or production key store. 5A financial
role compatibility: raw disposable envelope validation passed for roles 01/02;
authority role 03 refused. Not exercised with actual vault or spending.
7B offline self-test 18/18 checks passed. Additional role compatibility 3/3.
Native test script includes vault recovery, protected mining, balance, signed send,
reverse send with different suite, and explorer query. Results are exported
without keys or node state. 7A Mint result preserved: 13/13, native PASS, Internet
not tested. No need to repeat 7A offline tests. Stage 7C will test across actual nodes
and networks; stage 7D will evaluate migration and crypto claims; stage 7E is reserved
for sealing and the user's definitive genesis decision.
