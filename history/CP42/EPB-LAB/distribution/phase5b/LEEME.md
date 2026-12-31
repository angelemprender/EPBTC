# CP41: usar la ceremonia documentada en LEEME_CP41.md (raíz del checkpoint).

Los pasos anteriores de esta página son históricos, sustituidos por dos roles fijos. Nunca crear autoridad 03.

# EPBTC — 5B: identidad y herramienta génesis

**No minar el génesis definitivo todavía.** El creador lo minará en su propio equipo cuando se complete el proyecto (las siete etapas). En desarrollo se usan exclusivamente identidades y génesis de ensayo sin valor. El script autónomo de Mint por defecto efectúa un ensayo desechable y exporta solo resultados: no instala nada ni abre conexiones. Requiere Linux x86_64, Python 3 y GnuPG (gpg y gpgconf). C++ y Rust siguen separados.

## Decisión de dificultad
Como Bitcoin original: SHA-256d, nBits inicial 0x1d00ffff (dificultad 1), límite completo 00000000ffffffffffffffffffffffffffffffffffffffffffffffffffffffff, 600 s objetivo, cada 2016 bloques, ajuste entre 1/4 y 4 del objetivo anterior, sin excepciones de mínima dificultad. La dificultad se adapta a la potencia total observada; no sube automáticamente por antigüedad. El límite es el de Bitcoin original, no regtest. El génesis tiene recompensa cero; asignación inicial en h1 y porcentajes no cambian.

## Ensayo
`python3 genesis.py test --results /ruta/de/resultados` genera tres credenciales desechables, firma el perfil y estado, prueba el minero en dificultad de ensayo, valida los datos y elimina las bóvedas de ensayo. Enviar solo el ZIP de resultados. El modo por defecto del script autónomo hace esto. No usar las identidades de ensayo ni sus direcciones con fondos.

## Ceremonia futura (solo una vez que todo el proyecto esté listo)
El comando `python3 genesis.py prepare --confirm-final-ceremony --out /ruta/local/nueva --time-utc FECHA-UTC` queda preparado para su uso posterior. La fecha UTC se fija en la ceremonia final, no durante el desarrollo. No ejecutarlo ahora. La herramienta solicita tres contraseñas localmente y genera las bóvedas cifradas de los roles 01, 02 y 03, o permite reaprovechar una ceremonia propia con `--credentials /ruta/credenciales`. Minero SHA-256d Rust local paralelo con 1–64 hilos, por defecto hasta 32 según CPU. La probabilidad de no encontrar solución tras 2^32 nonces a dificultad 1 es aproximadamente 37%; en ese caso conservar las credenciales y repetir con nueva fecha/hora, nuevo directorio y `--credentials`. Para continuar un rango parcial puede pasarse `--nonce-start` y `--nonce-count`, conservando fecha, configuración y credenciales. Las firmas pueden variar pero el bloque y perfil canónicos siguen iguales para los mismos campos.
 
La herramienta verifica el resultado del minero de manera independiente en Python, las dos firmas por cada rol, las dos direcciones candidatas de recompensa y el perfil. El archivo EPBTC_GENESIS_PUBLICO.zip contiene únicamente los documentos públicos, el bloque y manifiesto. **Nunca enviar el directorio credentials ni contraseñas, bóvedas o claves.** El producto no es todavía una wallet; no enviar fondos. Los parámetros de integración (prefijos, puertos, magic y selector) son una propuesta técnica de 5B, aún no aplicada al nodo. En 5C se trabajará con identidad de ensayo; la construcción final se sellará con el génesis que mine el creador al terminar el proyecto. No se genera una cadena real en este incremento.

Las fuentes y las licencias correspondientes están en el checkpoint. El wrapper mantiene contraseñas en memoria Python; no garantiza borrado de todas las copias de memoria ni seguridad de un equipo comprometido. Conservar respaldos cifrados seguros y contraseñas por separado.
