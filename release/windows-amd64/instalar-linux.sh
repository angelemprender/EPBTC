#!/bin/bash
set -euo pipefail
umask 077
node_sha=cc93b7c6c1a47a0739f9b2b061585e4ec1adb2ebd33fb3c219007553358bc3b7
wallet_sha=865c01587551a96cf757ba3d7d0f31450a28c653f5705c3f35a05a4e93748837
node_version='1.0.0~rc1+cp51'
wallet_version='1.0.0~rc1+cp51.wallet2'
provision_tag='EPBTC-WINDOWS-CP51-v1'
fail() { printf 'ERROR: %s\n' "$*" >&2; exit 1; }
if [[ "${1:-}" == "--gui-test" ]]; then
  [[ "$(id -un)" == epbtc && "$(id -u)" != 0 ]] || fail 'Expected non-root EPBTC user'
  [[ -n "${DISPLAY:-}" ]] || fail 'WSLg DISPLAY is not available'
  timeout 30s /usr/bin/python3 -c 'import tkinter as tk; r=tk.Tk(); r.withdraw(); r.update(); r.destroy(); print("PASS: WSLg Tk display")'
  /usr/bin/epbtc-wallet --help
  echo 'PASS: wallet launcher and graphical toolkit'
  exit 0
fi
[[ "$#" == 1 && "$(id -u)" == 0 ]] || fail 'Expected root and package directory'
. /etc/os-release
[[ "$ID" == ubuntu && "$VERSION_ID" == 24.04 && "$(dpkg --print-architecture)" == amd64 ]] || fail 'Requires Ubuntu 24.04 AMD64'
# Never initialize or modify an existing unrelated distribution.
[[ -f /etc/epbtc-windows-provisioned && ! -L /etc/epbtc-windows-provisioned ]] || fail 'Dedicated provisioning marker absent'
[[ "$(cat /etc/epbtc-windows-provisioned)" == "$provision_tag" ]] || fail 'Wrong provisioning marker'
[[ "$(getent passwd epbtc | cut -d: -f6)" == /home/epbtc && "$(id -u epbtc)" -ge 1000 ]] || fail 'Dedicated non-root user absent'
[[ -d /home/epbtc && ! -L /home/epbtc && "$(stat -c %u /home/epbtc)" == "$(id -u epbtc)" ]] || fail 'Unexpected home'
chmod 700 /home/epbtc
# Refuse to replace newer/different user packages; allow safe reruns.
check_existing() {
  local p="$1" want="$2" have
  have=$(dpkg-query -W -f='${Version}' "$p" 2>/dev/null || true)
  [[ -z "$have" || "$have" == "$want" ]] || fail "Existing $p version differs: $have"
}
check_existing epbtc-node "$node_version"
check_existing epbtc-wallet "$wallet_version"
# Copy verified packages into private, Linux-native temporary storage.
tmp=$(mktemp -d /var/tmp/epbtc-install.XXXXXXXX)
trap 'rm -rf -- "$tmp"' EXIT
chmod 755 "$tmp"
install -m 0644 -- "$1/EPBTC_NODE_LINUX.deb" "$tmp/EPBTC_NODE_LINUX.deb"
install -m 0644 -- "$1/EPBTC_WALLET_LINUX.deb" "$tmp/EPBTC_WALLET_LINUX.deb"
(
  cd "$tmp"
  printf '%s  %s\n' "$node_sha" EPBTC_NODE_LINUX.deb "$wallet_sha" EPBTC_WALLET_LINUX.deb | sha256sum -c -
)
[[ "$(dpkg-deb -f "$tmp/EPBTC_NODE_LINUX.deb" Package)" == epbtc-node &&
   "$(dpkg-deb -f "$tmp/EPBTC_NODE_LINUX.deb" Version)" == "$node_version" &&
   "$(dpkg-deb -f "$tmp/EPBTC_WALLET_LINUX.deb" Package)" == epbtc-wallet &&
   "$(dpkg-deb -f "$tmp/EPBTC_WALLET_LINUX.deb" Version)" == "$wallet_version" ]] || fail 'Package metadata mismatch'
export DEBIAN_FRONTEND=noninteractive
apt-get -o Acquire::Retries=3 update
apt-get -o Acquire::Retries=3 -o DPkg::Lock::Timeout=120 install -y --no-install-recommends "$tmp/EPBTC_NODE_LINUX.deb" "$tmp/EPBTC_WALLET_LINUX.deb"
[[ "$(dpkg-query -W -f='${Status} ${Version}' epbtc-node)" == "install ok installed $node_version" ]] || fail 'Node package not installed'
[[ "$(dpkg-query -W -f='${Status} ${Version}' epbtc-wallet)" == "install ok installed $wallet_version" ]] || fail 'Wallet package not installed'
runuser -u epbtc -- /usr/bin/epbtc verify
# Local-only manual launchers. No mining, no node startup during setup.
node_launcher=/usr/local/bin/epbtc-windows-node
wallet_launcher=/usr/local/bin/epbtc-windows-wallet
cat > "$tmp/node-launcher" <<'SH'
#!/bin/bash
set -euo pipefail
umask 077
[[ "$(id -un)" == epbtc && "$(id -u)" != 0 ]]
node="$HOME/.epbtc-candidate"
if [[ ! -e "$node" && ! -L "$node" ]]; then
    /usr/bin/epbtc init "$node"
fi
# This release's launcher is intentionally lab-only.
python3 - "$node/node.json" <<'PY'
import json,sys
with open(sys.argv[1],encoding='utf-8') as f:
    cfg=json.load(f)
if cfg.get('public_rehearsal') is not False or cfg.get('peers') != []:
    raise SystemExit('Refusing public or peer-connected launch from the laboratory shortcut.')
PY
exec /usr/bin/epbtc run "$node"
SH
cat > "$tmp/wallet-launcher" <<'SH'
#!/bin/bash
set -euo pipefail
umask 077
[[ "$(id -un)" == epbtc && "$(id -u)" != 0 ]]
node="$HOME/.epbtc-candidate"
if [[ -f "$node/node.json" && ! -L "$node" ]]; then
    exec /usr/bin/epbtc-wallet --node "$node"
fi
exec /usr/bin/epbtc-wallet
SH
for pair in "node-launcher:$node_launcher" "wallet-launcher:$wallet_launcher"; do
  from="${pair%%:*}"; dest="${pair#*:}"
  if [[ -e "$dest" || -L "$dest" ]]; then
    [[ -f "$dest" && ! -L "$dest" ]] && cmp -s "$tmp/$from" "$dest" || fail "Existing launcher differs: $dest"
  else
    install -m 0755 "$tmp/$from" "$dest"
  fi
done
printf 'PASS: packages %s and %s; runtime integrity\n' "$node_version" "$wallet_version"
