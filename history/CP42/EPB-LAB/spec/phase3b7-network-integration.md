# 3B7 — Integración final de red privada (CP15)

## Alcance y control de cambios

Integración del prototipo de investigación EPBTC en regtest aislado. No es una red pública ni un producto financiero. Se conserva íntegramente el parche C++ CP14, los proveedores BPQA, el registro candidato, el worker obligatorio, el túnel, la política monetaria y el génesis experimental. Se añade exclusivamente un arnés de integración Python y un ejecutable de observación Rust de laboratorio que usa el Observer, BitcoinCli, Journal y contrato IPC reales en pipes locales del proceso padre. Este ejecutable no tiene listener, no es un sustituto para el servicio nativo ni se instala en producción. No se agrega FFI, un servicio central ni un requisito de KVM o hipervisor.

Se emplean tres nodos reales e independientes A, B y C, cuatro procesos de puente Rust y dos enlaces autenticados por pares (A-B y C-B). B tiene dos peers simultáneos. Sólo loopback; credenciales y claves sintéticas temporales; los tres datadirs se eliminan al finalizar. Un cuarto nodo D de Bitcoin Core original regtest permanece sin peers. No se conecta ninguna red externa. Las comparaciones contra CP14 y regeneración del registro confirman los componentes conservados.

## Ejecución y resultados

Primera ejecución final: **10/10 comprobaciones**, código de salida 0. Tres puntas y compromisos UTXO idénticos a altura 272; 834 UTXOs, 2.408.640.000.000 Polym (24.086,4 EPBTC experimentales). Los nodos y sus cuatro procesos puente conservaron sus PID durante ambas reorganizaciones y la parada/reinicio de un observador.

1. Tres nodos independientes, dos pares autenticados y tres observadores sin autoridad de consenso, partiendo del génesis de laboratorio.
2. Maduración del historial a altura 249 con UTXOs de las suites 1 y 2 y ordinarias. Reconciliación explícita sin notificaciones y la misma raíz observada en los tres nodos.
3. Primera partición: A/B confirman el padre de migración a ML-DSA-87 a 250 y su hijo a 251. C crea una rama más larga a 252. Tras reconexión, selección natural por mayor trabajo, ancestro común 249, restauración UTXO y retorno de padre e hijo al mempool de A/B.
4. Las mismas transacciones firmadas se confirman de nuevo en 253 y los tres estados convergen sin duplicación de importes.
5. Segunda partición en 268: se confirman padre con nueva salida SLH y su gasto a 269/270 en A/B. C lleva la rama alternativa hasta 271. Tras reconexión, ancestro 268, desaparición de las salidas huérfanas y restauración de los fondos de origen. Padre SLH y descendiente no regresan al mempool porque la nueva creación SLH fue retirada desde 270. Se conservan gastos históricos autorizados.
6. C genera bloque 272 y propaga pagos válidos utilizando las tres generaciones de suites y un input ordinario mientras su observador está detenido; al volver, el observador recompone el historial faltante y converge. Sin reiniciar nodos ni puentes.
7. Ledger independiente Python de todos los bloques canónicos 1..272. Contabilidad exacta de entradas, salidas, subsidio, fees y recompensas por papel; contraste con gettxoutsetinfo. No se contabiliza rama huérfana.
8. Bitcoin original offline D tiene distinto génesis que EPBTC. Intercambio exclusivamente de bytes de bloque 1 via RPC local: rechazo recíproco (prev-blk-not-found), sin alterar puntas. No es una prueba de negociación P2P entre redes.
9. Verificación independiente Python de 24 pruebas de inclusión finales (8 alturas x 3 observadores), comparación con hashes de bloque y raíz común, y validación de las tres cadenas de hashes de los diarios (8/8/6 entradas respectivamente). verifychain(4,0) correcto en los tres nodos. La raíz de observación de cabeceras no es el hash UTXO y no sustituye la validación Bitcoin.
10. Parada limpia de los procesos de nodo y observador y cierre de puentes; ninguna conexión pública.

Raíz observada final: e6e5aef3764d8b07f0e32da21cef60b969220eea256eb09e8694d6e52ce2ed35.
Compromiso UTXO: ed725f713f5dfa7b25e969b6972dfa215f27bae8a06aeec85161ff823e83d18e.
Los logs de bloques, raíces, diarios y monedas están en evidence/phase3b7/attempt1; los hashes son específicos de esta corrida, no constantes de protocolo.

## Contabilidad, sin modificación de la política

| Concepto | Polym a 272 | EPBTC experimentales |
|---|---:|---:|
| Creador periódico | 13.586.400.000 | 135,864 |
| Custodio | 13.586.400.000 | 135,864 |
| Inicial creador (una vez) | 1.050.000.000.000 | 10.500 |
| Recompensas totales mineros (incluye fees) | 1.331.467.300.000 | 13.314,673 |
| Fees (incluidos arriba; no emisión adicional) | 100.000 | 0,001 |
| Emisión canónica | 2.408.640.000.000 | 24.086,4 |

Las comisiones son redistribución, no emisión; para reconciliar emisión, se suma el subsidio del minero (total minero menos fees) y las demás recompensas. Los fees de las cuatro transacciones canónicas suman 100.000 Polym. Se revalidaron 20.240 comparaciones C++/Python de las reglas candidatas, incluidas 20.000 alturas muestreadas, y la suma de los intervalos de subsidio: 2.099.994.997.690.000 Polym (20.999.949,9769 EPBTC), excluida la recompensa de génesis no gastable y suponiendo que se reclame íntegramente el subsidio programado. La reserva descontada compensa la asignación inicial y el total no la cuenta dos veces. No sumar comprobaciones históricas repetidas como pruebas nuevas.

Se mantienen tres marcadores de pago del laboratorio, gastables por cualquiera: inicial, periódico, custodio. Son dos papeles lógicos. El diseño definitivo acordado debe identificar la asignación inicial y periódica con la dirección personal del creador y la otra con la dirección institucional del custodio, sin nombres, sin privilegios de consenso o prolongación unilateral. El enlace de las dos direcciones reales, mecanismo de sucesión y protección criptográfica de destinatarios, alturas/importes finales y génesis de producción no se han fijado ni autorizado. No usar los marcadores para valor real.

## Reproducción y límites

Requiere Linux aislado y fuentes y herramientas restauradas de CP14/15 (ver README), binarios reales de EPB, Bitcoin original y sidecar (incluidos signer efímero y nuevo probe). No generar bloques en Colab. En un árbol ya construido:

```bash
python3 scripts/generate-lab-suite-registry.py --check
scripts/build-epb-sidecar.sh
python3 scripts/test-phase3b7-regtest.py --out evidence/local-phase3b7-new
```

El arnés admite --bin-dir, --bitcoin-dir y --rust-dir para otros directorios de binarios. En este entorno AF_UNIX y AF_NETLINK devuelven EPERM; no se modifica la restricción. El examen integrado utilizó el mismo contrato y observador mediante pipes locales; no ejecutó el servidor UNIX ni entrega real de eventos ZMQ. Se conservan los precedentes CP06/CP07 de IPC/ZMQ nativos y pruebas oficiales seleccionadas, sin presentarlos como prueba de integración nativa del binario actual. En 3C deberá generarse el paquete Linux Mint y comprobar los interfaces nativos sobre la versión vigente, conservando las pruebas de regresión pertinentes y sin repetir innecesariamente las equivalentes.

| Dominio | Estado de este incremento |
|---|---|
| Consenso y autorización con suites versionadas | Regtest integrado, dos reorg naturales en fronteras |
| Minería/monetaria | Bloques de los tres nodos, recompensas/UTXO auditados; política candidata |
| Relay y transporte | Dos pares autenticados locales y reconexión; no red pública ni cambio de primitivas |
| Almacenamiento/observación | Convergencia UTXO, Merkle de cabeceras, diarios y recuperación; no cifrado en reposo |
| Aplicación y escalado | Interfaz de observación local; no wallet, explorador o capa de escalado demostrados |
| Política/operación | Cambios por altura de laboratorio, separación de roles; no activación definitiva ni custodia real |

CP15 cierra 3B7 para el alcance privado. 3C: empaquetado reproducible y verificación Linux Mint (interfaces nativas y compatibilidad). No comporta autorización para mainnet, una auditoría externa, cumplimiento de todas las capas de Bitcoin, robustez industrial ni valoración del ahorro de las empresas. La evidencia técnica describe modularidad, continuidad y coherencia; la justificación económica corresponde a quienes evalúan la arquitectura.
