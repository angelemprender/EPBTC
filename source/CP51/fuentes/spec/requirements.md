# Decisiones y puertas de etapa

## Acordado

- Nombre de investigación Evolutionary Polymorphic Bitcoin, símbolo EPBTC, unidad mínima Polym, 8 decimales. Confirmar marca/símbolo antes de publicación.
- Red independiente (no fork del historial de BTC), aportes a Bitcoin opcionales después de demostrar nuestro proyecto; usar versiones estables corregidas y fijadas, nunca afirmar ausencia de vulnerabilidades; conservar licencias y atribución upstream.
- Base Bitcoin Core C++, BPQA Rust; IPC separado, compromisos Merkle, túnel P2P, auditoría de eventos; WASM/microVM en reserva.
- 1% creador y 1% fondo custodio durante sus períodos; resto de subsidio y totalidad de comisiones a mineros; sin poder administrativo sobre consenso. Designación limitada a flujo del custodio, no cambio de porcentajes ni plazos, sucesión voluntaria/pactada del saldo no comprometido. No nombres de personas o entidades en reglas públicas.
- Asignación inicial única al creador adicional a su flujo y contabilizada en el máximo de suministro, no sobreemisión. Suministro nominal de referencia 21 millones.

## Candidatos, no reglas aprobadas de red

- Extinción de creador a altura 262800 exclusiva, custodio a 420000 exclusiva. Intervalo objetivo 600 segundos y halving 210000. Son tiempos aproximados, no garantía de fechas. Ambas asignaciones comienzan en altura 1.
- 10.500 EPBTC iniciales (0,05% del máximo) como escenario a ratificar. No gastar coinbase de génesis. Candidato aritmético: anticipar esa emisión a altura 1 y descontar 0,05 EPBTC de cada subsidio ordinario en alturas 1..210000 inclusive, para compensar exactamente. El 1% se calcula sobre el subsidio ordinario ajustado, en enteros; remanente de redondeo al minero. El offset modifica la distribución temporal del calendario de Bitcoin: requiere aprobación antes de integrarlo. No altera el límite nominal ni el total base de emisión gastable. No implica precio, liquidez o retorno garantizado.
- La coinbase candidata no asigna una dirección real a nadie. El beneficiario, mecanismo de autorización/relevo del custodio, madurez, multisig, rotación PQ, timelock y tratamiento de fondos comprometidos se especificarán y probarán antes de implementar.

## Puertas de cierre

00: requisitos, decisiones abiertas y modelo conceptual protegidos en checkpoint; no convertir candidatos en consenso sin aprobar parámetros.
01: fuentes fijadas por versión/commit/digest, manifiestos y licencias, inventario.
02: compilar ambos originales con toolchains registrados (incluidas las capacidades IPC y ZMQ para Bitcoin), sin parches; registrar resultados.
03: ejecutar tests oficiales y originales; conservar registros y resultados, comparar comportamiento base; no marcar completado por evidencia anterior.
04: contratos IPC y pruebas de autorización de métodos, compatibilidad, error, recuperación.
05: observación ZMQ y reconciliación; no acceso privilegiado fuera de interfaces.
06–08: árbol, túneles y sucesión/migración; especificar parámetros y amenazas antes de implementar; probar reorg, replay, versiones, degradaciones y fallo seguro.
09: autorización PQ obligatoria, determinismo, reglas de activación de consenso y vectores independientes; cambios mínimos en Bitcoin.
10–11: integración diferencial, latencia p50/p95/p99, memoria, tamaño de firma, propagación y estabilidad; sin afirmar cifras sin medir.
12–13: política ratificada, génesis de laboratorio, parámetros/red independientes y pruebas multinodo sin valor real; auditoría de emisión y separación de redes.
14–15: revisión externa, seguridad económica, licencia/marca, documentación reproducible; decisión explícita de Mainnet separada, no despliegue automático.
