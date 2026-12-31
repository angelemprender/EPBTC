# Fase 3B3 — recuperación histórica y optimización medida de frontera BPQA

## Alcance

CP11 continúa CP10. Se conservan núcleo UTXO, consenso de autorización, PoW, emisión, porcentajes, reglas de creación y políticas de relay. Las dos suites y proveedores Rust se mantienen idénticos. No se introduce un proceso residente ni una caché de resultados de autorización. El cambio está en transporte local y supervisión del verificador.

## Implementación: agrupación por transacción

- CP10: una reconstrucción de solicitud, comprobación SHA-256 del worker e invocación de proceso Rust por input protegido; hasta 16 procesos por tx.
- CP11: se reconstruyen exactamente las mismas solicitudes individuales (una por cada input protegido, en orden), y se envía un solo lote a un único proceso Rust por transacción. Una comprobación SHA-256 del worker por transacción. No se agregan criptográficamente las firmas, no se cambia dominio de firma, ni se omite la verificación individual. El límite de inputs sigue siendo 16/tx y 64/bloque.
- Contrato de transporte local: prefijo ASCII EPBB y byte versión 1, número de solicitudes u32 BE (1..16), cada solicitud precedida por longitud u32 BE (1..2 MiB), sin bytes sobrantes. Máximo total 9+16*(4+2 MiB), aproximadamente 32 MiB. Cada item sigue siendo formato EPB3 v1 de CP08–CP10. Rust acepta el formato individual antiguo para pruebas de continuidad; el nodo CP11 utiliza el lote incluso con un input. Worker CP10 no entiende el lote y devuelve indisponibilidad, por eso se actualizan ambos ejecutables juntos.
- Resultado único VALID solo si todos los items pasan. INVALID/UNAVAILABLE conservan distinción anterior. Trama malformada o protocolo incompatible no autorizan. Se construyen todas las solicitudes antes de invocar el worker y se valida cada item en orden. Runtime local no se trata como consenso inválido. El supervisor conserva archivo temporal anónimo, permisos, pipe de salida y proceso separado, entorno acotado. Plazo local escalado a 1s por input con techo de 10s por lote. No hay resultado cacheado entre transacciones. El modelo de confianza local del manifiesto no cambia.
- Tradeoff: encuadrar los mensajes introduce bytes de cabecera y mantiene en memoria solicitudes y lote al mismo tiempo; la cota formal de entrada no es una medición del consumo pico de todo el sistema. No se elimina la duplicación de contexto interna. Se conserva una frontera de proceso por tx en lugar de introducir un servicio permanente; la mejora observada hace razonable evaluar primero esta alternativa más sencilla.

## Reproducción

Desde fuentes/restauración y build de CP11 indicados en README, se requieren los binarios CP10 de la versión previa compilados con condiciones comparables: bitcoind, bitcoin-cli y epb-policy-verify-lab. El arnés usa por defecto una copia privada en .build/cp10-baseline; para otra ubicación usar --baseline-dir. Es posible restaurar CP10 en un árbol independiente desde su ZIP previamente conservado y compilar con las mismas recetas. Los binarios CP10 usados en la prueba están identificados en evidence/phase3b3/cp10-baseline-binaries.sha256; no se incluyen ejecutables en el ZIP. La compilación nueva es incremental; no se ha realizado un build desde cero del árbol restaurado.

```bash
python3 scripts/test-phase3b3-regtest.py --out evidence/local-phase3b3-new
python3 scripts/test-phase3b3-regtest.py --cache-only --out evidence/local-phase3b3-cache-new
python3 scripts/test-phase3b2-regtest.py --out evidence/local-phase3b3-regression-new
```

Los destinos deben ser inexistentes. Solo Linux local regtest aislado, con generación finita de bloques sintéticos; nunca usar para generación de bloques en Colab. No se requieren servidores, claves de producción ni hipervisor. El primer arnés crea un fixture en CP10, realiza una copia después de detenerlo y compara exactamente el mismo estado UTXO y los mismos testigos en ambas versiones. Los nodos del arnés no tienen peers; la regresión de red separada usa solo loopback vía túneles BPQA.

## Evidencia funcional

- Prueba principal: 16/16 en evidence/phase3b3/attempt1/result.json. Verificación cruzada de 6 casos por lote y solicitudes individuales, rechazo de último witness corrompido, errores de framing y worker incompatible, 16 inputs ML y 16 SLH confirmados, mempool persistente y revalidado.
- Reinicio limpio recupera tx protegida; con manifiesto alterado, la carga de un dump guardado no admite esa tx y el nodo sigue operativo. Al restaurar worker/manifiesto y reponer la copia del dump, se acepta el mismo txid. No es recuperación automática de transacciones retiradas por un worker indisponible. Un dump de tx que crea suite 1 en altura 139 ya no se admite al reiniciar a altura 139 (altura próxima 140). Corte abrupto SIGKILL del proceso propio después de guardar mempool y confirmar/volcar la vista UTXO: recupera ambos; no es ensayo general de pérdida de energía ni interrupción durante una escritura.
- Archivo final a altura 2140, 6426 UTXOs, hash_serialized_3 bb15243d438bb053fa49dd7bd4b0296448209a556c20ea398a2e52f489b68577, bloque 02df6e71e6ab391d39de1413a7eef172841a2ee2ea88baf4b7d33dc79101ef7c. Se generó profundidad suficiente para superar las dos semanas equivalentes de trabajo y probar assumevalid REAL, no solo el argumento. Se ejecutó verifychain nivel 4 de 2140 bloques: log confirma 2144 transacciones y sin inconsistencias. Reindex completo en copia, par=1, misma altura/hash/UTXO/importe. Reindex-chainstate con assumevalid apuntando al tip y worker físicamente ausente: log registra scripts ordinarios deshabilitados desde bloque 1 y parada segura al conectar bloque 120 (punta 119), sin invalidar bloque. Se restaura worker y se reinicia con reindex-chainstate explícito; mismo compromiso final, scripts normales vuelven a habilitarse desde 124. No se hizo reconsiderblock.
- Ensayo separado 4/4 en evidence/phase3b3/cache-probe/result.json; contiene preparación y cierre, más dos comprobaciones específicas. Después de aceptar repetidamente el mismo wtxid en testmempoolaccept, alterar manifiesto produce error local; al restaurarlo se acepta de nuevo. Después de propuesta válida de bloque, alterar manifiesto impide propuesta idéntica sin detener nodo ni modificar chainstate. Restauración y conexión del mismo bloque válidas. No se suman pasos repetidos como tests únicos.
- Regresión CP10 sobre binarios CP11: 20/20, 142 bloques sincronizados entre dos nodos con túneles BPQA, reorg por mayor trabajo, protección de scripts, retiro por altura y plantilla 64/65. Rust: 15 pruebas aprobadas (13 previas + 2 nuevas de framing), formato, Clippy y release con salida 0. Una falla inicial de compilación de tests Rust por tipo de slice se corrigió; log histórico incluido. No se volvieron a ejecutar las suites originales de upstream ni comparaciones monetarias (código monetario y política sin modificación).
- Parche combinado aplicado desde tarball original y comparado: 3023 archivos byte idénticos y dos expansiones esperadas de metadatos git archive. Se preservan fuentes, licencias y antecedentes.

## Medición controlada (no extrapolación a producción)

Evidence: evidence/phase3b3/attempt1/benchmark.json. Host x86_64, kernel 6.18.64, 9 CPUs lógicas accesibles; binarios release CP10 y CP11 identificados por SHA-256. Se generaron 6 casos reales con 1/8/16 inputs, firma efímera y UTXO idéntico. Nueve mediciones por caso/versión. El tiempo del nodo mide cada RPC testmempoolaccept incluyendo arranque de bitcoin-cli; no se mide throughput de la red, ni solo criptografía. Precalentamiento de cada caso en RPC; directa alterna orden de CP10/11, RPC corre CP10 seguido de CP11, no controla ruido del host ni es estudio estadístico de rendimiento. Tiempos medianos, mínimos, máximos, muestras y CPU/RSS crudos en JSON.

| Caso | CP10 nodo mediana ms | CP11 nodo mediana ms | Reducción |
|---|---:|---:|---:|
| ML→SLH 1 | 6,01 | 6,26 | -4,2% |
| ML→SLH 8 | 24,60 | 10,73 | 56,4% |
| ML→SLH 16 | 49,78 | 16,47 | 66,9% |
| SLH→ordinario 1 | 8,49 | 8,61 | -1,4% |
| SLH→ordinario 8 | 48,89 | 33,72 | 31,0% |
| SLH→ordinario 16 | 101,33 | 63,38 | 37,5% |

En ejecución directa de procesos, mediana 16 ML: 28,36→5,84 ms; 16 SLH: 61,12→39,32 ms. En el nodo, CPU acumulada propia+procesos hijos esperados durante las nueve llamadas, granularidad de ticks: 16 ML 0,36→0,09s; 16 SLH 0,68→0,40s. RSS del nodo al terminar las nueve llamadas SLH16: 60,1→64,6 MiB; excluye hijos y máximo sistema. Lote ML16: 110.992 bytes de solicitudes originales→111.065 bytes con framing; SLH16 300.288→300.361. Una primera plantilla fría ML16 medida 48,14→13,78 ms, una única medición por variante, no evidencia estadística. Reindex tiempos exploratorios registrados, no comparación de reindex CP10/CP11.

La optimización reduce overhead de la frontera en transacciones agrupadas. En las de un input no se observó mejora de latencia RPC; el aumento pequeño puede ser variación del entorno. El consumo de memoria del nodo aumentó ligeramente en el caso mayor. La medición no cuantifica costes de ingeniería, migración completa de una red, latencias con pares distribuidos ni escalabilidad pública.

## Siguiente incremento propuesto (3B4)

Completar robustez de relay y operación del transporte: reconexión persistente/automática de túneles, recuperación durante reorg si el worker deja de estar disponible, paquetes/orphans, política estricta y gasto con inputs sin confirmar (si se admite, con hechos de altura deterministas y revalidación). Pruebas de presión de recursos, múltiples procesos/entornos y coste de migración controlado. Evaluar límites de mempool y lotes grandes antes de considerar worker persistente. No agregar nuevas funciones monetarias/comerciales.
