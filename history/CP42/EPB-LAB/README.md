# CP42 — preparación del despliegue candidato

LEEME_CP42.md contiene el procedimiento vigente. No arrancar un candidato ni reutilizar identidades de ensayos. El checkpoint anterior se conserva como historial.

# CP41 — reglas vigentes

Lee **LEEME_CP41.md** antes de ejecutar. Las etapas anteriores, estados de laboratorio, superposiciones y binaries históricos son referencia, no despliegue. La construcción vigente es INICIAR_7E.sh, que aplica la superposición CP41 al final. No existe rol 03 en esta construcción.

# EPBTC checkpoint 39 — 7E ensayo previo al génesis definitivo

Por nueva instrucción del creador, primero se prueba la cadena desde cero con un génesis nuevo desechable, nueva dirección de cada rol, recompilación completa y wallet gráfica real. Se prepara lanzador INICIAR_7E.sh y código en distribution/phase7e/; conserva CP38 íntegro salvo documentación de estado, con caché Cargo de CP33. 7E todavía NO cerrado: la ejecución Mint debe producir resultados antes del procedimiento definitivo. No solicitar ni crear claves reales, no minar génesis real, no abrir red. Ver spec/phase7e-fresh-rehearsal.md y distribution/phase7e/LEEME.md.

# EPBTC checkpoint 38 — 7D laboratorio preparado

7D: nuevo ejecutable de benchmark (4 firmas, 2 KEM), arnés de ocho controles previstos de migración de fondos y continuidad muestreada, verificación externa opcional liboqs, protocolo de evaluación cuántica y hoja de horizontes indeterminados. Compilación release offline del nuevo ejecutable aprobada, no ejecución de aceptación conforme a la decisión del creador. Modo crypto-only sin nodo ni minería; --network-test / --gui-test conservan CP37/CP36. No se altera ningún archivo C++, algoritmo de consenso, regla económica, wallet o SDK preexistente. No se afirma protección durante 5 o 10 años, ni ahorro económico. 7E siguiente; pruebas integrales pendientes en Mint incluidas Docker/Internet (no certificadas). Ver spec/phase7d-crypto-evaluation.md y distribution/phase7d/QUANTUM_EVALUATION.md.

# EPBTC checkpoint 37 — 7C integración preparada

Por decisión del creador la aceptación se difiere a instalación completa en Mint. Nuevo arnés de tres nodos/16 casos planificados, reporte de estado local y protocolo de dos equipos propios. Ninguna prueba nativa nueva ejecutada; Internet NOT_TESTED. CP36 y todos los binarios/consenso/economía/SDK/GUI conservados. 7D siguiente en desarrollo, 7E génesis y lanzamiento pendientes de validación. Ver spec/phase7c-integration.md y distribution/phase7c/LEEME.md.

# EPBTC checkpoint 36 — completar 7B

CP35 Mint 26/26, motor nativo PASS; evidencia original verificada y archivada. Interfaz gráfica Tk de referencia y controlador nuevos, 16/16 offline; GUI real 7 y conexión nativa 6 pendientes de Mint (DISPLAY y AF_UNIX bloqueados localmente). 7B aún no cerrado; 7A–7E sin cambios. No fondos ni génesis definitivo. Ver spec/phase7b-gui.md y distribution/phase7b-gui/LEEME.md.

# EPBTC checkpoint 34 — 27-12-2026

**7A implementado como ensayo público-capaz.** 6C Mint 14/14 archivado. Dos nuevos binarios Rust y explorador independiente SQLite/HTTP local, descubrimiento abierto a identidades nuevas sin pin previo del servidor, pin mutuo para rutas Core, IP pública explícita sin conexión automática. 12/12 integración nueva en loopback/sintético; caso 13 Core nativo y explorador RPC pendiente Mint (AF_UNIX bloqueado). Rust build, clippy y tests aprobados. Internet real no probado; sin génesis definitivo ni producción. C++/consenso/economía intactos, CP33 preservado. 7B–7E según spec/phase7-roadmap.md; 7A documentación en spec/phase7a-public-explorer.md. No declarar testnet pública operativa antes de pruebas reales. CP25 vigente.

# EPBTC checkpoint 33 — 27-12-2026

**Etapa 6 cerrada como distribución de ensayo privado, 6A–6C.** 6B Mint 13/13 (incluida ruta Core nativa), 6C 14/14 pruebas offline del instalador y selector, 28 archivos CP32 idénticos. CP33 añade metadata/manual y actualización/reversión local voluntaria sin modificar datos, binarios, consenso o economía. Fuentes consolidadas: reconstrucción 2065 C++ y resolución offline de 73 paquetes Rust (69 fuentes registry verificadas); compilación independiente completa no efectuada. No se abre la red ni se mina el génesis definitivo. Fase 7 pendiente de modo público y bootstrap, credenciales, génesis minado por creador, compilación definitiva y autorización de lanzamiento. Consultar spec/phase6c-release.md, distribution/phase6c y evidence/phase6c. CP25 vigente; no añadir incrementos ni exigir auditoría formal. Los estados anteriores debajo son históricos.

# EPBTC checkpoint 32 — 27-12-2026

**Etapa 6, 6B: descubrimiento distribuido privado implementado.** Contactos con doble firma y caducidad, directorios locales, intercambio A-B-C por BPQA y A-C sin B, pines exportables para ruta CP28. 3/3 grupos Rust y 12/12 comprobaciones de integración nuevas superadas; caso 13 de ruta Core por socket UNIX nativo pendiente en Mint (EPERM local). No se altera candidato CP28, génesis o economía; sin red pública ni fondos. 6A conservado; 6C siguiente tras este resultado. Consultar spec/phase6b-decentralized-discovery.md y evidence/phase6b/.

# EPBTC checkpoint 31 — 27-12-2026

**Etapa 5 cerrada: 5A–5D, Mint R2 20/20 con 13 hashes originales verificados. Etapa 6 abierta: distribución operativa privada.** Nuevo instalador Linux x86_64 sin sudo, preserva identidad y datos al retirar/reinstalar. 12/12 pruebas nuevas del instalador real, sin repetir red. Binarios CP28 y consenso no modificados. Se conserva evidencia original de Mint; ver spec/phase6-operational-distribution.md y evidence/phase6/. Sin génesis definitivo, fondos ni red pública. Sin redefinir número de incrementos ni afirmar cierre de etapa 6.

# EPBTC checkpoint 30 — 27-12-2026

**Etapa 5 de 7, 5D: Mint R1 14/20, corrección R2 lista.** Evidencia original íntegra (13 hashes). Minería, transporte, reorganización y madurez verificados, timeout de relay con mocktime fijo al iniciar prueba 15. R2 emplea tiempo real desde el arranque y confirma dicho modo antes de enviar, con diagnóstico de cada mempool. 10/10 autopruebas offline. Repetición nativa pendiente; entorno local AF_UNIX EPERM. No se modifica el candidato binario CP28, consenso ni economía; no se mina el génesis definitivo. Ver spec/phase5d-corrected-clock.md y evidence/phase5d-cp30/.

# Actualización CP29 — etapa 5 de 7, 5D

Arnés nativo de 20 comprobaciones listo; 7/7 autopruebas offline, 0/20 nativas por restricción AF_UNIX del entorno. Ensayo Mint pendiente. El candidato CP28, reglas monetarias y transporte se preservan. Génesis definitivo reservado al creador al final de las siete etapas. Ver spec/phase5d-integrated-runtime.md y STATUS.md.

# Actualización CP28 — etapa 5 de 7, 5C

Nodo candidato privado de ensayo compilado con perfil 5B firmado, C++ y Rust separados, 22/22 comprobaciones offline; 5D siguiente para ejecución integrada nativa. Sin red pública ni génesis definitivo. Ver spec/phase5c-node-rehearsal.md, distribution/phase5c/LEEME.md y STATUS.md. Los registros anteriores son históricos.

# Actualización CP27 — etapa 5 de 7, 5B

Herramientas de génesis e identidad de ensayo, 30/30 comprobaciones. Política dificultad inicial Bitcoin histórica: 1; génesis definitivo será minado por el creador al final de las siete etapas. No se abre red. 5C puede continuar con identidad de ensayo. Ver spec/phase5b-genesis.md, distribution/phase5b/LEEME.md y STATUS.md. Las referencias inferiores son históricas.

# Actualización CP26 — etapa 5 de 7, incremento 5A

Herramienta de preparación de credenciales locales y exportación pública, sin fondos ni redes abiertas. Ver spec/phase5a-credentials.md y distribution/phase5a/LEEME.md. Se incorpora código Rust nuevo separado y herramienta de cifrado/recuperación; no se cambian las reglas ratificadas ni los ejecutables CP23. La etapa 5 continúa.

# Actualización CP25 — validación comunitaria

La política vigente no exige auditorías ni revisiones formales previas al desarrollo o lanzamiento; la comunidad podrá evaluar el sistema después de su puesta en funcionamiento. Se mantienen comprobaciones funcionales, registros y trabajo de ingeniería. Consultar spec/phase4e-publication-policy.json y spec/phase4e-review.md; CP25 no efectúa publicación ni arranque. Las referencias a puertas de revisión en CP24 son históricas y ya no se aplican.

# Actualización CP24 — fase 4E

Revisión interna de preparación y decisión de publicación: ver [informe 4E](spec/phase4e-review.md) y [estado vigente](STATUS.md). Evidencia Mint/Docker integrada. No se autoriza publicación ni mainnet. Los textos siguientes son históricos.

> CP23 — 4D distribución privada, validación AF_UNIX nativa pendiente. Ver spec/phase4d-private-distribution.md. No publicar ni usar fondos reales.

> CP22 — testnet independiente privada (selector regtest de seguridad), sin valor. Consulte spec/phase4c-private-testnet.md y STATUS.md; los binarios de prueba están separados de CP21 y CP16.

# EPB — Evolutionary Polymorphic Bitcoin

Laboratorio privado de investigación, etapa inicial. No es una implementación de una moneda utilizable, no es una actualización oficial de Bitcoin y no configura una red pública. No hay génesis definitivo, claves de beneficiarios, seed nodes, fondos reales ni binarios de producción.

**Estado actual CP22:** 4C validada como identidad candidata de testnet privada, 15 grupos de pruebas de red y 4126 comparaciones aritméticas; altura 2017 y UTXO idéntico. 4D siguiente, sin valor ni apertura pública. Ver STATUS.md y spec/phase4c-private-testnet.md.

## Objetivo

Red Layer 1 independiente con arquitectura de Bitcoin Core, preservada en C++, y BPQA en Rust como dominio separado. Se conservarán, salvo cambios justificados, Nakamoto/PoW, SHA-256d, modelo UTXO, estructuras de bloques, Merkle de Bitcoin, dificultad, emisión y verificación independiente. EPBTC es la moneda; Polym es la unidad indivisible (1 EPBTC = 100.000.000 Polym).

## Contenido

- `spec/architecture.md`: arquitectura y límites de seguridad.
- `spec/requirements.md`: decisiones acordadas, hipótesis y puertas de cierre.
- `spec/acceptance-matrix.md`: criterios de aceptación de cada dominio y puertas posteriores.
- `spec/policy-candidate.json`: parámetros exclusivamente para simulación.
- `reference/monetary.py`: modelo de referencia offline en Polym; no es código de consenso.
- `reference/scheduled_totals.py`: distribución acumulada de la política candidata en intervalos de subsidio constante.
- `tests/test_monetary.py`: pruebas aritméticas reproducibles.
- `evidence/`: manifiestos, resultados y limitaciones; distinguir pruebas nuevas de evidencia histórica.
- `sources/` (en el checkpoint): copias de fuentes exactas de referencia, no modificadas. Bitcoin Core conserva MIT; BPQA 0.2.0 declara GPL-3.0-only.

## Prueba sin instalar dependencias

Desde esta carpeta: `python3 -m unittest discover -s tests -v` (solo biblioteca estándar). No requiere red, servicio, wallet ni claves. Los resultados de referencia no prueban la seguridad criptográfica ni el consenso de EPB.

## Política de cambios

Desarrollo incremental por bloques validados, reutilización antes de reescritura, versiones fijadas por hash, pruebas originales antes de cambios, comparación diferencial de funcionalidades no modificadas, checkpoint por etapa; ninguna activación pública automática. Un fallo se documenta y se corrige sin ocultar los resultados. Solo se modifica código de consenso después de especificación y aprobación de parámetros. No se modifica código upstream en este primer checkpoint. Los datos privados y firmas de producción no deben incluirse en la distribución.

## Restaurar las fuentes del checkpoint

Compruebe primero `sha256sum -c CHECKPOINT_SHA256SUMS` desde la raíz del checkpoint (si se incluye). Extraiga `sources/bitcoin-core-v32.1.tar.gz` en `upstream/`. Extraiga `sources/bpqa-project-v0.2.0.zip` en `upstream/` y renombre `upstream/bpqa-project` a `upstream/bpqa` para reproducir el laboratorio. No se necesitan credenciales privadas. Se requiere toolchain compatible Rust 1.100.1 (pinned por BPQA) y C++20/CMake/Ninja. `scripts/reproduce-baseline.sh` documenta el flujo; instale previamente herramientas y dependencias y revise los códigos de salida. No instala herramientas globalmente ni activa red pública. Las dependencias externas pueden necesitar descargas autenticadas. Instale pycapnp 2.2.1 y pyzmq 27.1.0 en el entorno Python local para las pruebas funcionales de IPC/ZMQ (paquetes usados en este laboratorio). `scripts/test-bitcoin-baseline.sh` separa las pruebas CTest y las pruebas funcionales oficiales de regtest. La receta completa no implica que todos sus pasos se hayan ejecutado con éxito en este checkpoint: consultar `STATUS.md` y evidencias.

## Limitación del entorno y resultados de la línea base

CMake/Ninja finalizó correctamente (645/645). El laboratorio actual rechaza AF_UNIX y AF_NETLINK (EPERM); los sockets de loopback TCP IPv4/IPv6 funcionan. No se alterarán estas restricciones ni los tests originales. Para cerrar la etapa 03 hace falta un Linux de laboratorio que permita los sockets locales requeridos, sin conexión a mainnet. Consulte `STATUS.md` y `evidence/`. En el entorno original las pruebas de IPC y ZMQ no se habían superado; consulte el estado actualizado del checkpoint 05. `scripts/test-zmq-tcp-only.py` fue un intento parcial separado, que también quedó bloqueado por la inicialización de ZeroMQ. El vector script_assets_test.json fue descargado desde el commit oficial fijado y se verificó SHA-256; `scripts/fetch-qa-assets.sh` reproduce esa recuperación. En un nuevo entorno, ejecute las pruebas pendientes en vez de repetir innecesariamente las que ya pasaron en la misma versión y configuración.

- `scripts/test-bitcoin-pending.sh`: reanudar exclusivamente las pruebas de IPC/ZMQ que quedaron pendientes, después de comprobar sockets locales en un Linux de laboratorio. Sintaxis revisada, no ejecutado en un entorno con sockets UNIX/netlink disponibles.

## Checkpoint 04 (implementación experimental)

El estado histórico anterior se conserva en evidence/checkpoint-03-status.md. La versión actual tiene una rama C++ EPB limitada a regtest, un sidecar Rust sin FFI, un túnel de transporte híbrido experimental y un verificador candidato de transacciones. Consulte STATUS.md para resultados y pendientes: no es un sistema listo para dinero real ni protege las siete capas por completo. La regla de autorización PQ NO está integrada en el consenso. Todos los pagos de roles del laboratorio son marcadores gastables por cualquiera.

- `patches/epb-core-lab.patch`: aplicar exclusivamente a una copia de las fuentes originales; C++ implementa identidad de red y emisión candidata.
- `epb-sidecar/`: interfaz Rust, observación, IPC, Merkle, diario, puente de transporte y verificador candidato.
- `scripts/restore-epb-lab-sources.sh`: extracción de archivos fijados y aplicación del parche; no sobreescribe carpetas.
- `scripts/build-epb-lab-nodes.sh`: compilación de ambos nodos y calculadora de recompensas.
- `scripts/build-epb-sidecar.sh`: compilación y pruebas Rust.
- `spec/mint-lab.md`: preparación de laboratorio nativo y devolución de evidencias.
- `spec/epb-lab-protocol.md`: separación de capacidades y límites.

No generar claves de producción ni conectar a una red real, ni siquiera con fondos de prueba externos. No necesita KVM, contenedores ni VPS.

## Checkpoint 05 — laboratorio Google Colab

El código fuente y los parámetros candidatos de CP04 se conservan. Se incorporan resultados verificados del laboratorio externo, sin minería ni conexión pública. La línea base acumulada es 376/376 casos CTest únicos y 6 variantes funcionales aprobadas; 3 variantes funcionales que requieren generación de bloques siguen pendientes. Se aprobaron 9 comprobaciones nuevas EPB, incluyendo IPC y suscripción ZMQ; falta emitir y procesar eventos reales de bloques/reorganización en un entorno con estos sockets. El runner Mint permanece disponible para verificar un nuevo build nativo, no como repetición innecesaria en Colab. Consulte STATUS.md.

## Checkpoint 06 — reproducción de bloques de prueba

Seis bloques distintos preparados solo en el laboratorio local. El nuevo arnés de reproducción se ejecutó en Colab con binarios ya compilados: 11/11 comprobaciones aprobadas, incluido túnel real, IPC, ZMQ, rama alternativa de mayor trabajo, raíces Merkle y diarios independientes de dos nodos. No produce bloques en Colab ni conecta a una red pública. El primer intento fallido se conserva y se corrigió únicamente el arnés para distinguir la respuesta inconclusive de una rama aún inactiva de una validación definitiva. Fuentes C++ y Rust, políticas y parámetros candidatos sin modificar.

- scripts/make-replay-fixture.py: generación finita únicamente en laboratorio **local aislado**; nunca ejecutar esta receta en Colab.
- scripts/test-epb-replay.py: reproducción de bloques preexistentes; requiere binario EPB C++, bitcoin-cli, sidecar y túnel Rust en un mismo directorio, pyzmq y entorno normal con sockets UNIX, Netlink y TCP loopback; requiere --bin-dir, --fixture, --adapter, --output-dir (destino inexistente).
- evidence/replay-fixture/blocks.json: fixture de las dos ramas, sin valor real. Reproducción en una sesión fresca; el fixture tiene marcas de tiempo de su creación y puede requerir otro fixture local para un ensayo posterior por las reglas temporales. No alterar los bloques ni las reglas para forzar una aprobación.
- Registros completos de ambas corridas en evidence/colab-replay. Las pruebas originales pendientes y el requisito de consenso PQ siguen descritos en STATUS.md.

La finalidad tecnológica de EPBTC es agilidad criptográfica y reducción demostrable del tiempo, coste e impacto operativo de migraciones, no una promesa de invulnerabilidad.

## Checkpoint 07 — cierre del laboratorio pendiente en Linux Mint

El usuario ejecutó los binarios previamente compilados del CP06 con las tres pruebas funcionales oficiales pendientes y el arnés EPB original completo. 4/4 ejecuciones aprobadas; 13/13 comprobaciones del arnés EPB, de las cuales 10 ya habían pasado en la ejecución parcial. Resultado acumulado: 9/9 variantes funcionales originales seleccionadas y 376/376 casos CTest únicos, no la suite funcional completa. El CP07 conserva fuentes, política candidata y código sin modificación, integra la evidencia Mint saneada en `evidence/mint-cp07/` y registra la procedencia del lanzador. No incluye ejecutables ni datos de identidad o claves de producción. El prototipo sigue siendo exclusivamente de investigación. Ver STATUS.md para límites de alcance y fase 3.

## Checkpoint 08 — fase 3A

Dos suites híbridas experimentales con activación versionada, preservación de validez histórica y una frontera de proceso estricta. 67/67 verificaciones cruzadas con Rust, C++ (incluyendo tipos reales de Bitcoin) y Python, reproducidas en una segunda ejecución. Dos pruebas Rust nuevas y 11 de regresión. Ver `spec/phase3a-authorization.md` y `evidence/phase3a/`. Ejecutar `scripts/run-phase3a.sh` en el entorno de compilación restaurado, con dependencias ya disponibles. No usa red ni genera bloques. La lógica no está integrada como regla de consenso obligatoria: no financiar ni utilizar los programas de witness experimentales. La fase 3B debe activar y probar esta frontera en las rutas de validación de nodos reales, sin alterar reglas monetarias. No se afirma resistencia cuántica absoluta ni reducción de coste de migración sin métricas.


## Checkpoint 09 — fase 3B1

Gate C++ obligatorio previo a actualización UTXO, usando el worker BPQA en proceso separado. Dos nodos privados validaron 141 bloques, con transición suite 1→2, preservación de salidas antiguas, rechazo de firmas incorrectas, límites de 16/64, y parada/recuperación ante fallo del verificador. Pruebas de scripts normales y regresión de transporte anteriores conservadas. Parche combinado restaurable; CP08 patch solo histórico. Mempool de protegidos bloqueado por política hasta 3B2. No utilizar datadir CP08; nueva identidad experimental de transporte. Ejecutar arnés local `python3 scripts/test-phase3b1-regtest.py --out evidence/local-phase3b1-new` con binarios recién compilados, nunca para generación de bloques en Colab. Véase especificación de fase 3B1 y evidencia completa. No es una prueba de invulnerabilidad cuántica.


## Checkpoint 10 — fase 3B2

Admisión del gasto protegido validado con próxima altura, relay P2P por túneles BPQA, reorg natural y selección de plantillas sin exceder 64 inputs protegidos. La reorg confirmó recuperación de una tx y retiro de un hijo que perdió confirmación. Política temporal: todos los inputs de un gasto protegido deben estar confirmados; se usa regtest con acceptnonstdtxn=1. Prueba local reproducible: `python3 scripts/test-phase3b2-regtest.py --out evidence/local-phase3b2-new`. Solo aplicar el parche combinado actual; los parches CP08/09 son históricos. No hay cambios a las reglas de emisión ni a las fuentes Rust. Ver especificación y pendientes en STATUS.md.


## Checkpoint 11 — fase 3B3

Lote de hasta 16 solicitudes originales por proceso Rust; cada firma/verificación se conserva. Actualizar nodo y worker juntos. Pruebas de reconstrucción/assumevalid, reinicio de mempool, caché y regresión P2P. Comparación local CP10 vs CP11 con 6 casos y 9 mediciones por variante. Para reproducir, conservar o reconstruir CP10 en un árbol separado y proporcionar binarios con --baseline-dir; ver spec/phase3b3-recovery-batch.md. Ejecutar scripts/test-phase3b3-regtest.py en Linux local privado, no generar bloques en Colab. El registro de pruebas sobre 2140 bloques, métricas y límites está en evidence/phase3b3/. Se conserva confirmación de inputs como política temporal de relay y la economía acordada.


## Checkpoint 12 — fase 3B4

El relay permite los dos programas nativos EPB bajo política estricta `acceptnonstdtxn=0` y admite paquetes con dependencias sin confirmar. El marcador de altura mempool se interpreta únicamente en admisión, no en medición de alturas reales de bloques. Se cuentan inputs pendientes en la plantilla y se mantiene el gate de consenso. Se agregan modos persistentes `accept-loop` / `connect-loop` del túnel Rust con nuevo handshake por sesión; una sesión simultánea por par. Reorg durante indisponibilidad local del worker: retiro de pool, reenvío tras restauración. Reproducir localmente `python3 scripts/test-phase3b4-regtest.py --out evidence/local-phase3b4-new`. Usar Linux local aislado, no generar bloques en Colab. Los arneses históricos CP10/11 que exigen confirmación previa ya no describen la política vigente. KVM/hypervisor opcional. La política monetaria y las implementaciones criptográficas permanecen sin cambios.


## Checkpoint 13 — fase 3B5

Supervisor opcional de cada bridge persistente: scripts/epb-lab-bridge-supervisor.py, espera de 2 s, tres reinicios por vida y cierre limpio. Prueba finita con cuatro clientes concurrentes, nueve oleadas y recuperación de cada proceso puente sin reiniciar nodos. Reproducir en Linux local privado: `python3 scripts/test-phase3b5-regtest.py --out evidence/local-phase3b5-new`. No generar bloques en Colab. Las mediciones de latencia, CPU, RSS, volumen y propagación están en evidence/phase3b5/attempt2; no equivalen a una evaluación de saturación o valoración económica. No se cambian los binarios ni el parche CP12.


## Checkpoint 14 — fase 3B6

Registro compilado por generación reproducible C++/Rust, adaptador ML-DSA-87 experimental, activación por altura y conservación de verificadores históricos. La migración de fondos es gasto autorizado hacia la suite nueva, no reescritura de historial. Nodo y worker se actualizan juntos antes de la nueva activación, con datadirs conservados. El nodo antiguo aislado rechaza el bloque nuevo: no se evita la necesidad de consenso de versiones. Los algoritmos de transporte no cambian, solo se ensaya rotación de contexto. Guardar binarios CP13 antes de compilar, o construirlos en un árbol separado para la comparación. Reproducir según spec/phase3b6-integral-migration.md. Generación de bloques únicamente en Linux local privado, no en Colab. Se mantiene economía candidata sin modificación, KVM/hipervisor opcional. Próxima fase 3B7 integración final de red privada.


## Checkpoint 15 — fase 3B7

Integración final privada con tres nodos y cuatro bridges, dos reorg naturales cruzando alturas 250/270, pagos de tres generaciones, reconciliación al reiniciar el observador, auditoría exacta de cada bloque vigente y separación de Bitcoin original regtest por génesis y rechazo de bloques RPC. Ver spec/phase3b7-network-integration.md y evidence/phase3b7/. Reproducir en árbol compilado: python3 scripts/test-phase3b7-regtest.py --out evidence/local-phase3b7-new. Se añade el probe de observación por pipe únicamente para laboratorio; IPC UNIX y ZMQ nativos de la versión actual pendientes en 3C. No se cambian binarios del nodo/worker/túnel, política monetaria ni génesis. Próximo 3C empaquetado y pruebas Mint, KVM opcional. Los checkpoints anteriores describen su estado histórico, no el actual.


## Checkpoint 16 — cierre de fase 3C

Nueve incrementos de fase 3 íntegramente cerrados para el alcance de investigación. Validación en Mint de binarios exactos CP15 precompilados, no build independiente de Mint. Se conservan los archivos recibidos, revisión offline, manifiesto original y ejecutor del paquete Mint (no los binarios duplicados); consultar evidence/phase3c-mint/ y spec/phase3c-native-acceptance.md. Para repetir la prueba física usar EPBTC_MINT_3C.zip, cuya huella se conserva en evidence/phase3c-mint/package-provenance/package-sha256.txt. Las fuentes de consenso y BPQA se conservan; sin valor real ni direcciones de beneficiarios finales. Antes de un lanzamiento se requeriría una fase distinta ratificada y auditada.


## Checkpoint 17 — fase 4A (preparación)

La fase 4 se propone en cinco incrementos 4A–4E, sin mainnet automática. Este checkpoint contiene el borrador económico, comparador simbólico de dos roles y 11 pruebas offline. Para reproducir ejecutar python3 -B -m unittest discover -s tests -p 'test_phase4_policy.py' -v y python3 -B reference/phase4_policy.py. No se modifican las reglas de consenso CP16, no se generan claves ni se ratifican por software parámetros. Aprobación humana necesaria antes de iniciar 4B. Ver especificación y evidencias en evidence/phase4a/.

## CP35 — 7B
Reference CLI wallet and Python SDK with separate Rust signer, optional encrypted local storage. See spec/phase7b-wallet-sdk.md and distribution/phase7b/LEEME.md. 18/18 offline; native Mint pending (AF_UNIX unavailable here). No production launch.

## CP40 — custodia previa al génesis
Consulta LEEME_CP40.md. Prepara/respaldar/verificar los roles 01/02/03 sin minería ni nodo. El ensayo Mint de las tres wallets quedó aprobado; no se ha lanzado la red ni generado credenciales del usuario en el entorno de desarrollo.
