# EPBTC CP42 — ceremonia y compilación del candidato definitivo

CP41 pasó ensayo integral local y las dos credenciales candidatas del operador
fueron creadas y recuperadas desde respaldo. Se mantienen las reglas monetarias,
los scripts fijos de creador y custodio y no hay autoridad 03. CP42 no crea
credenciales nuevas y no incorpora funcionalidades de consenso adicionales.
El génesis se mina sin recompensa, dificultad inicial 1 (nBits 1d00ffff).

## 1. Preparar una sola vez y minar personalmente

Desde un directorio que contenga el ZIP descargado:
```bash
mkdir -m 700 "$HOME/epbtc-cp42-kit" && unzip -q EPBTC_GENESIS_CP42.zip -d "$HOME/epbtc-cp42-kit"
bash "$HOME/epbtc-cp42-kit/EPB-LAB/GENESIS_CP42.sh" prepare --work "$HOME/EPBTC_GENESIS_CP42" --confirm
```
Utiliza por defecto $HOME/EPBTC_CP41_CREDENCIALES y $HOME/EPBTC_CP41_RESPALDO.
Si están en otras rutas, añade --source y --backup. Se piden las dos
contraseñas originales localmente, se cotejan los dos respaldos por bytes
cifrados e identidad y se firman el perfil y los destinos. No se regeneran
las claves. Ningún secreto se escribe en claro; ninguna contraseña se envía.
El timestamp queda fijado en la preparación.

```bash
bash "$HOME/epbtc-cp42-kit/EPB-LAB/GENESIS_CP42.sh" mine --work "$HOME/EPBTC_GENESIS_CP42" --threads 8 --confirm-mining
```
No necesita Internet, ni credenciales durante la búsqueda. El nonce se busca
en bloques de 20 millones con progreso y tasa. Ocho hilos son un inicio
conservador; puedes bajar el número. Con Ctrl+C se conserva el último rango
completado; ejecutar exactamente el mismo comando reanuda. Si se agota el
espacio de 32 bits sin solución, el programa no sustituye automáticamente
el perfil: elige una ruta nueva y firma un nuevo perfil con las mismas claves.
En dificultad 1 se requieren aproximadamente 4.295 mil millones de hashes
en promedio (4.295.000.000); la duración real
depende del rendimiento y del azar. No hay garantía de encontrar un nonce
en un único espacio de 32 bits. No hay compromisos de tiempo.

Una vez encontrado, se verifica de nuevo PoW, Merkle, bytes del bloque,
perfil, firmas de posesión y direcciones. Envía solo el ZIP
EPBTC_GENESIS_PUBLICO_*.zip situado dentro de EPBTC_GENESIS_CP42.
El ZIP contiene exclusivamente documentos públicos y un manifiesto.
NO envíes las credenciales, los archivos GPG, las contraseñas, copias de
seguridad ni el directorio de trabajo completo.

## 2. Validación de compilación (posterior al resultado público)

El checkpoint completo EPBTC_CHECKPOINT_42.zip incluye COMPILAR_CANDIDATO_CP42.sh.
No es necesario volver a descargarlo para minar si tienes el kit pequeño.
El constructor exige el directorio public generado por la ceremonia, con
firmas y PoW de dificultad 1; rechaza perfiles de ensayo, entradas inventadas
y credenciales privadas. Compila con un selector Rust epb6-candidate
distinto del de ensayo, parámetros de C++ vinculados al génesis, SDK y
explorador. No activa red ni mina bloques. Se comprueba identidad, PoW,
puertos, HRP, intervalos de dificultad, ausencia de semillas, reparto y
desactivación de tiempo simulado.
Después de confirmar el ZIP público, la orden de compilación será:

```bash
bash /ruta/al/EPB-LAB/COMPILAR_CANDIDATO_CP42.sh --public "$HOME/EPBTC_GENESIS_CP42/public" --build-depends --jobs 3
```
Puede reutilizarse la toolchain depends del ensayo con --depends-toolchain.
Genera un informe EPBTC_CP42_BUILD_*.json. El runtime-candidate sólo permite
verify mediante los lanzadores; no lo trates como una red activa, no importes
bóvedas todavía ni arranques los binarios directamente. Tras la identidad
nativa verificada se preparará el arranque privado y la billetera de minería.

## Validación realizada en este entorno

- Pruebas desechables de perfil firmado, respaldo exacto, rechazo de scope de ensayo,
  dificultad fácil, PoW insuficiente y perfil adulterado; progreso atómico.
- Generador de constantes de ensayo conservado, y generador de candidato
  rechaza efectivamente el perfil de ensayo.
- C++ candidato: parche aplicado en árbol CP41, verificación de sintaxis de
  chainparams.cpp bajo la macro candidata. Los parámetros sintéticos
  se usan sólo para compilar, no como cadena válida.
- Recompilación Rust de firmante, política, peer y discovery bajo feature candidata
  con constantes sintéticas de compilación. No se distribuyen esos binarios
  sintéticos como candidato.
- Corrección del lector del bloque 102 del arnés 7E incorporada a fuente.
- No se ha minado la identidad definitiva, no se ha ejecutado un bitcoind
  candidato con PoW real ni probado el transporte en Internet real.
- Ninguna afirmación de resistencia cuántica absoluta o de horizonte 5/10 años.

Los resultados anteriores de CP41 son evidencia del ensayo, no certificación
del candidato o lanzamiento. Las credenciales reales permanecen en el
equipo del operador. El origen del código, Bitcoin Core y BPQA no cambia.
