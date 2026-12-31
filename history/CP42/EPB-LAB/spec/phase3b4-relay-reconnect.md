# Fase 3B4 — dependencias de mempool, relay estándar y reconexión

## Alcance
Incremento privado de EPBTC sobre CP11. Preserva el consenso monetario del laboratorio, las reglas y formatos de firmas BPQA, las alturas de transición y el límite de coste 16 inputs protegidos por transacción/64 por bloque. Se mantiene separación de procesos C++/Rust, sin FFI ni memoria compartida. No se modifica Bitcoin upstream ni BPQA upstream.

## Cambios de arquitectura
1. Mempool: se elimina la restricción temporal de CP10/11 de exigir confirmación previa de todos los inputs protegidos. Únicamente en el dominio de relay se interpreta el marcador exacto `MEMPOOL_HEIGHT` como la próxima altura candidata (como la predicción de altura de los sequence locks de Bitcoin). La altura de creación confirmada no se modifica. El gate de bloques recibe alturas reales y no admite esa sustitución. El contexto de altura se valida, pero no se añade a la preimagen firmada; por tanto una confirmación a otra altura válida no exige refirmar.
2. Standardness: en la red de ensayo EPB se permite para la comprobación de inputs solo los dos programas nativos reservados exactos. No se amplía la excepción a otros programas witness desconocidos o scripts ordinarios. Permanecen validación de firma, forma, límites, reglas ordinarias de script, comisiones, polvo y peso. Los dos nodos de esta corrida usan `-acceptnonstdtxn=0`.
3. Selección de bloques: se consulta la vista UTXO + mempool, se cuenta también el gasto de un padre no confirmado y se mantiene un límite independiente en consenso. Un input no disponible no se presume ordinario.
4. Reconexión: `epb-tunnel-lab` agrega `accept-loop` y `connect-loop`. Cada conexión TCP realiza un nuevo handshake híbrido con identidad remota fijada y contexto de génesis/política/época; no hay fallback sin envoltura. Los listeners locales siguen vivos tras terminar la sesión y esperan otra. El nodo C++ inicia de nuevo su conexión configurada; no se requiere reiniciar bridges ni ejecutar addnode. Se conservan los modos originales de una sesión. Hay una conexión activa a la vez por par de bridges; el timeout de inactividad de 60 s se mantiene, y el intervalo de espera entre sesiones es 250 ms.

## Prueba principal
`python3 scripts/test-phase3b4-regtest.py --out evidence/phase3b4/local-new` tras compilar los binarios candidatos. Requiere Linux local aislado, la copia original fijada del framework de pruebas de Bitcoin, nodo, CLI, worker Rust con manifiesto, signer efímero y túnel Rust. Genera bloques regtest finitos únicamente en el laboratorio local; no ejecutar en Colab. Ningún par público ni fondos reales. Dos nodos sincronizados por dos bridges persistentes; para la prueba de orphans un tercer peer sintético se conecta directamente al listener loopback privado B (no se reclama que ese tráfico atraviese el túnel).

Corrida final `evidence/phase3b4/attempt2/result.json`: 13/13 verificaciones, altura 143 y compromiso de 445 UTXOs idéntico en ambos nodos. 3 sesiones autenticadas por bridge con los mismos PID durante las reconexiones.
- Relay estricto, rechazo de firma protegida incorrecta, programa desconocido no reservado y creación anticipada de suite; pareja padre/hijo válida admitida como paquete y propagada.
- Partición/reconexión y reorg natural con manifiesto local del worker A indisponible: rama ordinaria aceptada, nodo activo; transacciones protegidas desconectadas/pendientes se retiran del pool. Reponer manifiesto y **reenviar** mismo paquete y tx: se aceptan y confirman a otra altura. No hay replay automático de las retiradas.
- Orphan real P2P: hijo de padre ausente entra en orphans y se reconsidera cuando llega padre; relay y confirmación. Gasto mixto con input P2WSH normal inválido rechazado, válido propagado.
- Retiro de suite a altura 140: padre no confirmado de suite retirada e hijo eliminado; hijo de padre confirmado a altura 139 permanece válido y se confirma.
- 65 inputs protegidos distribuidos en seis transacciones, tres grupos de 16, pareja dependiente de 16 y cola de 1. Plantilla selecciona exactamente 64 (incluye input no confirmado); el restante confirma en bloque siguiente.
- Reinicio de nodo B: conexión recuperada sin reiniciar los bridges, sincronización de bloque nuevo y UTXO igual.

Registro de carga único, no benchmark: admisión RPC 131,32 ms, obtención de plantilla 52,28 ms, RSS del nodo A de 59.312 a 63.068 KiB. No incluye RSS de bridges/worker ni permite inferir coste financiero, capacidad a escala o el coste de migración de una empresa.

## Regresiones y reproducibilidad
- 10/10 núcleo (génesis, plantilla, emisión, observación, rechazo de pagos inválidos, reorg), 4/4 túnel anterior de sesión única, 4/4 cache probe CP11 (incluye preparación/cierre; la evidencia de dos comprobaciones de caché es específica).
- 15 pruebas Rust (existentes); rustfmt, clippy, release y compilación C++ exitosos.
- Primera tentativa 5 aprobaciones y fallo del arnés: consulta de verack antes de esperar conexión asíncrona. Se corrigió esperando conexión; no se modificó el nodo ni la regla para convertir el fallo en aprobación. Se conserva en attempt1. No sumar pruebas repetidas.
- Parche combinado aplica sobre archivo original fijado, comparación de 3025 archivos; únicamente dos diferencias esperadas de metadatos del archivo fuente de Git (src/CMakeLists.txt y src/clientversion.cpp), más un marcador .git del árbol de trabajo. CP11 patch conservado para recuperación. Las especificaciones y scripts previos son histórico: los que exigen confirmación obligatoria no son tests vigentes del nuevo relay CP12.

## Pendientes e interpretación
No se ha probado red pública, carga sostenida, peers múltiples simultáneos por bridge, reinicio del proceso del túnel por supervisor, ni todos los fallos posibles de reorg. Linux es la plataforma objetivo actual. La siguiente etapa debe medir presión y recursos con trabajo acotado, reconexión bajo fallos adicionales, y robustez de operación/instalación; reservar multi-plataforma y auditoría para sus puertas de aceptación. No cambiar emisión, roles, génesis ni algoritmos por este incremento. KVM/hipervisor no es requisito.
El objetivo económico es demostrar modularidad, integración y el coste técnico de cambios (componentes/contratos, pruebas, tiempo de ingeniería, impacto operativo), no monetizar por nuestra cuenta los resultados; la empresa evaluadora determina su justificación económica. 
