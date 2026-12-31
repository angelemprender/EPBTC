# EPBTC 5C — nodo candidato privado de ensayo

**Sin valor. No es mainnet. No minar el génesis definitivo ni depositar fondos.**
C++ (consenso) y Rust (BPQA/IPC) separados, sin FFI. Identidad de ensayo firmada distinta de CP22/CP23. Selector -chain=epbtc-candidate; internamente sigue siendo regtest. PoW 0x207fffff exclusivo del ensayo, no dificultad 1 de la futura red. Se mantienen objetivo 600 s e intervalo 2016, economía CP18.

- bin/: dos ejecutables de Core, cuatro componentes Rust, hashes de workers y sonda C++ offline.
- public/: perfil, génesis, dos direcciones y pruebas de posesión públicas. Las credenciales privadas de ensayo se destruyeron.
- test-tools/: firmador determinista para pruebas sintéticas con claves de laboratorio conocidas. No es un componente de nodo ni se corresponde con las identidades desechables del génesis.
- epb-node.py verify: identidad esperada y binarios. RPC local, proxy UNIX obligatorio y pares privados fijados. P2P virtual 39654, RPC 39653, transporte previsto 39655. No semillas públicas.
- Desde la raíz del checkpoint: python3 -B scripts/test-phase5c-offline.py. Reconstrucción: scripts/build-phase5c.sh con depends y caché Cargo locales ya disponibles. Resultado en .build, sin reemplazar distribución.

El funcionamiento real de nodos por sockets UNIX se difiere a 5D en Mint. No se simula una conexión real. Gastos y sucesión sintéticos no son transacciones confirmadas en esta cadena. El creador minará el génesis definitivo al final de las siete etapas.
