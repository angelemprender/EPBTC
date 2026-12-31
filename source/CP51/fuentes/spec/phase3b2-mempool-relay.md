# Fase 3B2 — mempool, difusión y continuidad del consenso

## Alcance

Incremento del CP09. Se conserva el gate de consenso de bloques, emisión y asignaciones, identidad de la red de laboratorio, proveedores Rust y transporte BPQA. El cambio añade admisión de transacciones protegidas, creación de plantillas y política ante cambios de punta. Red regtest local; ningún par público, custodio ni servidor central obligatorio.

## Decisiones de implementación

1. **Mempool:** próxima altura = punta + 1. Antes del worker se comprueba que se puedan crear los outputs, que no se superen 16 inputs protegidos por tx y que los inputs de un gasto protegido estén confirmados. La última es una regla de política temporal, más estricta que consenso de bloques: un gasto protegido con cualquier input sin confirmar (incluido un input ordinario) se aplaza hasta confirmación. Evita inventar alturas para el contrato; no altera la posibilidad de gastar en el mismo bloque por consenso. No se habilita aún la composición de paquetes no confirmados que gastan EPB.
2. Conservación de las verificaciones Bitcoin: solo para el input nativo reservado se retira la bandera de política `DISCOURAGE_UPGRADABLE_WITNESS_PROGRAM`, después de las comprobaciones baratas de forma. El resto de los flags y todos los demás inputs permanecen sin cambios. La ruta específica no utiliza ni escribe resultados de caché integral de scripts; la autorización BPQA se ejecuta luego de las comprobaciones ordinarias de política, tarifas y tamaño. El gate de bloques sigue independiente de cachés.
3. Se reutiliza el mismo `CheckBlockTx` y proceso Rust de CP09 para autorización después de las comprobaciones ordinarias. Un witness incorrecto se clasifica como witness mutado/ausente, no como invalidez del txid que excluya testigos válidos. Worker local indisponible produce `state.Error` y no se admite la tx, se conserva vivo el nodo en esta ruta, y no se alimenta el caché negativo de pares. Las rutas de paquete/orphan se resguardan de pasar errores locales a esos cachés; las pruebas finales se enfocan en transacciones individuales, no cubren exhaustivamente paquetes ni orphans.
4. Reorganización: el flujo normal Bitcoin intenta reinsertar las transacciones desconectadas. El filtro revalida además las entradas protegidas existentes con la nueva vista y altura (scripts y hechos comprometidos; nueva verificación BPQA); si un input deja de estar confirmado, se retira la entrada más sus descendientes. Una falla operativa del worker durante esta revalidación ocasiona retiro de la entrada local, no invalidación de bloque. En la prueba se confirmó la pérdida de confirmación de un padre, no se introdujo una falla del worker durante la reorg. El coste de recorrer/revalidar entradas bajo lock todavía debe medirse.
5. Avance normal de punta: si cambia la política de creación (comparando reglas de suites existentes), se retiran los outputs no elegibles para la altura siguiente, con sus descendientes. Se conserva el gasto de la suite antigua. Se rechazó la creación anterior a activación en ambas verificaciones de laboratorio; la prueba de mempool lo verifica explícitamente en A y la retirada por avance en A y B.
6. Las plantillas contabilizan inputs protegidos de las transacciones admitidas; limitan 64 por bloque, además del peso y sigops originales. Los inputs protegidos admitidos deben estar confirmados (punto 1), lo que permite contarlos desde CoinsTip. El algoritmo de selección por tarifas existente se conserva. En curso normal no se modifica el subsidio, tarifas ni pagos de roles.

## Prueba de integración reproducible

Restaurar fuentes fijadas con `scripts/restore-epb-lab-sources.sh`; aplicar únicamente el parche combinado `patches/epb-core-lab.patch` (los CP08/09 son historial). Compilar nodo y sidecar con las recetas de README; no es necesario recompilar Rust si el binario validado CP09 está disponible. Ejecutar solo en Linux local de laboratorio aislado:

```bash
python3 scripts/test-phase3b2-regtest.py --out evidence/local-phase3b2-new
```

Dos nodos, dos bridges BPQA por conexión, llaves sintéticas efímeras, RPC y P2P exclusivamente loopback, sin billeteras ni claves privadas persistentes. El arnés realiza generación finita de regtest local, no usar para generar bloques en Colab. Establece `-acceptnonstdtxn=1` en regtest; la integración de esta nueva clase de scripts con configuración estricta de estándar de relay queda pendiente. La prueba CP09, `scripts/test-phase3b1-regtest.py`, se conserva como artefacto histórico y su aserción de mempool deshabilitado solo corresponde a CP09.

## Resultados

- `evidence/phase3b2/final/result.json`: **20/20** comprobaciones, dos nodos sobre túneles BPQA sincronizados al bloque 142. Se probaron dos suites, creación antes de activación, rechazo de firma adicional incorrecta/ausente, comprobaciones de scripts ordinarios y de otro programa witness no reservado, error local de worker y posterior aceptación, plantillas reales, retiro de creación al cambiar altura y gasto de salidas históricas.
- Una desconexión de pares dejó A con la migración confirmada en 120, B con dos bloques alternativos 120/121. Sin invalidateblock/reconsiderblock, A adoptó la rama por mayor trabajo; la tx regresó al pool y un hijo previamente elegible perdió su input confirmado y fue retirado. La misma firma se volvió a confirmar en 122. Se registró el motivo del retiro en el log del nodo. La conexión se restableció mediante nuevos procesos de túnel (los bridges experimentales son de una conexión); no es recuperación automática de transporte.
- Se admitieron 65 inputs distribuidos en cinco transacciones, plantilla eligió 64 en cuatro, un bloque siguiente confirmó el restante. Se rechazó la tx de 17. Los dos nodos terminaron con UTXOs consistentes y pools vacíos.
- La primera corrida 19/19 se mantiene como antecedente; la final adicional comprueba el hijo que pierde confirmación y no se suman corridas repetidas. Un primer error de compilación por vista const se corrigió, la segunda compilación terminó 12/12 tareas restantes. Python sintaxis válida.
- Regresión de núcleo parcial: 10/10 con mismo binario (incluye génesis, recompensas y rechazo de sobreemisión). Se conservan los resultados históricos originales, no se repiten ni suman al total. Se conservan exactamente proveedores Rust y aritmética de CP09.
- Restauración sobre un tarball limpio y análisis byte a byte: 3023 archivos iguales y las dos expansiones de metadatos git archive esperadas. No se ha recompilado desde cero el árbol restaurado; el binario usado se reconstruyó incrementalmente.

## Pendientes y siguiente incremento (3B3)

- Reindex/reindex-chainstate, arranque tras interrupciones y nodos con configuraciones distintas, `assumevalid` y comprobaciones de caché bajo estas rutas, persistencia/revalidación de mempool.
- Reorg con indisponibilidad del worker, pruebas de paquetes/orphans y estrategias de admisión de gastos protegidos con inputs sin confirmar, política estricta de estándares, límites agregados del pool, optimización de revalidación bajo carga, procesos persistentes y reconexión de túnel.
- Medición controlada de latencia, producción de plantillas, CPU, memoria, tamaños y coste/tiempo de migración. No convertir estas comprobaciones funcionales en benchmarks de rendimiento.
- Sin cambios en definiciones de creador, custodio, emisión, unidad o arquitectura ni lanzamiento de red pública en este incremento.
