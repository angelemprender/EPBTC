# EPBTC — instaladores Linux y guía para Windows WSL2
## Candidato CP51 · AMD64 (x86-64)

EPBTC (Evolutionary Polymorphic Bitcoin) conserva su código, génesis y perfil CP51.
Se trata de una distribución candidata para laboratorio, **sin lanzamiento público**.
El número de versión del paquete Debian `1.0.0~rc1+cp51` identifica el empaquetado
y no supone una versión nueva del protocolo.

### 1. Generar los dos instaladores en la notebook de Ángel

Extraer el ZIP en el directorio del proyecto y ejecutar como usuario normal:

    cd "$HOME/Documentos/ANGEL EMPRENDER LTD/EPBTC"
    unzip -q EPBTC_INSTALADORES_KIT.zip -d EPBTC_INSTALADORES_KIT
    python3 EPBTC_INSTALADORES_KIT/GENERAR_INSTALADORES.py

La fuente predeterminada es `$HOME/EPBTC_CP51_RUNTIME`. El script comprueba
la estructura exacta, todos sus manifiestos, los hashes de los seis binarios
CP51 y del minero original, los seis documentos públicos y la identidad nativa.
Los archivos Core originales se toman de esa copia CP51 local y se comparan
con su manifiesto; no se sustituyen ni recompilan. No se accede al datadir ni
a las billeteras. No es necesario detener EPBTC únicamente para generar los paquetes.

Requisitos para generar: Linux AMD64, Python 3.11+, dpkg-deb, dpkg-shlibdeps
y readelf. En caso de que falten las herramientas de empaquetado, instalar
únicamente las dependencias del sistema (puede requerir Internet):

    sudo apt install dpkg-dev binutils

Salida en `EPBTC_INSTALADORES_CP51/` dentro del directorio actual:

- `EPBTC_NODE_LINUX.deb`
- `EPBTC_WALLET_LINUX.deb`
- `LEEME.md` (esta guía).
- `SHA256SUMS` (huellas de los paquetes y documentación).
- `EPBTC_PAQUETES_RESULTADOS.json` (evidencia local de empaquetado).

Un destino existente nunca se sobreescribe. Para una salida diferente,
usar `--output RUTA_NUEVA`. Para un runtime CP51 ubicado en otra ruta,
usar `--runtime RUTA_AL_RUNTIME`. No elegir un directorio de datos.
No ejecutar el generador con sudo. Al finalizar debe indicar PASS.

El paquete Node contiene el runtime íntegro (incluido el motor de wallet y
SDK que comparte el mismo árbol de integridad). El paquete Wallet instala
el acceso gráfico y depende de la versión exacta de Node y de Python Tk.
No se duplican dos motores; no se crean servicios systemd ni tareas de minería.

### 2. Instalación Linux Mint 22 / Ubuntu 24.04 AMD64

Los dos paquetes generados se destinan a sistemas de esta familia,
con las dependencias del sistema disponibles. No se afirma compatibilidad
con otras distribuciones o arquitecturas sin prueba.

Comprobar archivos:

    cd EPBTC_INSTALADORES_CP51
    sha256sum -c SHA256SUMS

Antes de instalar para operar con la cadena existente, detener limpiamente
el supervisor anterior con Ctrl+C en su terminal. No usar dos supervisores sobre
el mismo directorio de nodo. Si existe una minería manual, terminarla también.
La generación anterior no requiere detenerlos.

    sudo apt install ./EPBTC_NODE_LINUX.deb ./EPBTC_WALLET_LINUX.deb
    epbtc verify

APT puede pedir descargar dependencias normales del sistema si faltan.
Instalar los paquetes no crea una nueva cadena, credenciales ni billetera;
tampoco inicia procesos EPBTC. Ejecutar nodo o wallet como usuario normal, nunca sudo.

### 3. Ángel: conservar la cadena existente

No ejecutar init sobre el nodo existente. No borrar `EPBTC_LOCAL_CP43`,
no reemplazar claves ni copiar las bóvedas a otro equipo.

Cuando se decida volver a arrancar, usar en una terminal:

    epbtc run "$HOME/EPBTC_LOCAL_CP43/node"

Y en otra terminal:

    epbtc status "$HOME/EPBTC_LOCAL_CP43/node"
    epbtc-wallet --node "$HOME/EPBTC_LOCAL_CP43/node"

La wallet conserva la interfaz CP44 del runtime CP51. Abrir la billetera
existente mediante sus controles de selección de archivos/directorios,
sin crear una nueva en su lugar. También puede abrirse desde el menú
de aplicaciones con el nombre EPBTC Wallet.

Para detener el nodo: Ctrl+C en la terminal que lo ejecuta.
La instalación no elimina el runtime anterior; conservarlo mientras
se valida el empaquetado. No arrancar dos supervisores sobre el mismo datadir.

### 4. Nuevo operador (laboratorio, no red pública)

Usar una ruta nueva, corta, en el HOME Linux. No compartir directorios de datos,
contraseñas, credenciales privadas ni bóvedas del fundador.

    epbtc init "$HOME/.epbtc-candidate"
    epbtc run "$HOME/.epbtc-candidate"

En otra terminal:

    epbtc status "$HOME/.epbtc-candidate"
    epbtc-wallet --node "$HOME/.epbtc-candidate"

El nodo nuevo parte del génesis público fijo, no realiza otra ceremonia de
génesis ni recibe automáticamente los bloques ya minados por Ángel. El perfil
candidato no tiene semillas DNS o fijas y el transporte CP51 requiere pares
autenticados configurados explícitamente (máximo 8 rutas por nodo).
No hay descubrimiento abierto automático de pares; sin un par configurado,
no habrá sincronización con otros operadores. La prueba de Internet público
queda pendiente conforme a la decisión de limitar el ensayo a laboratorio.
No abrir puertos del router para esta instalación de laboratorio.

### 5. Windows mediante WSL2 (misma versión, sin .exe propietario)

No hace falta desarrollar ni mantener otro motor. La persona debe instalar WSL2
y Ubuntu 24.04 desde PowerShell con permisos de administrador:

    wsl --install -d Ubuntu-24.04

Si esa distribución no figura disponible, consultar:

    wsl --list --online

Reiniciar Windows si se solicita y abrir Ubuntu para crear un usuario Linux.
Confirmar que se ejecuta en WSL2 desde PowerShell:

    wsl --list --verbose

Copiar los dos paquetes Debian y SHA256SUMS desde Descargas de Windows a una
carpeta de trabajo dentro del HOME de Ubuntu. Si se comprueba el manifiesto
completo, copiar también LEEME.md y EPBTC_PAQUETES_RESULTADOS.json.
Se puede abrir el sistema de archivos de Ubuntu en el Explorador ejecutando
`explorer.exe .` desde Ubuntu.

En una terminal de Ubuntu, dentro de la carpeta de los paquetes, ejecutar
los comandos del apartado 2. Luego, si corresponde, usar el apartado 4.
Mantener las bases de datos, sockets y bóvedas dentro del HOME Linux, no bajo
`/mnt/c` ni en directorios compartidos de Windows.

La interfaz gráfica necesita soporte de aplicaciones Linux gráficas WSLg
(en una edición compatible de Windows con WSL actualizado). En caso de no
disponer de WSLg, el CLI `epbtc wallet --help` es la alternativa local.
No se han probado Windows, WSL2, WSLg o la instalación gráfica en dicho sistema;
tampoco se entrega un ejecutable nativo para Windows.

Documentación oficial:
- https://learn.microsoft.com/windows/wsl/install
- https://learn.microsoft.com/windows/wsl/tutorials/gui-apps
- https://learn.microsoft.com/windows/wsl/filesystems

### 6. Estado y límites de distribución

Este empaquetado no modifica consenso, tokenómica, firmas, transporte,
wallet ni política BPQA. El perfil original permanece como candidato,
sin publicación; no se declara seguridad postcuántica absoluta ni valor monetario.
El aviso interno READY CP44 CANDIDATE y la etiqueta CP44 de la interfaz pueden
permanecer porque no se editaron los archivos del runtime.

La generación verifica los dos paquetes extrayéndolos sin instalar y comparando
el contenido del runtime. No reemplaza la comprobación funcional de instalación
en el sistema destino. El manifiesto SHA-256 detecta cambios, pero no equivale
a una firma independiente de distribución.

Génesis:
`00000000d2cdbb180eaa2dacdf93f769665ad42c17f95dab995c72e07405cdea`

Perfil:
`0364042391f42071b82e4aab02bdba5c8a0ce943031f0d3d02d705b6680d8347`

Antes de redistribuir públicamente, deben estar disponibles el código fuente
correspondiente a los binarios, los avisos de licencia y las instrucciones
de compilación aplicables; esta entrega empaqueta el software local y conserva
los avisos originales. No es una publicación ni una aprobación del lanzamiento.
