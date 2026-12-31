# EPBTC — código fuente de referencia CP33
**Ensayo privado sin valor.** Este archivo es una consolidación de fuentes, no un paquete binario ni una red lanzada. Contiene las fuentes originales fijadas (Bitcoin Core v32.1 y BPQA 0.2.0), parches EPBTC, implementación Rust y Cargo.lock, scripts, contratos, documentación, pruebas, herramientas de empaquetado, licencias y documentos públicos de ensayo. No contiene las credenciales reales ni claves de producción.

- Bitcoin Core conserva MIT; BPQA y sidecar GPL-3.0-only. Consultar COPYING, LICENSES, licencias de crate y archivos de avisos individuales. No sustituir avisos.
- Rust: versión fijada en epb-sidecar/rust-toolchain.toml. El caché de fuentes de paquetes incluye los 69 crates realmente resueltos para Linux x86_64, comprobados con Cargo.lock; dos dependencias ajenas al objetivo no se incluyen. No se incluye el compilador. Resolución de metadatos Linux offline comprobada, no compilación completa desde este archivo.
- C++: usar compilador C++20 compatible, CMake, Ninja, Python 3, make, patch, unzip y toolchain depends de Bitcoin. Las recipes de depends incluyen versiones/hashes de los insumos externos. No se incluyen las descargas externas de depends ni los compiladores (aprovisionarlos en un entorno con conectividad o desde un caché verificado).
- Verificar SOURCE_SHA256SUMS antes de trabajar. Los hashes por sí mismos no autentican al autor; comprobar el SHA-256 externo por un canal confiable.

## Reconstrucción de fuentes (sin compilación ni minería)
    sha256sum -c SOURCE_SHA256SUMS
    bash scripts/reconstruct-phase6c.sh "$PWD/reconstructed-source"

## Compilar candidato de ensayo
En un directorio de trabajo separado, preparar previamente Rust fijado y las herramientas C++. Tras verificar la fuente:
    export CARGO_HOME="$PWD/cargo-cache"
    cargo metadata --manifest-path epb-sidecar/Cargo.toml --locked --offline --filter-platform x86_64-unknown-linux-gnu --features epb5-rehearsal --format-version 1
    bash scripts/build-phase5b.sh
    cp -a .build/phase5b/bin distribution/phase5b/
    mkdir -p upstream/bitcoin-core
    tar -xzf sources/bitcoin-core-v32.1.tar.gz --strip-components=1 -C upstream/bitcoin-core
    make -C upstream/bitcoin-core/depends -j3 NO_QT=1 NO_USDT=1 LOG=1
    export EPB_DEPENDS_TOOLCHAIN="$(find "$PWD/upstream/bitcoin-core/depends" -mindepth 2 -maxdepth 2 -name toolchain.cmake -print -quit)"
    bash scripts/build-phase5c.sh
    bash scripts/build-phase6b-discovery.sh

Las herramientas existentes generan candidatos en .build, no sustituyen los binarios ensayados. Los scripts de empaquetado pueden trabajar con binarios locales verificados, pero no se debe distribuir una recompilación como si fuera el CP32 original byte a byte. El instalador oficial de ensayo CP33 se construyó desde los binarios exactos preservados en el checkpoint 33, no desde una nueva compilación. Ver instrucciones del checkpoint y distribution/phase6c/LEEME.md.

No lanzar red pública utilizando este perfil. No se promete invulnerabilidad cuántica, reproducibilidad binaria ni una firma definitiva de distribución. No usar fondos. La etapa 7 incluye identidad, modo de red pública y minado del génesis definitivo por el creador.
