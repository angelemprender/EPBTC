# Consenso y economía / Consensus and economics

EPBTC hereda el modelo de prueba de trabajo y verificación independiente de Bitcoin Core, con parámetros e identidad propios y reglas adicionales para las salidas protegidas y la emisión. Los nodos validan las reglas localmente y seleccionan la cadena válida de mayor trabajo acumulado. Los mineros construyen bloques sujetos a dichas reglas; la cantidad de trabajo no autoriza bloques inválidos.

| Parámetro / Parameter | Valor / Value |
| --- | --- |
| Algoritmo PoW | SHA-256d |
| Unidad / Unit | EPBTC |
| Unidad atómica / Atomic unit | polym (100,000,000 per EPBTC) |
| Techo nominal / Nominal ceiling | 21,000,000 EPBTC |
| Subsidio inicial nominal / Initial nominal subsidy | 50 EPBTC |
| Halving | Every 210,000 blocks |
| Objetivo de bloque / Target spacing | 600 seconds |
| Ajuste / Retarget | Every 2,016 blocks; target timespan 1,209,600 seconds |
| Maduración coinbase / Coinbase maturity | 100 blocks |
| Excepción de mínima dificultad / Minimum-difficulty exception | Disabled |

## Emisión / Issuance

El subsidio nominal se reduce a la mitad por altura, con aritmética entera en polym. El bloque génesis (altura 0) no emite recompensa. La programación incluye una asignación inicial en la altura 1, compensada mediante reducción de los subsidios de las alturas 1 a 210,000, y distribuciones temporales con destinos fijados en el génesis y vencimientos por altura. El remanente de la emisión ordinaria, después de las distribuciones programadas, y las comisiones corresponden a la minería. El techo nominal no equivale al suministro efectivamente circulante ni representa un precio.

Todas las cantidades, porcentajes, destinos, límites, redondeos y alturas exactas son públicos y verificables directamente en el [perfil de consenso](genesis/public/profile.json), [contrato de coinbase](source/core/src/epb/coinbase_contract.hpp) y [validación Core](source/core/src/validation.cpp). Las asignaciones monetarias no confieren autoridad sobre las reglas de consenso ni control sobre fondos ajenos.

The nominal subsidy halves by block height using integer atomic-unit arithmetic. Genesis (height 0) has no reward. The schedule includes an initial allocation at height 1 offset against the first 210,000 block subsidies, and height-limited scheduled distributions to genesis-fixed destinations. Mining receives the remaining ordinary issuance and transaction fees. All amounts, percentages, destinations, rounding and cutoffs are public in the linked profile and consensus code. A monetary allocation grants no consensus authority or power over other participants' funds.

## Identidad de cadena / Chain identity

- Genesis: `00000000d2cdbb180eaa2dacdf93f769665ad42c17f95dab995c72e07405cdea`
- Profile: `0364042391f42071b82e4aab02bdba5c8a0ce943031f0d3d02d705b6680d8347`

El hash del perfil identifica las reglas de esta cadena. Las etiquetas y campos de procedencia de la identidad original se conservan sin reescritura. No son comandos de activación remota ni credenciales de autoridad. Los cambios de consenso requieren adopción compatible por los participantes.

The profile hash identifies the consensus configuration. Original identity/provenance fields are preserved, not remote activation switches or authority credentials. Consensus changes require compatible adoption by participants.

