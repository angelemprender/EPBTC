# EPBTC — CP51 distribution
Evolutionary Polymorphic Bitcoin · Linux AMD64 (x86-64) · Windows through WSL2

**Laboratory candidate, not a public network launch.**
Node package: `1.0.0~rc1+cp51`; Wallet package: `1.0.0~rc1+cp51.wallet2`.

## Distribution assembly (original operator only)
The original operator has the previously generated
`EPBTC_INSTALADORES_CP51/EPBTC_NODE_LINUX.deb` and its original SHA256SUMS
in the project folder, and `~/EPBTC_CP51_RUNTIME` on Linux Mint.
Extract the kit, verify its SHA256SUMS, and run
`python3 EPBTC_DISTRIBUCION_KIT/GENERAR_DISTRIBUCION.py` from the project
folder as a normal user. Python 3.11+ and dpkg-deb are required.
The generator validates the original Node DEB against the original manifest,
runtime, pinned public identity and native probe; it copies both approved
packages byte-for-byte and checks the output archive. It creates
`EPBTC_DISTRIBUCION_CP51/` and `EPBTC_DISTRIBUCION_CP51.zip`.
It does not install, start or stop anything and does not overwrite an existing
output. It never copies chain data, user wallets or personal recovery files.
The existing installation does not require reinstalling. Do not archive the
entire project folder, which may contain private recovery material.

## Installation on Linux Mint 22 / Ubuntu 24.04 (AMD64)
Extract the completed distribution ZIP in your Linux HOME, enter the
extracted directory, and run:

```bash
sha256sum -c SHA256SUMS
sudo apt install ./EPBTC_NODE_LINUX.deb ./EPBTC_WALLET_LINUX.deb
epbtc verify
```

APT may download standard system dependencies. The packages do not set up
an automatic service, create identities or start mining. Only start and
operate the software as your normal user, not as root. If replacing an
older running Node installation, stop its supervisor and manual miner
first. For a Wallet-only update, close the Wallet window; the Node may
remain running. A SHA-256 manifest checks integrity against the supplied
manifest, not independent publisher authentication. Use a trusted source.

## Running the node and Wallet
New node only:
```bash
epbtc init "$HOME/.epbtc-candidate"
epbtc run "$HOME/.epbtc-candidate"
```
In another terminal:
```bash
epbtc status "$HOME/.epbtc-candidate"
epbtc-wallet --node "$HOME/.epbtc-candidate"
```
For an existing node use its existing data directory, without init.
Never use two supervisors on the same data directory. Stop a supervisor
with Ctrl+C in its terminal. The historic `epbtc wallet-gui` command
opens the previous interface; use `epbtc-wallet` for the updated Wallet.
Choose English or Spanish in Settings.

A new node starts from the fixed genesis. The packages do not contain
previously mined blocks. CP51 has no DNS or fixed seeds and no open
automatic discovery; explicitly configured authenticated peers are
necessary to synchronize with an existing chain (up to eight configured
routes). Public Internet connectivity was deferred; do not expose ports
for this laboratory installation.

The miner is already included with the Node. It requires a running node
and a valid public payout address distinct from the fixed economic
addresses, and does not need its private key for mining.
Inspect options using `epbtc mine --help`; actual mining requires explicit
confirmation, target block count or height and threads. Installation
never starts it.

## Wallet recovery
Create wallet; its encrypted local identity and automatic recovery TXT
are stored under `~/.local/share/epbtc-wallet/` (identities/ and recovery/).
For existing identities, authorize the recovery code/export to create
their TXT the first time. The TXT includes public information,
pseudonym and encrypted recovery code, not plaintext private keys or the
password. Keep a copy outside the computer and the password separately.
Do not publish the TXT or vault.

To restore, open **Import wallet > From the network > Load recovery TXT**
(or the equivalent translated labels). Load the file, provide its recovery
password and confirm the same public address. The cryptographic identity
is recovered and checked locally; the node provides balances. The
blockchain cannot restore lost private keys or passwords.
Select an existing identity rather than overwrite it.
Wallet information > View private keys requires confirmation and password;
never share screenshots or the displayed secrets. The updated Wallet
uses local BPQA queries; its transaction history is limited. Read the
Wallet documentation in the accompanying source ZIP for additional details.

## Windows x64 through WSL2 (same Linux packages)
WSL2 with compatible WSLg is required for the graphical application.
Windows 11 is recommended. EPBTC itself has not been tested on Windows,
WSL2 or WSLg. No native Windows EXE is supplied.

In administrator PowerShell:
```powershell
wsl --list --online
wsl --install -d Ubuntu-24.04
```
Check the distribution name in the list. Restart Windows if requested,
open Ubuntu and create a Linux user. Verify version 2 in PowerShell with
`wsl --list --verbose`. If necessary use
`wsl --set-version Ubuntu-24.04 2` and `wsl --update`.
From Ubuntu use `explorer.exe .` to open its HOME in Windows Explorer.
Copy the complete distribution ZIP there, extract it (install unzip if
needed), and follow the Linux installation and running instructions.
Keep private keys, databases and sockets in the Linux HOME, not /mnt/c.
In the absence of WSLg, the original CLI (`epbtc wallet --help`) remains
an alternative, but does not automatically replace managed GUI wallet data.
No public networking setup or validation is included.

Official WSL documentation:
- https://learn.microsoft.com/windows/wsl/install
- https://learn.microsoft.com/windows/wsl/tutorials/gui-apps
- https://learn.microsoft.com/windows/wsl/filesystems

## Scope and evidence
The operator confirmed eight Linux Mint Wallet functional checks including
recovery in an empty storage environment. The recovered identity had a zero
balance, so a spend using the restored identity was not tested.
The previously approved Wallet DEB passed 20 automated checks and is
unchanged. This assembly performs packaging verification only; it does not
test public internet connectivity, Windows, new transactions or mining,
nor certify quantum resistance or production security.
The original Node-internal README may describe the previous Wallet;
this updated guide supersedes those installation instructions.

Genesis: `00000000d2cdbb180eaa2dacdf93f769665ad42c17f95dab995c72e07405cdea`.
Profile: `0364042391f42071b82e4aab02bdba5c8a0ce943031f0d3d02d705b6680d8347`.

Wallet source overlay, build script, notices and tests are included.
The complete corresponding Node source (modified Bitcoin Core and CP51
Rust/BPQA), applicable notices and build instructions are not bundled by
this assembly; retain the source checkpoints and arrange compliant source
distribution before redistributing binaries publicly. No private identity
or recovery file belongs in the distribution.
