# EPBTC CP51 — cierre de desarrollo (candidato local)
CP51 integra las firmas endurecidas de CP50 en los seis ejecutables Rust del candidato CP42/CP44. No se cambia Core, el génesis, consenso, recompensas, direcciones, interfaz de billetera ni la configuración histórica. No es todavía publicación/activación de la red. El perfil sigue siendo deployment-candidate. La interfaz puede seguir mostrando CP44 porque no se modificó la GUI ni el launcher.

## Preparación en Linux Mint (sin sudo)
Con el archivo ZIP guardado en la carpeta habitual del proyecto, y contando con la instalación CP44 existente:

```sh
cd "$HOME/Documentos/ANGEL EMPRENDER LTD/EPBTC"
unzip -q EPBTC_CP51_KIT.zip -d EPBTC_CP51_KIT
python3 EPBTC_CP51_KIT/PREPARAR_CP51.py
```

Por defecto el programa lee `~/EPBTC_CP44_RUNTIME` y prepara una copia separada `~/EPBTC_CP51_RUNTIME`. Si ya existe ese destino, se detiene sin sobrescribirlo. Para rutas distintas, utilizar `--runtime` y `--dest`. Requiere Linux x86_64 y glibc >= 2.34, Python 3, GnuPG. Los ejecutables del candidato se construyeron con Rust 1.100.1; no hace falta recompilar para esta preparación.

El programa verifica el kit, el manifiesto original CP44, seis hashes de la identidad pública y el probe nativo de CP42; solo reemplaza los seis ejecutables Rust y los manifiestos relacionados en la copia. Verifica nuevamente las huellas de todos los demás archivos y crea una billetera cifrada desechable para comprobar el firmante y verificador locales. No accede a billeteras reales ni a directorios de datos. No inicia bitcoind, no mina, no abre puertos y no publica. Mantener la instalación CP44, las copias de seguridad y el datadir original. No ejecutar dos supervisores sobre el mismo datadir.

Esperar el mensaje PASS mostrado al final. Si se informa de un error, no sustituir manualmente los archivos ni ejecutar la nueva copia sobre la cadena. La verificación sobre la instalación real solo puede realizarse en tu equipo. No es necesario iniciar otra etapa de investigación.

## Archivos y reproducción
- `binaries/`: seis ejecutables Rust de distribución candidata (ningún laboratorio ejecutable).
- `fuentes/`: árbol fuente Rust/BPQA con las ocho modificaciones CP50, identidad pública de compilación y parche CP50. No incluye datos privados ni las dependencias de terceros ya fijadas en el caché del checkpoint CP42. El manifiesto de distribución original BPQA describe las fuentes previas al parche; el SHA256SUMS de este kit describe esta entrega.
- Si se requiere reconstrucción: usar Rust 1.100.1 y el caché Cargo ya entregado en CP42; ejecutar desde `fuentes/epb-sidecar`:
```sh
cargo build --offline --locked --release --features epb6-candidate --jobs 3 \
  --bin epb-peer-lab --bin epb-tunnel-lab --bin epb-policy-verify-lab \
  --bin epb-wallet-rehearsal --bin epb-peer-public-rehearsal \
  --bin epb-discovery-public-rehearsal
```
- `evidencia/`: prueba de integración de la billetera/SDK CP44 y la puerta de validación nativa CP42, logs de compilación y transporte local. Los programas de prueba son herramientas de laboratorio, no nuevas funcionalidades. La puerta de C++ fue compilada con los encabezados CP42 y reutilizó las bibliotecas estáticas Core locales de primitivas y UTXO de código sin cambios; no es una nueva compilación completa del daemon.
- `EPBTC_CP51_RESULTADOS.json`: resultados y límites. La prueba anterior de dos nodos y 11 bloques (CP44) permanece como evidencia histórica. No se realizaron 11 bloques de nuevo ni se repitieron los 217 controles criptográficos.

## Límites y cierre
CP51 comprobó las interfaces realmente modificadas: la recuperación de bóvedas cifradas de formato anterior (claves desechables), firma con el mismo formato e identidad de transacción, y aceptación por la puerta C++ nativa en ambos sentidos de versión. Se ejecutó una comprobación de transporte cifrado local. La cadena real, la GUI visual y el daemon completo instalado en Mint no se probaron desde este entorno; el paso anterior comprueba la preparación real en Mint sin iniciar el daemon. No se garantiza certificación criptográfica formal ni seguridad absoluta. Internet público permanece pospuesto por el operador.
