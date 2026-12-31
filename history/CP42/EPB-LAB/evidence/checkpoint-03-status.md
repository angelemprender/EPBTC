# Estado del checkpoint 03 — 26-12-2026

**Laboratorio de investigación privado. No EPB mainnet, fondos, claves reales, génesis definitivo ni modificaciones de consenso.**

## Resultados

| Etapa | Estado y evidencia |
|---|---|
| 00 — Especificación | Definición de arquitectura inicial, reglas y decisiones pendientes; matriz de aceptación. |
| 01 — Fuentes | Bitcoin Core v32.1 commit f0de87f040621468b956f01f526a43a010310501; BPQA 0.2.0, fuente íntegra original. 486 entradas de paquete y 248 de fuente BPQA verificadas; tag Bitcoin firmado con GPG válido, clave sin certificación de confianza externa en el entorno. |
| 02 — Compilación | COMPLETADA de ambos originales, sin parches; BPQA release y Bitcoin CMake/Ninja 645/645 con IPC y ZeroMQ y pruebas C++ habilitadas; dependencias y proceso de compilación salieron con código 0. |
| 03 — BPQA | 36/36 pruebas originales, Clippy con warnings como error, formato, release, 2 ejemplos y 3 pruebas nuevas de interoperabilidad Rust/Python. No implica auditoría externa. |
| 03 — Bitcoin CTest | 373 aprobados de 376 inicialmente, 2 fallidos (mptest e ipc_tests) y 1 omitido (script_assets_tests). Recuperado y verificado el vector oficial de QA (commit 0742ab8d70ce703a720ccaa47ac22c3dbcd3a2f9; SHA-256 cd789a58ec45916e1721cdd14e82ca4c93100959f1cef4e229b22e3bf539f095); solo se reejecutó la prueba antes omitida, con éxito. Total de casos únicos: 374/376 aprobados; 2 fallidos, no se declara cerrada la etapa. |
| 03 — Bitcoin funcional | 5/5 variantes oficiales compatibles: feature_block, SegWit v1/v2, Taproot, RPC; ejecución regtest local. Prueba funcional original IPC y ZMQ completa pendiente. Intento complementario TCP de ZMQ mediante wrapper separado: bloqueado en inicialización de libzmq por EPERM (ip_resolver.cpp:542). No se alteraron pruebas originales, no se implementaron bypasses. |
| Modelo monetario | 17/17 pruebas de referencia, 20.000 muestras deterministas y agregación exacta. No integrado al consenso. |
| 04+ | Todavía no iniciadas. El túnel postcuántico no es una funcionalidad disponible. |

## Bloqueo del entorno

Comprobación directa: AF_INET y AF_INET6 loopback bind/connect permitidos; socketpair permitido; socket AF_UNIX y AF_NETLINK route rechazados con EPERM. El fallo mptest corresponde a socket(AF_UNIX, SOCK_STREAM, 0), ipc_tests devuelve Operation not permitted y falla en predicados de excepciones. El intento TCP de ZMQ falla dentro de libzmq ip_resolver; el rechazo AF_NETLINK es consistente con ese fallo, no demuestra un error del código de Bitcoin. No se autoriza declarar las pruebas exitosas por esta explicación. La etapa 03 permanece abierta y se debe ejecutar **lo pendiente** en un entorno local que permita sockets UNIX y netlink (sin abrir Mainnet ni desactivar controles de seguridad). El archivo `evidence/bitcoin-unit-tests.log` conserva resultados originales sin ocultar el skip o fallos; `evidence/bitcoin-script-assets-tests.log` registra el único rerun de un caso previamente omitido. Los binarios y cachés no están empaquetados; se regeneran a partir de las fuentes fijadas.

## Política monetaria de simulación

1% creador y 1% custodio, roles independientes y sin privilegios administrativos sobre la red; 98% inicial del subsidio al minero y todas las comisiones al minero. Duraciones de candidato: creador antes de altura 262800, custodio antes de altura 420000; asignación inicial candidata de 10.500 EPBTC adicional y compensación exacta de 0,05 EPBTC sobre alturas 1..210000. Son decisiones de simulación, susceptibles de ratificación antes de cualquier génesis. Límite nominal de 21 millones; suma gastable teórica sin génesis y con redondeos originales 20.999.949,9769 EPBTC, dando por supuesto reclamo íntegro de la emisión. No garantiza liquidez ni valor. Se preserva el resultado aritmético base, no el ritmo exacto tras anticipar la asignación. No hay nombres ni claves del creador o custodio codificados.

## Licencias y alcance

BPQA 0.2.0 recuperado del paquete de due diligence original declara GPL-3.0-only; Bitcoin MIT. No se han relicenciado. BPQA es experimental, no es un protocolo de red postcuántico completo y no ha sido auditado de manera independiente. Antes de distribuir o adoptar definitivamente se revisará la licencia, posible nueva versión del repositorio privado, política de protección, requisitos de consenso y seguridad económica de la red independiente. Un túnel no protege las firmas clásicas públicas ni reemplaza la nueva autorización de consenso obligatoria.

## Siguiente puerta

En un entorno Linux de laboratorio con permisos ordinarios para sockets locales, con las mismas fuentes y toolchains, ejecutar las dos pruebas CTest pendientes (`mptest`, `ipc_tests`) y las pruebas funcionales oficiales IPC/ZMQ completas. Conservar 374 casos ya aprobados y 5 variantes funcionales previas como evidencia; no repetir casos equivalentes sin una razón técnica (por ejemplo cambio de compilación/entorno). Después de registrar resultados, decidir si se cierra etapa 03; la etapa 04 iniciará con contrato IPC y pruebas de aislamiento. No lanzar red pública.
