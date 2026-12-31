# CP27 — etapa 5 de 7, incremento 5B

## Decisiones del creador
- Red EPBTC independiente; mismo algoritmo de minería y política histórica de dificultad de Bitcoin, desde dificultad 1 (nBits 0x1d00ffff), powLimit completo de Bitcoin original, reajuste cada 2016 bloques, 600 s objetivo. Se comprobó contra src/kernel/chainparams.cpp del archivo de fuentes fijado. No implica una red con la potencia actual de Bitcoin. El tiempo de bloque es probabilístico.
- El creador minará el génesis definitivo en su equipo **cuando el proyecto completo esté listo**, no en 5B. Hasta entonces solo se preparan ensayos sin valor. No se crean claves de producción ni se decide el timestamp real.
- No modificar la política monetaria CP18: asignación 10.500 EPBTC desde h1, 1% personal hasta h262800 inclusive, 1% custodio hasta h420480 inclusive, resto (98/99/100%) y comisiones al minero; 21 millones nominales. El génesis no emite recompensa.
- Política CP25 vigente: no auditorías o revisiones formales como condiciones del desarrollo/lanzamiento; pruebas funcionales sí.

## Implementación nueva (sin tocar consenso activo)
- epb-genesis-ceremony: estado 400 bytes derivado de documentos públicos, pruebas híbridas ligadas a perfil y estado exactos, rol y compromiso de economía. Se reutiliza el proveedor BPQA y el contrato CP22.
- genesis.py: perfil canónico, control de dificultad, aislamiento de red de ensayo, coinbase con compromiso de estado, bloque y hash SHA-256d, verificación transparente. Dos direcciones de recompensa candidatas Bech32m; la autoridad 03 no cobra. Identidad de despliegue distinta de la de ensayo. Prefijos, magic derivado, puertos y selector propuestos; integración posterior. No son endpoints activos.
- epb-genesis-mine: búsqueda nativa paralela de nonce de cabecera; no usa claves ni red. Se prueba solo con dificultad fácil de rehearsal. No se midió hashrate real del portátil del creador ni se minó a dificultad 1. Tiempo esperado a dificultad 1: aproximadamente 4,295 × 10^9 hashes (unos 4.300 millones). Si se agota el espacio de nonce sin éxito, cambiar tiempo con las mismas credenciales y firmar perfil nuevamente.
- Carpeta pública estricta: siete documentos más manifiesto; bóvedas GnuPG separadas. La preparación real está explícitamente bloqueada salvo confirmación deliberada final. No envía datos.
- Referencia Bech32 tomada del árbol fijado de Bitcoin, licencia MIT preservada; las nuevas herramientas Rust quedan bajo licencia EPB.

## Evidencia
CP26: 18/18 de desarrollo, y resultados Mint del usuario 18/18 recibidos y verificados por manifiesto; no sumar pruebas repetidas. CP27: 30/30 comprobaciones del ensayo final; las corridas intermedias de 26 y 27 se guardan solo como historial, no sumar. Rustfmt, compilación offline y Clippy estrictos de los nuevos binarios. Se reproduce hash del fixture CP22, coincidencia Rust/Python de estado y minería, autenticación híbrida, modificaciones rechazadas, exportación pública y direcciones. No se prueba una red pública ni la minería del génesis definitivo. El script autónomo empaquetado se ejecutó y obtuvo la misma batería de 30/30; no se suman como pruebas nuevas. Estas comprobaciones no certifican resistencia cuántica.

## Continuidad
5A validada; 5B herramientas de preparación e identidad de ensayo implementadas. 5C integra y compila nodo candidato con parámetros de ensayo; 5D comprueba su funcionamiento privado. Se mantienen las siete etapas acordadas. El génesis real, credenciales reales, timestamp y compilación/sellado que dependen de él se difieren a la ceremonia final conducida por el creador. No es necesario esperar a esa ceremonia para continuar el desarrollo. Ningún lanzamiento automático.
