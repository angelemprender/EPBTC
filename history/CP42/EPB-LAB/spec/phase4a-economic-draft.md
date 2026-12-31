# 4A — Política económica y dos roles: propuesta para ratificar

> Registro histórico CP17: la opción B quedó ratificada en CP18. Ver phase4-economic-ratification.json; no se activa consenso todavía.

## Alcance, estado y fuente

El checkpoint 16 cerró investigación privada regtest/Mint. La fase 4 no inicia automáticamente una red pública. Este incremento añade exclusivamente un modelo de referencia Python, tests, datos de propuesta y documentación. No modifica ni recompila C++, Rust, BPQA, el parche, génesis experimental, registro de suites, políticas del nodo o scripts de coinbase del CP16. El perfil JSON no es una configuración del nodo, no se lee desde consenso, rechaza activación/red/génesis/ratificación en el arnés offline, y los hashes de propuesta son identificadores documentales, no firmas de autorización ni identificadores de cadena.

## Reglas conocidas (acordadas como objetivo del proyecto)

- EPBTC: 100.000.000 Polym por unidad (8 decimales).
- Dos roles económicos numéricos además de la recompensa normal del minero. 01: creador persona natural (asignación inicial y flujo periódico). 02: custodio institucional (flujo temporal de crecimiento de infraestructura, comunidad e investigación). El minero recibe el resto del subsidio y el total de las comisiones. No existen direcciones reales ni nombres en el perfil de 4A. Identificadores simbólicos no son direcciones, scripts ni claves.
- Dos porcentajes del 1% sobre el subsidio ordinario ajustado durante sus vigencias. Las fees no financian los roles. Tras la extinción, su parte deja de deducirse del subsidio ordinario y permanece en la recompensa minera bajo el esquema candidato CP16. No existe un tercero ni una recompensa ilimitada reservada.
- El mecanismo de designación del custodio se definirá en 4B. Debe poder cambiar la entidad jurídica futura debidamente autorizada, afectar solo las asignaciones futuras, no devolver pagos anteriores, no cambiar porcentajes o alturas, no reescribir bloques ni balances y no dar autoridad de administración del consenso. Si el custodio decide no transferir su tesorería anterior, el protocolo no puede recuperar pagos ya otorgados; el uso jurídico de recursos queda fuera del verificador. Dos roles no obligan a permitir una sola llave perpetua: los scripts y política de recuperación se establecerán aparte.
- La regla debe ser inmutable para las facultades individuales del creador/custodio; ninguna persona puede modificarla unilateralmente ni prolongarla. Como toda red descentralizada, una nueva regla de consenso requeriría la adopción de software compatible por participantes; no afirmar que es imposible que una comunidad haga un fork voluntario.

## Asignación inicial candidata

10.500 EPBTC (1.050.000.000.000 Polym) en altura 1, no en génesis. Es 0,05 % del límite nominal de 21 millones. Deducción de 0,05 EPBTC de cada subsidio ordinario desde altura 1 hasta 210.000 inclusive, compensación exacta de 10.500 EPBTC. Se anticipa emisión y cambia la curva temporal; no se aumenta el total programado gastable de la base. En el modelo, la emisión de Bitcoin-style incluida en el cálculo usa 50 EPBTC, halvings de 210.000 bloques, target 600 s, exclusión de génesis no gastable y redondeo entero.

Para ambas opciones, altura 1 sin comisiones: ordinario 49,95 EPBTC, inicial 10.500 EPBTC, emisión 10.549,95 EPBTC.

| Receptor lógico | Importe EPBTC |
|---|---:|
| 01 (inicial + periódico) | 10.500,4995 |
| 02 (custodio) | 0,4995 |
| Minero (subsidio) | 48,951 |
| Emisión de ese bloque | 10.549,95 |

La agrupación en 01 no cambia los importes de CP16, pero requiere nueva implementación de coinbase y reglas de validación en 4B tras aprobación; no se sustituye la representación de los marcadores de laboratorio actual. La asignación inicial es única y no es transferible automáticamente desde la coinbase de génesis. La madurez y forma de gasto se definen y revisan antes de elegir scripts reales. No asumir valor económico de los tokens o disponibilidad inmediata.

## Opciones de vencimiento (por alturas exclusivas)

El pago empieza en 1 y termina antes de la altura de extinción; se cuentan bloques remunerados 1..h-1. Los años son objetivo aritmético de 365 días con promedio teórico de 144 bloques/día, no una garantía de fechas reales.

| Parámetro | A — CP16 candidato intacto | B — número exacto de bloques objetivo |
|---|---:|---:|
| Altura exclusiva creador | 262.800 | 262.801 |
| Bloques remunerados creador | 262.799 | 262.800 |
| Días objetivo creador | 1.824,99305556 | 1.825 |
| Altura exclusiva custodio | 420.000 | 420.481 |
| Bloques remunerados custodio | 419.999 | 420.480 |
| Días objetivo custodio | 2.916,65972222 | 2.920 |
| Años objetivo creador/custodio | ~5 / ~7,99085 | 5 / 8 |

A mantiene el esquema que ya se probó, alinea la extinción de 02 con la segundo halving del subsidio. B añade 1 pago de creador y 481 pagos de custodio: 0,25 EPBTC más de creador y 60,125 EPBTC más del custodio durante todo el ciclo. El subsidio total minero decrece por el mismo importe; no varía la emisión programada. B es propuesta técnica para representar literalmente el número objetivo de cinco/ocho años de 365 días; la fecha efectiva depende de la velocidad de producción de bloques. La selección permanece sin ratificar.

## Totales teóricos programados

Supone reclamo íntegro de cada subsidio, sin incluir redistribución por comisiones. No son balances, precio, liquidez ni dinero emitido.

| Concepto EPBTC | A | B |
|---|---:|---:|
| Creador inicial | 10.500 | 10.500 |
| Creador periódico | 118.094,5 | 118.094,75 |
| Total rol 01 | 128.594,5 | 128.594,75 |
| Total rol 02 | 157.394,5 | 157.454,625 |
| Subsidio mineros | 20.713.960,9769 | 20.713.900,6019 |
| Emisión gastable programada | 20.999.949,9769 | 20.999.949,9769 |

Programación por intervalos de subsidio constante y fronteras, aritmética entera en Polym; no se agregan las fees a la emisión. El valor programado está por debajo del límite nominal por exclusión del génesis y redondeos. No se copia saldo ni historial de Bitcoin.

## Evidencia de 4A

- 11/11 pruebas nuevas de modelo offline: mapeo de dos roles, ausencia de duplicados y salidas cero omitidas, compatibilidad con CP16 en 10 fronteras afectadas, cómputo de bloques de B, diferencia exacta sin alterar emisión, bloqueo de activación/scripts/ratificación, restricciones de autoridad, tipos y recuperación, huella determinista y detección de claves JSON duplicadas.
- Primera ejecución 10/11 por expectativa aritmética incorrecta del test para el diferencial de custodio B. Se corrigió la expectativa a 481 × 0,125 EPBTC, no el evaluador. Se conservan los dos logs, no se suman repeticiones como pruebas nuevas.
- El modelo produce vectores de frontera y dos huellas documentales SHA-256, no aprobación criptográfica. La matriz de red y los scripts permanecen nulos. No se ha generado identidad o clave real ni se ejecutaron nodos ni repitieron pruebas de 3C sin cambio de consenso.

Reproducción desde la raíz del proyecto:

```bash
python3 -B -m unittest discover -s tests -p 'test_phase4_policy.py' -v
python3 -B reference/phase4_policy.py
```

## Decisión requerida antes de 4B

1. Ratificar si se mantiene la asignación inicial candidata de 10.500 EPBTC en altura 1 compensada mediante 0,05 EPBTC/bloque desde 1 hasta 210.000 o indicar otro monto/financiamiento para reevaluar.
2. Elegir A (preservación exacta de la política CP16) o B (262.800 y 420.480 pagos respectivamente). No fijar una fecha calendario rígida ni activar por voluntad unilateral.
3. Los roles inicial y periódico del creador se agrupan en 01 y el custodio en 02, sin exponer nombres/entidades en consenso. En 4B se definirá la autorización de reemplazo del custodio y requisitos de custodia mediante material público/test; las claves privadas no se transfieren al asistente ni se guardan en checkpoints.

El perfil permanece en borrador sin ratificación. No pasar a implementación de coinbase ni fijar destinatarios de producción antes de la aprobación.
