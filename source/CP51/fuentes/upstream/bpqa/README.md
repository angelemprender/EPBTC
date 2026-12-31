# Arquitectura Bifurcada Postcuántica — BPQA

**Versión 0.2.0 · Especificación experimental BPQA/1 · Rust · GPL-3.0-only**

Base común para conectar, configurar y sustituir proveedores criptográficos clásicos
y postcuánticos. Incluye una especificación independiente del lenguaje y una
implementación de referencia en Rust.

El concepto conserva tres piezas: **armazón**, **módulos** y **política**.
Los contratos y los formatos son las articulaciones de los bloques reconfigurables.

## Qué funciona

- Firmas reales Ed25519, ML-DSA-65 y SLH-DSA-SHAKE-128f.
- Perfiles clásico, doble firma obligatoria y postcuántico.
- Establecimiento de secretos mediante DHKEM(X25519, HKDF-SHA256) y ML-KEM-768.
- Selección explícita de proveedores, sin sustitución automática por otro algoritmo.
- Política recargable con estados activo, solo lectura y deshabilitado.
- Verificación de firmas antiguas por su perfil y sus claves originales.
- Registro de proveedores nuevos sin modificar el motor.
- Formatos versionados, claves públicas identificadas por huella y confianza explícita.
- Ejemplos de aprobación de documentos y verificación de actualizaciones.
- Vector público reproducible y comprobaciones independientes con Python y OpenSSL.

La especificación es propia y experimental. La interoperabilidad demostrada y el uso de
algoritmos estandarizados no equivalen a una auditoría externa ni a certificación FIPS.
Los proveedores postcuánticos seleccionados advierten que carecen de auditoría independiente.

## Empezar

Instalar Rust mediante [rustup](https://rustup.rs/). El proyecto fija Rust 1.100.1;
las dependencias se fijan mediante Cargo.lock.

```bash
cargo build --workspace --locked
cargo test --workspace --all-targets --locked
cargo run -p bpqa-cli -- modules
cargo run -p bpqa-cli -- policy --path policy/default.json
cargo run -p bpqa-cli -- demo --output demo-output
cargo run -p bpqa-cli --example documents
cargo run -p bpqa-cli --example updates
```

Ejecutar desde la raíz del proyecto. La carpeta de salida del demostrador debe ser nueva:
el programa evita sobrescribir archivos. Sus artefactos contienen información pública;
las claves privadas y los secretos compartidos permanecen en memoria y se descartan al salir.

Para verificar un documento del demostrador:

```bash
cargo run -p bpqa-cli -- verify \
  --payload demo-output/document.bin \
  --envelope demo-output/document.dual.signature.json \
  --trust-key demo-output/trusted-public-keys.json \
  --context document.approval/v1 \
  --policy policy/default.json
```

En una aplicación real, la lista de claves de confianza debe llegar por un canal
administrativo o de distribución previamente autenticado.

## Uso del mismo armazón

```rust
use bpqa_cli::{default_engine, prepare_signing_keys};
use bpqa_contracts::Result;

fn main() -> Result<()> {
    let mut emisor = default_engine()?;
    let claves_publicas = prepare_signing_keys(&mut emisor)?;
    let datos = b"Contenido de la aplicacion";
    let firma = emisor.sign(datos, "document.approval/v1")?;

    let mut receptor = default_engine()?;
    for clave in claves_publicas {
        receptor.trust_public_key(clave)?;
    }
    receptor.verify(datos, &firma, "document.approval/v1")?;
    Ok(())
}
```

El paquete bpqa-cli proporciona el ensamblaje de referencia de este ejemplo.
Una aplicación integradora depende de bpqa-core y de los proveedores que seleccione,
y construye su propio registro y sus políticas.

## Política y continuidad

| Archivo | Operaciones nuevas | Información anterior |
|---|---|---|
| policy/classical.json | Ed25519 y DHKEM | Perfiles declarados aceptados |
| policy/default.json | Ed25519 + ML-DSA, ambas obligatorias; ML-KEM | Perfiles declarados aceptados |
| policy/migrated.json | ML-DSA y ML-KEM | Clásicos en solo lectura |
| policy/strict-pqc.json | ML-DSA y ML-KEM | Perfiles clásicos rechazados |

Cambiar el valor predeterminado no modifica una firma ya emitida. Mantener firmas
clásicas como aceptadas conserva también sus límites de seguridad. Cada aplicación
debe escoger explícitamente su política de aceptación.

## Estructura

| Ruta | Contenido |
|---|---|
| spec/BPQA-1.md | Contrato técnico común y formatos |
| crates/bpqa-contracts | Interfaces, tipos, transcripción y formatos |
| crates/bpqa-core | Armazón, políticas, registro y claves de confianza |
| crates/bpqa-modules-classical | Proveedores Ed25519 y DHKEM |
| crates/bpqa-modules-pqc | Proveedores ML-DSA, SLH-DSA y ML-KEM |
| crates/bpqa-cli | Demostrador, verificador y aplicaciones de ejemplo |
| policy | Cuatro configuraciones reproducibles |
| schemas | Esquemas JSON de políticas, claves y resultados |
| tests/vectors | Vector público de interoperabilidad |
| scripts | Verificaciones independientes y comprobaciones del proyecto |
| docs/VALIDATION.md | Resultados y condiciones de la validación |
| SECURITY.md | Modelo de confianza y límites de esta entrega |

## Interoperabilidad independiente

```bash
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install -r requirements-dev.txt
python3 scripts/interop_check.py --binary target/debug/bpqa
```

Con OpenSSL 3.5 o posterior y el demostrador ya ejecutado:

```bash
python3 scripts/interop_check.py \
  --binary target/debug/bpqa \
  --demo-dir demo-output \
  --openssl
```

Python solo es una dependencia de las comprobaciones independientes.
OpenSSL tampoco es una dependencia del armazón Rust.

## Alcance

Esta entrega implementa firmas y mecanismos de establecimiento de secretos. Una
encapsulación KEM no es por sí sola un archivo cifrado ni autentica a un remitente.
La integración TLS, el cifrado de archivos, los HSM y la persistencia cifrada de
claves requieren adaptadores o capas específicas. Consultar la especificación y SECURITY.md.

El formato BPQA/1 es incompatible con los resultados simulados de la versión 0.1.0.
Consultar CHANGELOG.md y docs/BASELINE.md.
