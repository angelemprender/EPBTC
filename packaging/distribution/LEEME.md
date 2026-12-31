# EPBTC — distribución CP51
Evolutionary Polymorphic Bitcoin · Linux AMD64 (x86-64) · Windows mediante WSL2

**Distribución candidata para laboratorio. No es una publicación de la red.**
Nodo: `1.0.0~rc1+cp51`. Wallet: `1.0.0~rc1+cp51.wallet2`.
El número de paquete no modifica la cadena ni representa un nuevo protocolo.

## 1. Preparación del paquete por el operador original

Este apartado es exclusivamente para Ángel, que tiene el Node original generado
en Linux Mint. El resto de operadores recibe el ZIP de distribución resultante.
Comprobar que existen:

- `~/EPBTC_CP51_RUNTIME/` (software original, no datadir).
- `EPBTC_INSTALADORES_CP51/EPBTC_NODE_LINUX.deb` y su `SHA256SUMS` original
  en la carpeta del proyecto.

Desde la carpeta principal del proyecto, como usuario normal:

```bash
cd "$HOME/Documentos/ANGEL EMPRENDER LTD/EPBTC"
unzip -q EPBTC_DISTRIBUCION_KIT.zip -d EPBTC_DISTRIBUCION_KIT
(cd EPBTC_DISTRIBUCION_KIT && sha256sum -c SHA256SUMS)
python3 EPBTC_DISTRIBUCION_KIT/GENERAR_DISTRIBUCION.py
```

El generador requiere Python 3.11+ y dpkg-deb. Reutiliza el DEB original del
Node **byte por byte** y el DEB de Wallet que ya se comprobó en Mint. Compara
el Node con su SHA256SUMS original, todo el contenido del runtime CP51, los
hashes fijados, documentos públicos y probe de identidad; comprueba el
lanzador y metadatos. Verifica el DEB de Wallet mediante la huella aprobada.
No compila ni instala software, no detiene ni enciende el nodo, no inicia
minería, no lee directorios de usuario con identidades ni copia la blockchain.

Salida: carpeta `EPBTC_DISTRIBUCION_CP51/` y ZIP
`EPBTC_DISTRIBUCION_CP51.zip`, ambos en el proyecto. El ZIP contiene
exclusivamente los dos DEB, fuentes de la Wallet, manuales ES/EN, evidencia
de Wallet, informe de empaquetado y SHA256SUMS. No incluye ninguna billetera
o archivo de recuperación personal. En particular, **nunca comprimir toda
la carpeta principal EPBTC**, pues puede contener respaldos privados.
No sobrescribe una distribución existente. Puede indicar
`--node-deb RUTA`, `--node-manifest RUTA`, `--runtime RUTA` y
`--output NUEVA_CARPETA` si fuera necesario. Si una validación falla, detenerse;
no sustituir archivos ni omitir comprobaciones.

Ángel: no se requiere reinstalar, tu Wallet wallet2 ya está instalada y
probada. El Node no se debe actualizar para consolidar esta distribución.

## 2. Instalación Linux Mint 22 / Ubuntu 24.04 AMD64
Para el nuevo operador: extraer el ZIP de distribución dentro del HOME
de Linux. Desde la carpeta extraída:

```bash
sha256sum -c SHA256SUMS
sudo apt install ./EPBTC_NODE_LINUX.deb ./EPBTC_WALLET_LINUX.deb
epbtc verify
```

Si las dependencias de sistema no están instaladas, APT podrá descargarlas.
No se instala un servicio automático, ni se crea un nodo, ni una billetera,
ni se inicia minería. No se ha validado otra arquitectura/distribución.
El hash verifica integridad respecto al manifiesto entregado; no constituye
una firma independiente del editor. Usar una fuente de distribución confiable.

Si se sustituye una instalación anterior del Node, detener primero su
supervisor con Ctrl+C y la minería manual, para evitar dos supervisores
en el mismo datadir; una actualización únicamente de Wallet exige cerrar
la aplicación, no el Node. Nunca ejecutar nodo o wallet con sudo.

## 3. Nuevo nodo y Wallet
En un equipo nuevo, elegir una ruta de datos nueva:

```bash
epbtc init "$HOME/.epbtc-candidate"
epbtc run "$HOME/.epbtc-candidate"
```

En otra terminal:

```bash
epbtc status "$HOME/.epbtc-candidate"
epbtc-wallet --node "$HOME/.epbtc-candidate"
```

En una instalación que ya tiene datos, omitir init y usar su ruta existente.
Ángel utiliza `"$HOME/EPBTC_LOCAL_CP43/node"` y no debe crear otro nodo
sobre la misma cadena. No borrar ni trasladar los datos del Node.

La cadena se inicia desde el génesis fijo, no vuelve a efectuar la ceremonia.
No se incluyen los bloques minados por otro operador. No hay semillas DNS
ni fijas ni descubrimiento abierto automático; el CP51 requiere pares
autenticados configurados explícitamente (hasta ocho rutas). Sin un par con
la cadena existente, no hay sincronización de sus bloques. La conexión
por Internet público se pospuso; no abrir puertos para este laboratorio.
Detener el Node con Ctrl+C en su propia terminal.

Abrir la Wallet desde el menú EPBTC Wallet o con `epbtc-wallet --node RUTA`.
El subcomando histórico `epbtc wallet-gui` abre la interfaz anterior:
usar el nuevo comando. En Configuración se elige Español o English.

### Minería opcional
El minero viene en el paquete Node, no es una tercera instalación.
Necesita su nodo ejecutándose y una dirección pública de recompensa válida,
distinta de las dos direcciones económicas fijas. No necesita las claves
privadas de la dirección de recompensa para minar. Para examinar los
parámetros sin iniciar minería:
```bash
epbtc mine --help
```
La minería real requiere dirección, número de bloques o altura de destino,
hilos y confirmación explícita; nunca se activa al instalar. La dificultad,
consenso y reparto de recompensas son los originales.

## 4. Wallet y recuperación
Crear billetera genera una identidad privada con custodia local cifrada;
el TXT de recuperación se guarda automáticamente en
`~/.local/share/epbtc-wallet/recovery/` (modo 0600).
Los datos privados cifrados están en `~/.local/share/epbtc-wallet/identities/`,
separados del software de instalación de solo lectura en /usr/lib.
Ese directorio pertenece al usuario, no a root. Para identidades antiguas
el TXT se crea al autorizar la primera consulta/exportación de recuperación.

Guardar una copia del TXT fuera de la computadora y la contraseña por
separado. El TXT contiene datos públicos, pseudónimo y un código que
encapsula la bóveda cifrada; no incorpora la contraseña ni claves en claro.
No subir ni publicar el TXT o la bóveda, ni compartir las claves privadas.

En una aplicación nueva:
**Importar billetera > Propias de la red > Cargar recuperación TXT**.
Seleccionar el archivo, introducir la contraseña y comprobar que se
recupera la misma dirección. La reconstrucción y verificación de identidad
se hacen localmente; el Node aporta el saldo. Si ya existe la identidad,
seleccionarla sin sobrescribir su bóveda. No se recuperan secretos desde
la blockchain. Una contraseña perdida no puede obtenerse desde la red.
Para visualizar las claves: Información de la billetera > Ver claves privadas,
confirmar y autorizar con contraseña. No capturar esa pantalla ni transmitir
su contenido. La consulta de saldo BPQA permanece local (loopback).
El historial es limitado; consultar README de Wallet en el ZIP de fuentes
para detalles de los límites, y las instrucciones de la aplicación.

## 5. Windows utilizando WSL2 (sin EXE diferente)
Microsoft documenta instalación de WSL2 y soporte GUI mediante WSLg.
Se utilizan **los mismos dos paquetes Linux AMD64**; no hay recompilación
Windows. Guía para Windows x64 con WSLg compatible (Windows 11 recomendado).
No probado en Windows/WSL2/WSLg para EPBTC.

En PowerShell como administrador:

```powershell
wsl --list --online
wsl --install -d Ubuntu-24.04
```

Si Ubuntu-24.04 no figura, detenerse; verificar su nombre/disponibilidad en
el listado. Reiniciar Windows si se solicita, abrir Ubuntu y crear un usuario
Linux. Confirmar desde PowerShell que Ubuntu figura en versión 2:

```powershell
wsl --list --verbose
```

Si figura versión 1, migrar la distribución correspondiente con
`wsl --set-version Ubuntu-24.04 2`. Actualizar WSL, si hace falta,
mediante `wsl --update`. En Ubuntu ejecutar `explorer.exe .` para abrir
su HOME en el Explorador de Windows. Copiar allí el ZIP consolidado completo,
extraerlo e instalar los mismos DEB según el apartado 2. Si se necesita
unzip, instalarlo con `sudo apt install unzip`. Iniciar un nodo y la Wallet
según el apartado 3 desde Ubuntu; no ejecutarlos con sudo. WSLg debe estar
disponible para abrir la GUI. En su ausencia puede usarse la interfaz CLI
original (`epbtc wallet --help`), que no sustituye automáticamente los datos
cifrados de la aplicación gráfica.
Guardar datos y bóvedas dentro del HOME Linux, no en /mnt/c.
No se promete accesibilidad pública desde WSL2 ni se configura su red.

Documentación:
- https://learn.microsoft.com/windows/wsl/install
- https://learn.microsoft.com/windows/wsl/tutorials/gui-apps
- https://learn.microsoft.com/windows/wsl/filesystems

## 6. Evidencia y límites
Las pruebas de Wallet en Mint fueron confirmadas por el operador: instalación,
resumen, creación, TXT, permisos privados, idioma ES/EN, visualización de claves
y recuperación externa en entorno limpio. El saldo de la identidad recuperada
era cero; no se probó un gasto con esa identidad recuperada. Se conservan las
20 comprobaciones previas del DEB de Wallet (11 regresión, 6 correctivos, 3
gráficas); no se vuelven a ejecutar por empaquetar el mismo archivo.
El generador solo consolida el software. No valida desde Internet ni realiza
transacciones, minería, una auditoría externa o certificación postcuántica.
No constituye lanzamiento, confirmación de seguridad absoluta ni valor
monetario. Windows queda documentado, no probado.

Génesis: `00000000d2cdbb180eaa2dacdf93f769665ad42c17f95dab995c72e07405cdea`.
Perfil: `0364042391f42071b82e4aab02bdba5c8a0ce943031f0d3d02d705b6680d8347`.

El archivo README interno del Node original permanece intacto y puede referir
a la GUI anterior; gobierna esta guía actualizada para instalar Wallet.
El ZIP de fuentes incluye el overlay Wallet aprobado, avisos de licencia,
script de construcción y pruebas. Las fuentes correspondientes del Node,
incluidas las de Core modificado y CP51 Rust/BPQA, no están incluidas en esta
consolidación; conservar los checkpoints fuente y preparar su entrega y
las instrucciones de compilación/licencias aplicables antes de redistribuir
públicamente los binarios. No entregar archivos de recuperación privados.
