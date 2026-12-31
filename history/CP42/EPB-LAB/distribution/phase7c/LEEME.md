# CP37 — 7C integración completa de ensayo
**SIN VALOR REAL. No génesis definitivo ni lanzamiento público.** Todos los binarios,
SDK, wallet CLI y GUI de CP36 se conservan; solo nuevas herramientas de integración.
No se ejecutan pruebas de aceptación hasta que el creador instale el proyecto completo.
No es necesario instalar este checkpoint ahora.

## Cuando corresponda la validación final en Mint
Instalación local reversible, sin sudo, sin red automática:
```bash
bash EPBTC_PRUEBA_MINT_7C.sh --install
EPB="$HOME/.local/opt/epbtc-rehearsal-7c/epbtc"
"$EPB" wallet-gui
```
Para GUI requiere Python Tk (python3-tk en Mint) y GnuPG; referencia CP36.
La prueba integral en una sola notebook (sin tocar datos instalados):
```bash
bash EPBTC_PRUEBA_MINT_7C.sh --self-test
```
16 comprobaciones planificadas: identidades desechables, descubrimiento, topología
A–B–C, tres wallets en suites 1/3/2, propagación de bloques y transacciones,
confirmaciones y cambio, incorporación tardía de C, reinicio de C y recuperación,
tres coincidencias de estado UTXO, tres exploradores independientes. Se crean
directorios privados temporales y se detienen los procesos antes de retirar
datos temporales. No se contacta Internet. Solo envía el ZIP de resultados.
La GUI CP36 pendiente puede probarse de forma separada con `--gui-test` si se
necesita aislar un fallo visual; no es necesario repetir el motor CP35 si ya pasó.
El instalador comprueba sus archivos y no sobrescribe instalaciones previas.

## Dos equipos físicos propios por Internet (ensayo expresamente autorizado)
No confundir tres procesos de la notebook con tres equipos ni con Internet.
En fase de pruebas, ambos operadores instalan el mismo paquete, verifican
identidad de cadena y crean directorios de ensayo propios separados. La ruta
inalterada CP34 requiere un contacto inicial intercambiado voluntariamente y
pin mutuo; no se abre ningún puerto automáticamente ni se configuran cortafuegos,
NAT, UPnP o servidores de terceros. El modo de direccionamiento actual admite
loopback o IPv4 pública numérica explícita en dial; una IP privada RFC1918 solo
sirve para bind local en modo público, con port-forward acordado si procede.
Una red LAN con dial privado, IPv6, CGNAT sin mapeo y descubrimiento automático no
están implementados en este candidato. No se promete una red pública operativa.
Para pasos manuales completos, ver `INTERNET.md` dentro de la instalación.

La herramienta `network-report` compara observaciones locales de ambos nodos,
sin exponer RPC, cookies, claves, direcciones de pares ni estados privados.
El resultado MATCH distingue identidades de nodo y coincidencia de estado local,
no certifica que estén en máquinas físicas diferentes o que el transporte usó
Internet; esa evidencia requiere que los propios operadores documenten el medio.
Nunca enviar archivos de vault, peer.key ni datadir.
