# Fase 4 — preparación de una red independiente de EPBTC

**Actualización CP25 (vigente):** la fase 4E queda cerrada por decisión del creador y se eliminan todas las auditorías y revisiones formales previas obligatorias, incluso las internas. La revisión por la comunidad es voluntaria después del arranque. Los apartados previos son históricos donde difieran de esta política. Ver spec/phase4e-publication-policy.json.

Fecha de apertura: 27-12-2026. Base de investigación cerrada: CP16 (fase 3C Mint nativa). No se publican nodos, se inicia minería real, se crea dinero con valor ni se autoriza mainnet en esta fase por defecto.

## Plan propuesto de cinco incrementos

| Incremento | Alcance | Puerta de aceptación |
|---|---|---|
| 4A — Política económica y ratificación | Traducir el acuerdo a dos roles numéricos, comparar duración y asignación inicial, congelar parámetros aceptados y registrar decisión explícita. | Aprobación expresa de importes, alturas y descuento; modelo entero comprobado; no claves o scripts de producción. |
| 4B — Destinatarios y sucesión | Definir autorizaciones de gasto y rotación de flujo 02, independientes de consenso general. Revisar generación local de identidades, madurez y recuperación. Implementar y probar únicamente con claves descartables en regtest después de ratificar regla económica. | Dos destinatarios económicos efectivos, inicial y periódica en 01, custodio en 02; transición de 02 afecta solo futuras asignaciones, no recupera saldo otorgado ni prolonga plazo. Reorg, rechazo de cambios no autorizados, no privilegios generales. |
| 4C — Identidad y génesis de testnet independiente | Fijar perfil de red, parámetros de consenso y dificultad, identificadores, mensaje inicial, PoW y suites de autorización y transporte desde el arranque, con mecanismo de activación coherente. No reutilizar marcadores de laboratorio ni las alturas 250/270 para una red real. | Génesis de testnet reproducible, incompatibilidad con Bitcoin y con regtest, red separada; scripts de destino de prueba; reglas deterministas sin aceptar la elección local unilateral. |
| 4D — Integración y distribución de testnet | Usar Bitcoin Core C++ y BPQA Rust existentes, pruebas privadas en varias máquinas, reproducibilidad de compilación, clientes básicos y paquete de instalación auditable. Revisar descubrimiento de pares, observación/explorador opcional y recuperación. | Nodos independientes verifican y sincronizan; medición explícita de límites, pruebas de fallos, distribución y recuperación sin proveedor obligatorio. Una testnet pública de valor nulo requiere aprobación y preparación operativa adicional, no se abre automáticamente. |
| 4E — Cierre y validación comunitaria | Registrar resultados de desarrollo y política abierta. La comunidad evalúa voluntariamente después de la puesta en funcionamiento. | Sin auditoría o revisión formal previa obligatoria. Las comprobaciones funcionales son parte de ingeniería. El lanzamiento no se ejecuta automáticamente. |

El plan no crea obligación de publicar el proyecto, ni asigna precio, ni presupone aceptación de Bitcoin. El diseño no exige hipervisor/KVM, FFI in-process ni un servidor de empresa. Se conservan los checkpoints y se evita repetir escenarios equivalentes salvo cambios de versión/plataforma que lo justifiquen. Un fork de código no hereda la seguridad económica, liquidez o potencia minera de Bitcoin.

## Estado actual

4A: cerrada por ratificación explícita de la opción B; perfil ratificado en spec/phase4-economic-ratification.json. 4B se divide en tres incrementos:

- **4B1 — Contrato de pago:** concluido offline, 22 pruebas nativas y 47 vectores diferenciales. No está conectado al nodo.
- **4B2 — Sucesión autorizada:** concluida como prototipo offline (35 Rust + 8 C++). Credencial de designación separada, cambio desde h+1, rotación autenticada y reversión de snapshots; sin atribuciones generales. Persistencia, recuperación operativa y carrier on-chain aún pendientes. Ver spec/phase4b2-succession.md.
- **4B3 — Integración regtest privada:** 4B3A validada offline (66 comprobaciones); 4B3B validada en dos nodos reales CP21 (19 grupos con aislamiento, altura 106, 318 UTXOs, gasto, madurez, reorg, recuperación y P2P). Ver spec/phase4b3b-private-regtest.md. No se cambió la cadena CP16. Extinción a alturas reales, política de suites/recuperación, y publicación no se consideran validadas. Siguiente 4C (CP22, ver abajo).

4C: completada como identidad candidata de testnet privada en CP22, dos nodos hasta altura 2017, dificultad y suites fijadas; límites pendientes descritos en spec/phase4c-private-testnet.md. 4D: CP23 desarrollo y ensayo sustituto aprobados; prueba integral estricta AF_UNIX pendiente de Mint y multi-máquina. 4E no iniciada. Los parámetros finales de red, génesis y destinos reales permanecen pendientes; nunca solicitar a la persona que transfiera una semilla, contraseña o clave privada.

Consulte spec/phase4a-economic-draft.md (registro histórico), spec/phase4b1-coinbase-contract.md, evidence/phase4a/ y evidence/phase4b1/.


## Actualización CP24 — 27-12-2026 (estado vigente)

4A, 4B y 4C: concluidos en prototipo privado, bajo los límites de CP18–CP22.
4D: validación nativa Mint 12/12, Docker 16/16; comunicación local aislada cerrada, escenario de equipos físicos pendiente; no sumar casos solapados.
4E: revisión interna y conciliación 19/19 cerradas en CP24, auditoría externa y diez puertas de aceptación abiertas. Decisión GO privado, NO-GO testnet pública y mainnet. Consultar spec/phase4e-review.md. No cambiar los parámetros ratificados ni abrir la red sin aprobación explícita.


## Actualización CP25 — último estado

4E cerrada. Se elimina la exigencia previa de auditoría externa y cualquier revisión formal interna, externa o comunitaria. La comunidad participa después de la puesta en funcionamiento; las comprobaciones de construcción y funcionamiento continúan como ingeniería, sin aprobación de terceros. Las puertas obligatorias de revisión del CP24 ya no aplican. No hay modificación del protocolo ni ejecución de un lanzamiento en CP25.
