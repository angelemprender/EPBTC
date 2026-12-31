# Fase 3B6 — incorporación y migración de una suite criptográfica

## Alcance y decisión
Experimento privado CP14, con las reglas monetarias, génesis experimental, versiones originales de Bitcoin/BPQA y separación C++/Rust de CP13. Se incorpora una tercera suite como demostración técnica, **no como selección definitiva de red ni cambio de parámetros económicos**. Se utiliza ML-DSA-87 de la dependencia ml-dsa 0.1.3 ya fijada por BPQA, con la misma interfaz SignatureProvider y el mismo Ed25519 clásico que las otras suites; el adaptador deriva del proveedor ML-DSA-65 del propio BPQA. No se modifican las fuentes originales de BPQA. No se cambia el cifrado/algoritmos del túnel de transporte.

La decisión de activar una nueva regla que afecta el consenso tiene que ser idéntica en todos los validadores participantes. Una versión vieja no reconoce la nueva salida reservada. La modularidad no hace segura una regla de consenso definida libremente por cada nodo, ni convierte el reemplazo de un worker por su cuenta en actualización válida. En el laboratorio se actualizan **nodo y worker juntos antes de la activación**, no se importan historias de otra red ni se reinicia el génesis.

## Registro de suites

| ID | Firma clásica + PQ | Clave PQ / firma PQ (bytes) | Creación de nuevas salidas de laboratorio |
|---|---|---|---|
| 1 | Ed25519 + ML-DSA-65 | 1952 / 3309 | 1–139 inclusive (sin cambios) |
| 2 | Ed25519 + SLH-DSA-SHAKE-128f | 32 / 17088 | 120–269 inclusive (CP13 sin retiro final, CP14 ensayo de retiro a 270) |
| 3 | Ed25519 + ML-DSA-87 | 2592 / 4627 | desde 250 |

El registro `spec/suite-registry-lab.json` se procesa en el desarrollo por `scripts/generate-lab-suite-registry.py`: genera una tabla C++ constexpr y métodos Rust compilados. No se lee JSON mutable ni se negocia la validez por peer durante el consenso. El generador verifica IDs únicos, nombres, longitudes y fronteras. Para la familia de programas reservados exactos, el C++ consulta el registro para clasificar, exigir forma, determinar alta/retiro de nuevas salidas y marcar los cambios de política de mempool. Las condiciones de validez históricas se verifican por altura real de creación. Los componentes criptográficos continúan viviendo en Rust bajo el contrato de proceso ya existente.

Los dos límites de tamaño máximos de la solicitud se generan a partir de la tabla (clave PQ aumenta de 1952 a 2592, firma PQ permanece en 17088). Cada suite sigue exigiendo tamaños exactos y ambas firmas. El contrato mantiene magic/versión, preimagen, contexto firmado, caps de 16/64, y la fórmula de ID de suite. No se eliminan los verificadores históricos: retirar **nuevas salidas** de una suite no significa poder aceptar gastos de UTXO anteriores sin su firma ni eliminar el algoritmo del validador. La migración de fondos se realiza por transacciones autorizadas hacia la nueva suite. El saldo histórico no se renombra ni se modifica. No se afirma que algoritmos de distinta familia estén disponibles en el mismo formato si requieren cambios de contrato.

Huella comprobada respecto de CP13:
- Tres archivos C++ existentes: wire.hpp, bitcoin_adapter.hpp y policy/policy.cpp; una nueva tabla generada suite_registry.hpp. El gate ConnectBlock, algoritmo de selección de bloques, recompensas, Merkle y estructuras de cadena no se modifican en este incremento.
- Rust: nuevo adaptador ML-DSA-87, registro generado y probe; cambios de registro/dispatch, dependencia directa a la versión existente (el lock añade solo esa dependencia al paquete), firmante efímero y prueba. No se cambia lógica de transporte, identidad de túnel, Merkle, observador de cadena ni contexto de firmas.
- En futuras ampliaciones **dentro del formato y límites compatibles** el punto previsto de cambio es el registro más el adaptador/dispatch Rust, regeneración de tablas, compilación y validación de versiones. Aún debe recompilarse el nodo porque la tabla forma parte de reglas deterministas de consenso; no se habilita carga dinámica de reglas.
- Se conserva el parche CP13 y es posible reconstruir la versión anterior con su archivo separado. Parche CP14 combinado verificable desde fuente original; 3026 archivos, solo dos diferencias conocidas de metadata del archivo Git y marcador .git del árbol.

## Ensayo ejecutado

Requerimientos: Linux local aislado, copias fijas de los binarios CP13 (bitcoind, bitcoin-cli, epb-policy-verify-lab y epb-tunnel-lab) en un directorio separado, binarios CP14 recién compilados, árbol original Bitcoin Core con framework de pruebas y signer de laboratorio CP14. Conservar CP13 antes de compilar CP14, o reconstruir CP13 desde su checkpoint en otro árbol. No se necesita KVM. Los archivos se copian a datadirs privados temporales. Todos los pares se limitan a loopback; la generación de bloques regtest es finita y local, no ejecutar en Colab. Sin fondos ni claves de producción.

```bash
python3 scripts/generate-lab-suite-registry.py --check
g++ -std=c++20 -O2 -I upstream/epb-core-lab/src scripts/phase3b6-registry-probe.cpp -o .build/phase3b6-registry-probe
python3 scripts/test-phase3b6-registry.py --output evidence/local-registry-3b6.json
python3 scripts/test-phase3b6-regtest.py --baseline-dir .build/cp13-baseline --out evidence/local-phase3b6-new
```

La primera receta presupone compilación de los binarios Rust (incluye probe) por el script build-epb-sidecar.sh. El arnés puede recibir --bin-dir y --rust-dir si se usan otras rutas. El validador C viejo es copia offline, nunca se conecta al par. La prueba usa la versión anterior real del túnel en todas las sesiones.

**10/10 comprobaciones principales**:
1. Dos nodos CP13 sin modificar construyen el historial inicial con salidas ordinarias, ML-DSA-65 y SLH-DSA maduras hasta altura 239.
2. Actualización de B a CP14 conservando datadir/punta/UTXO, A aún antiguo y ambos puentes originales vigentes. Pago antiguo confirmado en bloque 240 por las dos versiones. A altura 248 (candidata 249) rechazo de la nueva creación en ambos pools y bloque.
3. Tras altura 249, A se actualiza en su propio datadir, conservando punta/UTXO; se preserva copia C offline de CP13 al mismo estado. No se realiza reindex en la actualización.
4. A altura 250, gasto autorizado SLH de dos salidas hacia ML-DSA-87, y salida ordinaria hacia la suite 3; ambos nodos actualizados coinciden. El validador antiguo y aislado rechaza el bloque real con bad-epb-pq-creation y conserva altura/punta anterior. Esto es una incompatibilidad de consenso deliberada de ensayo, no un fallo del transporte.
5. Gasto mixto suites 2/3; testigo de longitud incorrecta, firma Ed25519 alterada y firma ML-DSA-87 alterada rechazados; original válido se confirma. Las firmas no desaparecen durante el cambio.
6. En la transición 269→270, retiro de nueva creación SLH, purga de salida pendiente que ya no puede crearse y preservación de la salida confirmada anterior.
7. En bloque 270 una transacción usa **tres generaciones** de UTXO (suite1 h1, suite2 h269, suite3 h251), cada uno con firma de su suite, hacia suite3.
8. Rotación separada de contexto de transporte: ambos TCP listeners se recrean; primero con digest/época incompatibles, falla el handshake sin ruta alternativa, luego con contexto común (digest de registro y época 2), nuevo handshake, mismos procesos C++ y bloque 271 sincronizado. Se emplean idéntico binario CP13 del túnel y sus mismos algoritmos; es una rotación de **contexto**, no prueba de sustitución de los algoritmos de túnel.
9. Reindex-chainstate real de B a altura 271 más verifychain nivel 4 y reconexión. Igual compromiso UTXO sin alterar historia.
10. Cierre limpio. Dos nodos finales a altura 271, misma punta y 830 UTXOs.

Además: 1942 comparaciones de creación C++/Rust y expectativa independiente Python; 3 comparaciones de dimensiones, 280 de transición adyacente (cambios en 1,120,140,250,270), 4 vectores públicos históricos aceptados por worker CP13 y CP14. Rust: 16 pruebas, formato, clippy y release correctos. Regresión CP12 relay 13/13 y núcleo 10/10 sobre el nuevo build. Las pruebas antiguas que asumían que ID3 era desconocido se conservan como historia; el test actual usa ID4. No se suma repetición de regresiones como nuevos casos principales.

## Medición técnica, no económica

Muestras locales únicas, no benchmark ni estimación de tiempo de investigación ni de gasto empresarial:
- actualización rodante B (stop/copia de binarios/start/UTXO/reconexión): 1,264 s; A (incluye copia del datadir para nodo control C): 0,689 s;
- rotación del contexto común y sincronización del siguiente bloque: 1,960 s, excluye la fase de incompatibilidad deliberada;
- reconstrucción chainstate, verifychain y recuperación de conexión: 3,264 s (prueba posterior, **no requisito de la actualización**);
- compilación incremental C++: 25,838 s de pared en este entorno; build Rust release incremental final 3,66 s tras los tests, no compilación desde cero.

El aporte es el alcance local del cambio (registro, adaptador, compilación, pruebas y despliegue coordinado), conservación de contratos/infraestructura y continuidad de operaciones ordinarias y protegidas compatibles durante el cambio escalonado. Los tiempos anteriores no cuantifican el coste de investigación, riesgo, auditoría, mantenimiento, aprobación comunitaria, infraestructura multinodo real ni el ahorro financiero de la empresa. Corresponde al evaluador valorar económicamente la arquitectura.

## Límites y siguiente incremento
Ensayo con activación por altura predeterminada, no mecanismo final de actualización/activación en una red descentralizada. No elimina la necesidad de participación/consenso ante reglas nuevas, ni permite desinstalar verificadores necesarios del historial. Una caída conjunta de todos los nodos o falta de actualización antes de la activación no es cubierta por esta prueba. No hubo reorg natural atravesando las nuevas fronteras 250/270 (la regresión cubre reorg y fronteras previas), ni cambio de primitivas de túnel, ni prueba industrial, revisión independiente o lanzamiento. Las alturas y suite3 son **candidatas de laboratorio**, su aprobación de red final no se presupone. El siguiente incremento 3B7 cerrará integración de red privada y coherencia de políticas; el posterior 3C será empaquetado y laboratorio Mint.

Evidencia exacta: evidence/phase3b6/attempt1/result.json, registry-result.json, el inventario change-footprint.json, logs de compilación y regeneración, restauración de fuentes, regresiones CP12 y núcleo. CP13 se conserva como punto de recuperación.
