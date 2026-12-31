#!/usr/bin/env bash
# Restore pinned source bundles and apply the EPB-only candidate patch. Never overwrite a tree.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
sha256sum -c evidence/source-bundles-sha256.txt
mkdir -p upstream
TMP=$(mktemp -d "$ROOT/upstream/.restore.XXXXXX")
trap 'rm -rf "$TMP"' EXIT
if [[ ! -d upstream/bitcoin-core ]]; then
    tar -xzf sources/bitcoin-core-v32.1.tar.gz -C "$TMP"
    mv "$TMP/bitcoin-core" upstream/bitcoin-core
fi
if [[ ! -d upstream/bpqa ]]; then
    unzip -q sources/bpqa-project-v0.2.0.zip -d "$TMP"
    mv "$TMP/bpqa-project" upstream/bpqa
fi
(cd upstream/bpqa && sha256sum -c SOURCE_MANIFEST.sha256)
if [[ ! -d upstream/epb-core-lab ]]; then
    mkdir "$TMP/epb-core-lab"
    tar -xzf sources/bitcoin-core-v32.1.tar.gz --strip-components=1 -C "$TMP/epb-core-lab"
    (cd "$TMP/epb-core-lab"; patch --batch --forward -p1 < "$ROOT/patches/epb-core-lab.patch")
    mv "$TMP/epb-core-lab" upstream/epb-core-lab
else
    # Verify the candidate patch is already applied, rather than applying twice.
    (cd upstream/epb-core-lab; patch --dry-run --batch -R -p1 < "$ROOT/patches/epb-core-lab.patch")
fi
