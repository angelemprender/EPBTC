# EPBTC Wallet — actualización CP51 (wallet2)

Este paquete actualiza **solo epbtc-wallet**, versión 1.0.0~rc1+cp51.wallet2.
Usa el paquete epbtc-node original 1.0.0~rc1+cp51 (amd64). No contiene
binarios de consenso, datos de cadena ni identidades privadas. No reinicia,
detiene ni sustituye el nodo o la minería. Conserve los respaldos previos.

## Instalación / Installation

Cierre únicamente la ventana de EPBTC Wallet. Ejecute como usuario normal:

```bash
bash INSTALAR_EPBTC_WALLET_FINAL.sh
```

El script contiene el DEB y verifica SHA-256 antes de instalarlo. No elimina datos.
Opciones: --verificar (no instala), --solo-instalar (no abre la Wallet).
Alternativa: `sudo apt install ./EPBTC_WALLET_LINUX_FINAL.deb`. Abra con
`epbtc-wallet` desde el menú o `epbtc-wallet --node "$HOME/EPBTC_LOCAL_CP43/node"`.
No use `sudo` para ejecutar la Wallet; `epbtc wallet-gui` abre la versión antigua.

Close only the Wallet window. Run the script as your normal user; it verifies
the embedded DEB and updates only the Wallet. The original CP51 node must already
be installed. The Wallet opens in the detected language (Spanish if the OS locale
is Spanish; English otherwise). Settings > Language switches immediately and
persists the choice. Do not use sudo to launch the Wallet.

## Datos y recuperación / Data and recovery

```
~/.local/share/epbtc-wallet/
  identities/<address>/public.json
  identities/<address>/vault.gpg
  recovery/EPBTC_RECUPERACION_<address>.txt
  backups/
  config/language.json
  logs/
  active.json
  node.json
  explorer.sqlite
```

Se conserva la estructura existente (incluidos los respaldos de traslado en
migration-backups). La carpeta de datos de usuario se separa de /usr/lib para
evitar cambios por una actualización ordinaria y permitir permisos 0700/0600.
No se copia el código ni la contraseña a ningún servicio.

Las nuevas billeteras privadas (y las nuevas importaciones verificadas) tienen
un TXT automático con información pública, pseudónimo, suite, fecha UTC de
creación si se conoce, fecha de exportación, código EPBTC1 y guía en el idioma
seleccionado. El código es la bóveda OpenPGP cifrada, no una clave en claro.
No contiene contraseña. Guarde una copia fuera del equipo y la contraseña por
separado. Si se trata de una identidad existente, el TXT se crea la primera vez
que se consulta/exporta el código con la contraseña de esa identidad; no se
desbloquea la bóveda automáticamente al instalar. Si no se sabe la fecha de
creación, se indica desconocida. En caso de error al crear el TXT interno,
se conserva la identidad y puede exportarse un respaldo externo tras autorizarlo.

Importar billetera > Propias de la red > Cargar recuperación TXT completa
automáticamente datos públicos, pseudónimo y código. Solo se pide la contraseña.
Los TXT ES/EN usan el mismo bloque de datos. Se comprueba la identidad con el
firmador original, y el nodo sigue siendo la fuente del saldo. Si la identidad
privada ya existe, selecciónela; nunca se sobrescribe automáticamente una bóveda.

Wallet information > View private keys requiere confirmación y contraseña.
La Wallet valida los bytes descifrados contra el documento público con el mismo
firmador CP51. Muestra el material Ed25519 y PQ en hexadecimal. No se escribe en
disco ni se envía a la red. La vista sensible se cierra tras 120 s y se intenta
limpiar el portapapeles usado por el botón Copiar al cerrar. No puede garantizarse
el borrado de todas las copias de memoria Python/Tk, swap, gestores externos de
portapapeles ni protección contra malware o capturas. Nunca revele claves de las
identidades reales en capturas, chats o registros. No se muestran claves privadas
en identidades de solo consulta.

El resumen ya no muestra candidato, saldo local ni altura; Configuración conserva
los diagnósticos y el estado real: laboratorio local, sin lanzamiento público.
Se conserva el mecanismo existente de firma híbrida, verificación y envío.
La consulta BPQA sigue restringida a loopback; no se habilita Internet público.
Historial local por lotes de hasta 200 bloques y consulta hasta 200 salidas; puede
estar atrasado. No se trata de un historial contable completo.

## Pruebas

Se ejecutan las 11 pruebas de regresión de la versión anterior, 6 pruebas
específicas de recuperación TXT/custodia/idiomas y 3 pruebas gráficas reales de Tk
en un servidor aislado con identidades desechables. Las pruebas gráficas usan
diálogos simulados únicamente para introducir la contraseña y elegir el archivo
sin exponer datos. Las claves de prueba se verifican con el binario original.
No se realiza una auditoría externa ni una prueba de Internet; la instalación
real en Linux Mint debe comprobarse en el equipo del usuario. Los cuadros nativos
de selección de archivos dependen también del catálogo de idioma de Tk/sistema.
No se realizaron transferencias reales ni se tocaron identidades del usuario.
