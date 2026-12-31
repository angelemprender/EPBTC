# EPBTC — evaluación postcuántica de laboratorio
**29 de diciembre de 2026 · CP44 (fuente CP42; ejecutables experimentales CP38/7D)**

## Dictamen
EVALUACIÓN PARCIAL POSITIVA. No se cierra la evaluación postcuántica integral. La ejecución del arnés 7D original informó FAIL porque el nodo de ensayo no arrancó; su medición criptográfica informó PASS. La comprobación independiente OpenSSL y la autorización híbrida offline también informaron PASS. No se ha cambiado el génesis, la cadena, los binarios ni las billeteras del operador. No se ha usado Internet para conectar nodos ni se ha contratado infraestructura. Todas las claves de pruebas son sintéticas, no se incluyen secretos.

## Evidencia nueva
- 20 rondas por cada uno de 4 algoritmos de firma: 80 firmas válidas verificadas; 8 comprobaciones de alteración (mensaje/firma, una de cada tipo por algoritmo) rechazadas.
- 20 rondas por cada uno de 2 KEM: 40 acuerdos de secreto coincidentes. No prueba KEM independiente.
- OpenSSL 3.5.10, otro motor: 4 firmas públicas emitidas por BPQA verificadas (Ed25519, ML-DSA-65, SLH-DSA-SHAKE-128f, ML-DSA-87), 8 alteraciones rechazadas, 12/12.
- Verificador híbrido Rust de ensayo: 9/9 casos de solicitudes con UTXO inexistente/sintético, suites 1→2, 2→3, 3→1: en cada suite se admitieron firmas válidas y se rechazó alterar cada firma por separado. No se transmitió ni minó ninguna de estas transacciones.
- Arranque del nodo de ensayo: BLOQUEADO. Reproducción aislada: proxy registra 'I/O error: Operation not permitted (os error 1)'; bind de socket local AF_UNIX denegado, AF_INET loopback permitido. Es una limitación del entorno observada, no evidencia de fallo criptográfico. Migración con confirmación y disponibilidad: no ejecutadas.
- El benchmark es del laboratorio CP38, no del binario CP44 de la notebook. Los archivos criptográficos centrales y Cargo.lock coinciden por SHA-256 con CP42 (ver source-hashes.json). El kit CP44 conserva los binarios nativos CP42 ya compilados. No se ha verificado la identidad de los bytes del binario nativo instalado por el operador.

## Mediciones del proveedor
Medianas, milisegundos de reloj monotónico, 20 muestras por algoritmo después de calentamiento. Entorno Linux x86_64 (kernel 6.18.64), no la notebook. Los resultados crudos y p95 están en 7d-results.json.

| Firma | Clave pública (bytes) | Firma (bytes) | Generar (ms) | Firmar (ms) | Verificar (ms) |
|---|---:|---:|---:|---:|---:|
| Ed25519 | 32 | 64 | 0.0161 | 0.0323 | 0.0446 |
| ML-DSA-65 | 1952 | 3309 | 0.1716 | 0.6224 | 0.1439 |
| SLH-DSA-SHAKE-128f | 32 | 17088 | 1.4788 | 44.2210 | 2.3923 |
| ML-DSA-87 | 2592 | 4627 | 0.3076 | 0.8769 | 0.2288 |

| KEM | Clave pública (bytes) | Encapsulado (bytes) | Generar (ms) | Encapsular (ms) | Desencapsular (ms) |
|---|---:|---:|---:|---:|---:|
| X25519/DH-KEM | 32 | 32 | 0.0162 | 0.0805 | 0.0646 |
| ML-KEM-768 | 1184 | 1088 | 0.0117 | 0.0142 | 0.0200 |

Las mediciones no incluyen disco, KDF de bóveda, consenso completo, tráfico ni latencia real de usuario. La firma SLH-DSA es considerablemente más voluminosa y lenta en esta prueba; no significa que un algoritmo sea universalmente mejor. No se extrapola a TPS.

## Inventario funcional y de alcance (revisión de fuente)
| Componente | Primitivas/propiedad | Alcance |
|---|---|---|
| Autorización de outputs protegidos | Ed25519 + ML-DSA-65, Ed25519 + SLH-DSA-SHAKE-128f, Ed25519 + ML-DSA-87 | Ambas firmas deben validarse; suites asociadas a cada output. |
| Autenticación de pares | Ed25519 + ML-DSA-65 | No confundir con suite 3 (ML-DSA-87) de billetera. |
| Acuerdo de claves de transporte | X25519/DH-KEM + ML-KEM-768 | Dos mecanismos combinados; suite de transporte única en versión observada. |
| Derivación y confidencialidad de registros | HKDF-SHA256, ChaCha20-Poly1305 | Túnel experimental; no equivalente a TLS auditado. |
| Compromisos, Merkle, PoW | SHA-256 / SHA256d; estructuras Bitcoin | No son firmas PQ. No se realizó estudio de recursos cuánticos de minería. |
| Scripts ordinarios heredados | Bitcoin (incluye firmas secp256k1 convencionales) | Siguen sometidos a reglas ordinarias; no reciben automáticamente protección de firma híbrida. |
| Bóveda wallet de referencia | GnuPG, AES256, S2K iterado SHA512 (parámetro solicitado 65011712) | Inspección de wallet.py de ensayo; no prueba de seguridad del almacenamiento ni del manejo de contraseñas. |

Fuentes: CP42 epb-sidecar/src/{policy_v2.rs,authorization.rs,transport.rs,suite_registry.rs,ml_dsa87.rs}, reference/phase3/wire.hpp, código C++ del gate y validación; wallet.py del laboratorio. Cargo.lock: ml-dsa 0.1.3, ml-kem 0.3.8, slh-dsa 0.2.0, ed25519-dalek 3.0.0, x25519-dalek 3.0.0, chacha20poly1305 0.11.0, hkdf 0.13.0, sha2 0.11.3. Inventario manual, no CBOM certificado.

## Cinco fases y pendientes
1. Inventario: revisado, con límites explícitos. La interoperabilidad Bitcoin no implica que todo script aceptado sea postcuántico. No declarar la cadena completamente postcuántica.
2. Vectores y conformidad: pruebas funcionales y verificación cruzada de firmas aprobadas; no se ejecutaron conjuntos oficiales NIST ACVP. No hay certificación FIPS ni validación de módulo; se necesita dataset oficial y adaptador trazable. ML-KEM no fue verificado por un motor independiente.
3. Horizonte 5 y 10 años: INDETERMINADO (diciembre 2031 y diciembre 2036); no se ejecutó estimador cuántico sin modelos/circuitos fundamentados. Las categorías NIST no garantizan un número de años. Separar amenaza a firmas, minería/hash y almacenamiento. Sin inferencia de seguridad sobre canal lateral, implementación, combinación de primitivas, disponibilidad o manejo de claves.
4. Agilidad: 9/9 comprobaciones offline; coincide con el diseño de conservar verificadores antiguos para UTXO existentes. Hay evidencia histórica CP3B6 sobre transiciones (no repetida). Para certificar migración de fondos entre suites aceptadas se necesita confirmación en bloques de ensayo y observación de disponibilidad. Añadir una familia futura requiere coordinación de consenso; no equivale a sustitución unilateral instantánea. No se probó cambio de suite de transporte.
5. Evidencia: archivos JSON crudos, script de verificación pública OpenSSL, diagnósticos, hashes y este informe. Operación local, sin credenciales reales. No se presenta como auditoría externa.

## Reproducción
- En este paquete: `python3 verify_openssl.py 7d-results.json` (OpenSSL 3.5 con los algoritmos habilitados).
- La prueba original de 7D se puede completar en Linux Mint mediante el instalador ya entregado, `bash EPBTC_PRUEBA_MINT_7D.sh --self-test`, independiente del nodo fundador. Utiliza un génesis de ensayo desechable y billeteras sintéticas; no usar el directorio de datos CP43.
- `python3 -B test_policy_offline.py RUTA_INSTALACION_ENSAYO_7D`: prueba offline de solicitudes sintéticas; no requiere nodo. No usar credenciales reales. No ejecutar un segundo supervisor sobre los datos del fundador.
- Verificar integridad de este paquete con `sha256sum -c SHA256SUMS`. Las pruebas de proveedor son aleatorias y los tiempos varían.

## Referencias públicas
- NIST FIPS 203 (ML-KEM): https://csrc.nist.gov/pubs/fips/203/final
- NIST FIPS 204 (ML-DSA): https://csrc.nist.gov/pubs/fips/204/final
- NIST FIPS 205 (SLH-DSA): https://csrc.nist.gov/pubs/fips/205/final
- NIST ACVP: https://pages.nist.gov/ACVP/
- Estimador de recursos: https://learn.microsoft.com/en-us/azure/quantum/intro-to-resource-estimation
