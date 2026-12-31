# CP28 — Etapa 5 de 7, incremento 5C

## Implementación
CP27 íntegro (881 entradas). Génesis de ensayo mediante ceremonia 5B con tres credenciales desechables, cifradas temporalmente y pruebas híbridas sobre perfil/estado exactos. Solo quedan documentos públicos. El generador valida perfil, estado, bloque, pruebas híbridas y exige exclusivamente rehearsal, sin valor ni lanzamiento; genera constantes C++ y Rust.

Núcleo C++: overlay CP28 sobre CP23, encabezado generado y constructor de génesis con comprobación explícita de hash/raíz, magic, prefijo, límite, puertos, directorio y selector. Se conserva REGTEST internamente y -regtest como alias; selector visible epbtc-candidate. Sin red Bitcoin pública, semillas ni fallback directo. Reglas de consenso, autorización y transporte conservadas. RPC local, proxy UNIX, pares privados fijados. No se habilita descubrimiento público.

Rust: feature epb5-rehearsal con constantes de génesis, perfil y puerto; workers de autorización y sucesión, túnel y proxy seleccionan ese alcance. La feature CP22/23 anterior conserva su identidad. Sin FFI ni memoria de consenso compartida. Firma de fixture en test-tools, separada de binarios operativos.

Dificultad 1 histórica de Bitcoin (0x1d00ffff), 600 s, intervalo 2016 y economía ratificada se conservan para el futuro lanzamiento. El perfil de ensayo tiene límite y PoW fáciles separados, tal como se firmó en 5B.

## Comprobaciones
- Compilación incremental C++ correcta; Rust release offline, rustfmt y Clippy estricto correctos.
- Reconstrucción tarball fijado + cinco overlays: 2065 archivos fuente C++ exactos y constantes Rust generadas coincidentes. Primera comparación detectó dos diferencias de metadatos git archive (clientversion.cpp y CMakeLists.txt) entre caché Git y tarball; se restauraron los originales, recompiló y repitió. No es una compilación limpia independiente de todas las dependencias. Evidencia de la corrección conservada.
- 22/22 comprobaciones offline final: génesis C++ enlazado coincide byte por byte con ceremonia 5B; prueba de trabajo, cabecera, red, selector, 11 alturas de frontera monetaria, bloqueo de redes públicas, rechazo proxy no UNIX, activaciones inmutables, alcance túnel, workers con acciones/gastos híbridos sintéticos y rechazo de alcance anterior o firmas alteradas. Las corridas repetidas tras corrección no se suman.
- Entorno de compilación bloquea AF_UNIX con EPERM; no se arrancó red real ni se propagaron bloques. No se sustituyó el transporte ni se eludió la restricción. 5D comprobará los procesos y sockets UNIX reales en Mint y nodos privados. El fixture sintético no usa las claves desechadas del génesis; para probar una operación de roles real se requerirá ceremonia separada de ensayo con claves descartables conservadas durante esa prueba.
- No hay fondos ni certificación de resistencia cuántica, no se estima rentabilidad, política CP25 sin auditorías o revisiones formales como condición.

El creador minará el génesis definitivo al terminar las siete etapas. CP28 es un candidato privado de ensayo, no compilación definitiva mainnet.
