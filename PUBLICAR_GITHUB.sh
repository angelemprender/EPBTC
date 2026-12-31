#!/usr/bin/env bash
# Publication only. Does not install or start any EPBTC software.
set -Eeuo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
umask 077
for cmd in git gh python3 sha256sum; do
  command -v "$cmd" >/dev/null || { printf 'Falta %s. Instálalo primero.\n' "$cmd" >&2; exit 1; }
done
MANIFEST=SHA256SUMS_REPOSITORIO
TAG=v1.0.0-rc1-cp51
RELEASE_DIR=release/linux-amd64
python3 - "$MANIFEST" <<'PY'
from pathlib import Path
import sys, hashlib, re
m=Path(sys.argv[1]); expected={}
for line in m.read_text().splitlines():
 match=re.fullmatch(r"([a-f0-9]{64})  (.+)",line)
 if not match:raise SystemExit("Manifiesto inválido")
 h,n=match.groups();p=Path(n)
 if p.is_absolute() or ".." in p.parts or n in expected or not p.is_file() or p.is_symlink():
  raise SystemExit("Ruta no permitida en manifiesto")
 with p.open("rb") as f:actual=hashlib.file_digest(f,"sha256").hexdigest()
 if actual!=h:raise SystemExit("Hash incorrecto: "+n)
 expected[n]=h
# A root .git is allowed only for resuming publication; never stage unlisted files.
actual={p.as_posix() for p in Path(".").rglob("*") if p.is_file() and ".git" not in p.parts}
if actual!=set(expected)|{m.as_posix()}:raise SystemExit("Hay archivos adicionales o faltantes. Usa la carpeta recién extraída del ZIP.")
print("PASS: inventario exacto e integridad del repositorio:",len(expected),"archivos")
PY
(cd "$RELEASE_DIR" && sha256sum -c SHA256SUMS)
if [[ "${1:-}" == "--check" ]]; then exit 0; fi
if ! gh auth status --hostname github.com >/dev/null 2>&1; then
  echo "Autoriza GitHub en tu navegador. No pegues claves ni tokens en el chat."
  gh auth login --hostname github.com --git-protocol https --web
fi
login="$(gh api user --jq .login)"
uid="$(gh api user --jq .id)"
echo "Cuenta autenticada: $login"
echo "Organizaciones accesibles (si existen):"
gh api user/orgs --paginate --jq '.[].login' || true
read -rp "Propietario oficial (usuario u organización de ANGEL EMPRENDER): " owner
[[ "$owner" =~ ^[a-zA-Z0-9]([a-zA-Z0-9-]{0,38})$ ]] || { echo "Nombre inválido."; exit 1; }
repo="$owner/EPBTC"
remote="https://github.com/$repo.git"
echo "Destino PÚBLICO: https://github.com/$repo"
echo "Release: $TAG. No se inicia la red ni la minería."
read -rp "Escribe PUBLICAR para confirmar la publicación: " confirmation
[[ "$confirmation" == PUBLICAR ]] || { echo "Cancelado sin publicar."; exit 0; }
if [[ ! -d .git ]]; then
  git init -b main
  git config --local user.name "$login"
  git config --local user.email "${uid}+${login}@users.noreply.github.com"
  python3 - "$MANIFEST" <<'PY' | git add -f --pathspec-from-file=- --pathspec-file-nul
import pathlib,sys
m=pathlib.Path(sys.argv[1])
for line in m.read_text().splitlines():sys.stdout.buffer.write(line.split("  ",1)[1].encode()+b"\0")
sys.stdout.buffer.write(m.as_posix().encode()+b"\0")
PY
  git commit -m "EPBTC CP51: código, distribución Linux y evidencias de laboratorio"
else
  git diff --quiet && git diff --cached --quiet || { echo "El repositorio local tiene cambios; no se publicarán."; exit 1; }
  # Confirm exact match to the curated manifest (including ignored tracked files).
  python3 - "$MANIFEST" <<'PY'
import pathlib,subprocess,sys
m=pathlib.Path(sys.argv[1])
expected={x.split("  ",1)[1] for x in m.read_text().splitlines()}|{m.as_posix()}
tracked={x.decode() for x in subprocess.check_output(["git","ls-files","-z"]).split(b"\0") if x}
if tracked!=expected: raise SystemExit("Git contiene rutas distintas del inventario")
PY
fi
commit="$(git rev-parse HEAD)"
# Never overwrite a repository or remote branch. A retry may only reuse our exact commit.
if gh repo view "$repo" >/dev/null 2>&1; then
  is_public="$(gh repo view "$repo" --json visibility --jq .visibility)"
  [[ "$is_public" == PUBLIC ]] || { echo "El repositorio existente no es público. Se detiene."; exit 1; }
  if git remote get-url origin >/dev/null 2>&1; then
    [[ "$(git remote get-url origin)" == "$remote" ]] || { echo "Origin diferente."; exit 1; }
  else
    echo "El repositorio ya existe y no fue creado desde esta copia. No se modifica."
    exit 1
  fi
  remote_commit="$(git -c credential.helper= -c 'credential.helper=!gh auth git-credential' ls-remote origin refs/heads/main | cut -f1)"
  [[ -z "$remote_commit" || "$remote_commit" == "$commit" ]] || { echo "El remoto contiene otra versión. No se sobrescribe."; exit 1; }
else
  if git remote get-url origin >/dev/null 2>&1; then
    echo "Origin existente no verificable. Se detiene."
    exit 1
  fi
  gh repo create "$repo" --public --source=. --remote=origin --description "Evolutionary Polymorphic Bitcoin — CP51 software and laboratory evidence; no public network launch"
  # Set explicit HTTPS remote without credentials even if gh prefers SSH.
  git remote set-url origin "$remote"
fi
git -c credential.helper= -c 'credential.helper=!gh auth git-credential' push -u origin main
if gh release view "$TAG" --repo "$repo" >/dev/null 2>&1; then
  echo "El release ya existe. No se reemplazan archivos. Verifica sus huellas en GitHub."
  gh release view "$TAG" --repo "$repo" --json url --jq .url
  exit 0
fi
gh release create "$TAG" \
  "$RELEASE_DIR/EPBTC_NODE_LINUX.deb" \
  "$RELEASE_DIR/EPBTC_WALLET_LINUX.deb" \
  "$RELEASE_DIR/EPBTC_WALLET_FINAL_FUENTES.zip" \
  "$RELEASE_DIR/EPBTC_PAQUETES_RESULTADOS.json" \
  "$RELEASE_DIR/EVIDENCIA_WALLET.md" \
  "$RELEASE_DIR/LEEME.md" \
  "$RELEASE_DIR/README_EN.md" \
  "$RELEASE_DIR/SHA256SUMS" \
  --repo "$repo" --target "$commit" --prerelease --title "EPBTC CP51 — Linux AMD64" \
  --notes "Distribución candidata de software. Paquetes originales verificados. No es activación de la red. Windows WSL2 y conexión pública pendientes. Consulte README y SHA256SUMS."
echo "REPOSITORIO: https://github.com/$repo"
echo "RELEASE: https://github.com/$repo/releases/tag/$TAG"
echo "DESCARGA FIJA: https://github.com/$repo/releases/download/$TAG/"
echo "Red y minería no iniciadas."
