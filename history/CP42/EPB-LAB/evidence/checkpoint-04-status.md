# EPBTC checkpoint 04 — 26-12-2026

**Prototipo privado de investigación. Prohibido utilizar para valor real. No es una versión de producción ni una red pública.**

## Resultados comprobados en este entorno

| Área | Resultado real |
|---|---|
| Originales | Bitcoin Core v32.1, commit f0de87f040621468b956f01f526a43a010310501; BPQA 0.2.0 preservados. Se compilaron ambos originales (Bitcoin 645/645). |
| Línea base Bitcoin | 374/376 casos CTest únicos aprobados; 2 fallidos por las restricciones de sockets del entorno (sin declarar aprobados); 5/5 variantes funcionales compatibles. Ver estado anterior en evidence/checkpoint-03-status.md. |
| BPQA original | 36/36 pruebas originales; Clippy, formato, release, ejemplos e interoperabilidad original. |
| Monetaria | 17/17 de referencia previas; nueva comparación de la implementación C++ real con referencia Python: 20.240 comparaciones aprobadas (20.000 muestreadas más fronteras e intervalos); emisión exacta 2.099.994.997.690.000 Polym. |
| Núcleo EPB | Variante C++ separada, 374/374 tareas de compilación inicial y reconstrucción final aprobada; génesis regtest independiente y emisión candidata aplicada en consenso. 10/10 comprobaciones de integración real: génesis, plantilla de minado, recompensas, observador, cuatro rechazos monetarios y reorganización. |
| BPQA sidecar | 11/11 pruebas Rust del estado, Merkle, IPC serializado, diario, transporte, autorización y migración candidata. Formato, Clippy y release finales con salida 0. |
| Túnel P2P | 4/4 comprobaciones reales: dos nodos EPB y dos procesos Rust, autenticación/conexión, propagación A→B y B→A, misma punta a altura 3. Tráfico exclusivamente loopback. |
| Autorización candidata | 9/9 comprobaciones adicionales de vector/CLI, incluyendo preimagen reconstruida independientemente en Python y rechazo de contextos modificados. Usa el mismo proveedor de firmas Rust para verificación; no validación criptográfica independiente. |
| IPC/ZMQ | Contrato IPC JSON acotado y adaptador ZMQ implementados, pero pendiente ejecución real de interfaces UNIX/ZMQ; AF_UNIX y AF_NETLINK bloqueados en este entorno. |
| Distribución | Fuentes originales, parche separado, cargo lock, scripts, vectores, logs y manifiesto de integridad. Sin binarios ni claves reales. |

## Parámetros experimentales y no definitivos

EPB: Evolutionary Polymorphic Bitcoin. EPBTC se divide en 100.000.000 Polym. 1% creador y 1% custodio del subsidio ordinario, 98% minero al principio y todas las comisiones al minero. Creador acaba antes de altura 262800, custodio antes de altura 420000 (aprox. 5 y 8 años a intervalos de 10 min; no fechas garantizadas). Candidato de asignación inicial 10.500 EPBTC al bloque 1, compensada por 0,05 EPBTC de cada subsidio en alturas 1..210000. Total gastable programado teórico: 20.999.949,9769 EPBTC, suponiendo reclamo íntegro, sin emisión génesis, con redondeos originales. Estos importes/plazos son hipótesis de laboratorio, no autorización para génesis real.

Los tres scripts de recompensa usados en pruebas son públicos y cualquiera puede gastarlos; son marcadores de laboratorio, NO direcciones reales. No se han hecho custodia, sucesión institucional, ni generación/uso de claves del usuario. Identidad personal/custodio separadas en la política, sin nombres ni privilegios de consenso.

## Límites y requisitos NO cerrados

- El túnel híbrido sólo protege el enlace entre dos extremos autenticados; no protege firmas públicas ECDSA/Schnorr de Bitcoin frente a ataques cuánticos sobre claves ni garantiza anonimato. No es TLS auditado ni se activa contra un atacante detectado: protege todo el enlace desde su establecimiento. El puente sólo funciona en loopback y con una sesión; no se ha hecho una red abierta multipar ni transporte de producción, gestión de claves o auditoría independiente.
- El verificador híbrido prepara una posible regla de gasto, pero C++ todavía no lo invoca obligatoriamente en validación de transacciones y bloques. El programa witness propuesto es deliberadamente **no seguro para fondos** sin regla de consenso activada; versión desconocida no es protección. La migración de identidades probada es candidata, no una actualización de reglas de consenso. No se ha finalizado la transición de módulos consensuada, costes de verificación, límites DoS o activación por altura de firmas PQ.
- El árbol de Merkle del sidecar es una ventana de observación de 2048 cabeceras, no sustituye Merkle de Bitcoin ni autentica las siete capas, ni prueba el UTXO ni certifica la validez del bloque. El diario local detecta cambios en su cadena de hashes; no es inmutable globalmente.
- Adopción por todos los nodos, escalado y aplicaciones, wallet y explorador y mediciones de rendimiento, protección de almacenamiento en reposo, auditoría y pruebas de seguridad externas y consenso PQ obligatorio: pendientes. No se requiere hypervisor, KVM ni servicio central.
- Licencia Bitcoin MIT; sidecar y BPQA GPL-3.0-only. Mantener licencias y avisos; no se ha hecho revisión legal externa. No se preserva el mismo ritmo de emisión exacto si se anticipa la asignación, sólo total candidato.

## Próxima validación

En Linux Mint nativo, restaurar fuentes y construir ambos nodos y sidecar. Ejecutar las dos pruebas de línea base pendientes, IPC/ZMQ funcionales oficiales, integración EPB completa incluyendo interfaces nuevas, y pruebas cruzadas de plataforma. Los scripts y guía están incluidos. Ningún fallo o funcionalidad pendiente se declara cerrada. El resultado de Mint permitirá decidir siguientes pasos de consenso y seguridad; no autoriza lanzar mainnet.
