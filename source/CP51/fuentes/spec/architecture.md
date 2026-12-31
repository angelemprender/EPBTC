# Arquitectura inicial EPB (no especificación definitiva)

## Fronteras

1. Bitcoin Core original C++ es dueño de la cadena, UTXO y validación clásica. BPQA Rust corre en otro proceso local. Inicialmente no FFI dentro del mismo proceso, no mapas compartidos de memoria, no segunda copia mutable de UTXO.
2. IPC asíncrono con sockets UNIX y contratos versionados de Cap'n Proto como candidato; privilegios mínimos, autenticación local de pares de proceso, límites de tamaño/cola, autorización explícita por método, timeouts y tests de recuperación. La interfaz existente requiere inventario y validación de la versión fijada.
3. ZMQ exclusivamente observación de eventos/proyecciones, con reconciliación mediante consultas autorizadas al estado de cadena; no sustituye decisiones de consenso y debe tratar pérdida de eventos/reorganizaciones.
4. Túnel postcuántico entre pares compatibles, nunca gateway obligatorio central. Investigar autenticación, negociación, protección contra degradación y repetición, gestión de claves, costes y capacidad de nodos. BPQA original no implementa por sí sola un protocolo de transporte autenticado.
5. Compromiso de Merkle envolvente independiente para verificación y auditoría; codificación canónica, separación de dominio, versión y tipo, anclaje y política de reorganización pendientes. Un compromiso no cifra, no autentica por sí solo al emisor ni demuestra validez de un gasto. No cambiar el árbol Merkle original sin justificación.
6. Consenso postcuántico complementario: los gastos que requieran autorización PQ deben ser verificados obligatoria y determinísticamente por todos los nodos completos bajo una especificación pública. No basta un sidecar opcional, una firma del custodio sobre la raíz o un túnel. Verificación de una autorización híbrida exige ambas firmas cuando aplique; la transición de políticas requiere reglas de activación públicas y coherentes, nunca una orden local/central. Definir comportamiento fail-closed de la verificación obligatoria, sin confundir fallos de infraestructura con invalidez de una transacción o bifurcaciones arbitrarias. No implementar validación antes de revisar formalmente esos requisitos.
7. WASM y microVM optativos, no exigencia para ejecutar un nodo, salvo decisión posterior basada en mediciones.

## Dominios conceptuales (no siete capas oficiales de Bitcoin)

Consenso/emisión, minería/validación, P2P, transacciones/autorización, almacenamiento/estado, aplicaciones/escalado, políticas criptográficas. La octava hoja ilustrativa del árbol podría ser metadatos de versión. Separar compromisos globales deterministas de registros locales; un compromiso externo no garantiza privacidad ni resistencia cuántica de firmas expuestas. No incluir datos privados en raíces públicas sin un análisis de divulgación. Las capas locales (mempool, wallets, aplicaciones) no tienen un estado común de consenso por defecto.

## Seguridad y descentralización

No autoridad administrativa sobre consenso, balances o acceso; no dependencia contractual de un servicio del fundador. Dos identidades económicas seudónimas, con claves independientes, y una autoridad criptográfica de designación limitada exclusivamente al flujo de custodio durante su vigencia; no permite modificar porcentajes, duraciones, saldo ajeno o historial. Las identidades y scripts reales permanecen sin generar. La rotación de claves y sucesión del saldo de tesorería requieren un contrato público y autorización verificable; no existe recuperación unilateral de pagos gastados. La custodia institucional y los vínculos reales deben comunicarse con exactitud, aunque el protocolo no incluya nombres. No se presupone capacidad de verificar gastos del mundo real.

## Riesgos a cerrar

BPQA experimental: la fuente recuperada declara ausencia de auditoría independiente, confianza en host/proveedores y exclusión de autenticación de red/negociación/frescura. No reemplazar las firmas de Bitcoin por Ed25519 como supuesto de seguridad; el componente clásico de BPQA no equivale a ECDSA/Schnorr de Bitcoin. Evaluar ML-DSA/SLH-DSA y KEM de acuerdo con la función y parámetros, sin presuponer certificación o resistencia del sistema. El cambio de algoritmos puede alterar firmas, ancho de banda y coste de validación; seguridad económica y hashrate propios nunca se heredan por copiar código. No prometer anonimato, resistencia cuántica integral ni privacidad hasta demostrarlo. Analizar PoW, concentración, arranque de red y reorg antes de Mainnet.
