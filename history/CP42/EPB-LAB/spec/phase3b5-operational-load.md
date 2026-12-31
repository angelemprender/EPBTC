# Fase 3B5 — carga controlada y estabilidad operativa

## Alcance y cambios
El único componente nuevo de ejecución es un supervisor opcional de laboratorio, `scripts/epb-lab-bridge-supervisor.py` (Python estándar, sin dependencias externas). No se reescriben ni recompilan los motores: el nodo C++, el verificador Rust y el túnel Rust tienen hashes idénticos a CP12. No cambian reglas monetarias, transición de suite, formatos de firma, génesis, ni la frontera de procesos. El supervisor no interviene en consenso ni en criptografía y no es un servicio requerido por el protocolo. KVM/hipervisor sigue siendo opcional.

- El supervisor admite exclusivamente los modos persistentes del túnel (accept-loop/connect-loop) y parámetros de laboratorio; utiliza ejecución directa sin shell. El túnel conserva su restricción de IPv4 loopback y sus identidades fijadas. No existe fallback a transporte sin envoltura.
- Tras salir su hijo, espera 2 segundos y lo vuelve a ejecutar. Presupuesto de tres reinicios **por vida del supervisor** (cuatro intentos totales). Agotado el presupuesto, registra el estado y sale con código 75; la recuperación posterior requiere decisión operativa. No promete detectar un hijo bloqueado que no salga. No hay reinicio de nodo ni actualización de credenciales por parte de este componente.
- SIGTERM/SIGINT detienen el supervisor y terminan/recolectan su hijo (espera hasta cinco segundos y, de ser necesario, terminación forzada). La prueba no cubre la terminación forzada del propio supervisor; no se instala persistencia global.

## Método de ensayo
`python3 scripts/test-phase3b5-regtest.py --out evidence/local-phase3b5-new`

Requiere Linux local aislado, código fuente fijado de Bitcoin Core para el framework de pruebas, binarios CP12 recién compilados o verificados, worker con manifiesto y signer de laboratorio. La generación regtest es finita y estrictamente local, no ejecutar esta generación en Colab. Se utilizan dos nodos, dos supervisores, dos túneles y claves efímeras privadas de ensayo. Sin pares externos ni fondos reales. Política estricta `-acceptnonstdtxn=0`.

Fixture de 600 salidas maduras de coinbase (200 por tipo, 192 destinadas a carga y ocho a recuperación o reserva por tipo), obtenido a altura 219. Nueve oleadas: tres por tipo (ordinario P2WSH OP_TRUE, Ed25519+ML-DSA, Ed25519+SLH-DSA). Cada oleada consiste en ocho transacciones con ocho entradas independientes (64 totales), mismo número de salidas y comisiones, cuatro clientes RPC concurrentes. Se rota el orden de las suites entre ciclos. Cada oleada mide admisión, relay hasta presencia de todas las tx en ambos pools, plantilla, confirmación y sincronización; verifica igualdad de compromiso UTXO y que los pools se vacían. La firma de fixture se realiza de antemano por oleada y se mide aparte. P2WSH OP_TRUE es una línea base **ordinaria sintética sin verificación de firma**, no una comparación entre firmas equivalentes, ni la red Bitcoin pública.

La corrida final utiliza estadísticas p50/p95/p99 de latencias por RPC (24 muestras por tipo, nearest-rank). Las tres muestras por tipo de tiempo de oleada solo describen estas ejecuciones; p95/p99 de n=3 son el máximo, no una estimación fiable de colas de producción. La propagación también incorpora intervalos normales de anuncio y consulta RPC/polling, no mide exclusivamente túnel/criptografía. El tiempo de confirmación se refiere a generación regtest y sincronía, no al intervalo de bloques real. CPU: deltas de ticks Linux de cada proceso y CPU de hijos ya recolectados del nodo (incluye verificadores; no es medición exclusiva de primitivas). RSS y concurrencia de hijos: muestra cada 50 ms de /proc, registra máximos observados, no picos garantizados ni memoria total de sistema; la suma de RSS puede contar páginas compartidas. La infraestructura de prueba (CLI, Python, signer) no está incluida en CPU de nodos/puentes; no es un benchmark de saturación ni prueba de larga duración.

## Recuperación planificada
Interrumpir independientemente cada hijo de túnel propio mediante PID comprobado frente a su supervisor. Conservar procesos C++ y supervisores originales, confirmar una transacción protegida en A mientras está desconectado, reanudar la sesión con handshake fresco, constatar que B alcanza la nueva punta y que ambos UTXO coinciden. Ensayo independiente de configuración local inválida (archivo de clave ausente) para comprobar salida tras tres reinicios sin bucle infinito. Cierre limpio de nodos y supervisores, sin hijo vivo.

## Decisión técnica
El objetivo de esta prueba es demostrar el coste técnico de operación y el aislamiento de fallos sobre el diseño modular, no estimar retorno de inversión, precio, ni coste monetario de migración. La evaluación económica corresponde a las empresas. La siguiente etapa 3B6 se dedicará a migración criptográfica integral con comparaciones técnicas. Permanecen fuera de alcance red pública, carga industrial, múltiples conexiones simultáneas por par de bridges, instalación de servicio de producción, y auditoría independiente.

## Resultados verificados (corrida final)

**7/7 comprobaciones**. Nueve oleadas y 72 transacciones, 576 entradas (de ellas 384 protegidas), más dos transacciones de ocho entradas protegidas en las comprobaciones de recuperación. Dos nodos en altura 230, compromiso idéntico de 773 UTXOs, cierre limpio.

| Indicador de carga | Ordinario sintético | Híbrido ML | Híbrido SLH |
|---|---:|---:|---:|
| RPC admisión p50 (ms), 24 muestras | 5.25 | 44.35 | 187.59 |
| RPC admisión p95 (ms) | 13.20 | 66.32 | 266.71 |
| RPC admisión p99 (ms) | 17.81 | 66.58 | 397.02 |
| Oleada admisión mediana (ms), 3 muestras | 14.37 | 98.38 | 387.09 |
| Oleada relay mediana (ms) | 3440.60 | 4277.03 | 4116.36 |
| Plantilla mediana (ms) | 5.13 | 50.33 | 242.17 |
| Confirmación/sync mediana (ms) | 25.28 | 98.09 | 380.04 |
| Bytes serializados tx acumulados por tipo | 9768 | 1039464 | 3316008 |
| Máximo RSS observado de un nodo (MiB) | 81.93 | 84.18 | 92.55 |
| Máximo RSS observado de un bridge (MiB) | 1.96 | 1.96 | 1.96 |
| Máximo RSS observado de un supervisor (MiB) | 9.62 | 9.62 | 9.62 |
| Máxima suma RSS observada hijos de nodos (MiB) | 0.00 | 2.83 | 3.11 |
| CPU acumulada nodos propios (s) | 0.19 | 0.34 | 0.62 |
| CPU acumulada hijos recolectados (s) | 0.00 | 0.60 | 3.38 |
| CPU acumulada bridges (s) | 0.00 | 0.01 | 0.02 |
| CPU acumulada supervisores (s) | 0.02 | 0.02 | 0.02 |

Los valores 0,00 de CPU reflejan la resolución de ticks, no ausencia de cálculo. RSS de hijos 0 en el caso ordinario significa ningún hijo observado. Las pruebas rotan orden pero no reinician nodos entre oleadas; RSS incluye estado acumulado del nodo, no coste incremental aislado de cada suite.

Recuperación del iniciador: 8.11 s. Del receptor: 5.12 s. Incluyen backoff, reintento de Bitcoin, handshake, confirmación local y sync, no son tiempos puros del handshake. Se verificó que A confirmó mientras seguía desconectado y B conservaba la punta anterior; posteriormente alcanzaron la misma punta. Ambos supervisores mantuvieron PID y reemplazaron únicamente el proceso de túnel interrumpido. La configuración inválida agotó el presupuesto (4 arranques, 3 reinicios, código 75).

La primera ejecución pasó las nueve oleadas, pero falló antes de interrumpir el primer hijo: este entorno no expone /proc/<pid>/task/*/children. Se conservó el arnés inicial y todos sus resultados; se corrigió la identificación leyendo /proc/<pid>/stat y filtrando PPID, también para muestrear procesos hijos. Se añadió una comprobación explícita de que el bloque se confirmó antes de reconectar. Segunda corrida completa sin repetir contabilización de casos. No se cambió ningún motor para obtener el resultado. La evidencia anterior de regresiones de CP12 permanece histórica porque sus binarios son idénticos. Los dos scripts nuevos pasaron compilación sintáctica Python.

Evidencia: evidence/phase3b5/attempt2/result.json, waves.json, logs A/B y bridges; attempt1 conservado. Binarios e identidades de componentes sin cambios en binary-provenance.log y unchanged-components.log.
