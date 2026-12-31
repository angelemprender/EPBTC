# EPBTC CP36 — interfaz gráfica nativa 7B
Ensayo exclusivamente, sin valor real. Nuevo front-end Tkinter, en español, con
modo oscuro (azul medianoche, azul acero, dorado, turquesa) y modo claro. No
modifica los binarios, consenso, política monetaria, SDK, firmador, protocolo ni
explorador del CP35. No hay servidor web de la wallet ni telemetría. Linux x86_64
glibc >=2.38; Python 3, Tkinter (python3-tk en Mint) y GnuPG. La instalación es
local y no abre el nodo ni la GUI automáticamente.

## Autoprueba
Desde una sesión gráfica normal de Mint (no sudo, no SSH sin display):
```bash
bash EPBTC_PRUEBA_MINT_7B_GUI.sh --self-test
```
La prueba abre una ventana temporal con datos desechables, recorre las páginas
y los dos temas, valida interacción de confirmaciones/cancelaciones y prueba el
controlador con nodo propio aislado si es posible. Exporta solo ZIP de resultados.
No usa ninguna billetera preexistente ni la red pública.
Si falta Tk: verifica con `python3 -c "import tkinter"`. Instala el paquete
`python3-tk` con el gestor de paquetes de Mint y vuelve a ejecutar. La prueba
declara explícitamente si el entorno carece de pantalla o AF_UNIX; no lo confunde
con una prueba nativa aprobada.

## Instalación voluntaria y uso
```bash
bash EPBTC_PRUEBA_MINT_7B_GUI.sh --install
EPB="$HOME/.local/opt/epbtc-rehearsal-7b-gui/epbtc"
"$EPB" wallet-gui
```
En Configuración crea o abre una billetera de ensayo en un directorio privado,
conecta el directorio de un nodo local que esté en ejecución y selecciona un
archivo SQLite externo para el historial. Elige la suite al crear (3 = por
defecto). La interfaz no inicia ni mina el nodo por sí misma. Ejemplo, solo si
quieres un nuevo nodo de ensayo:
```bash
"$EPB" init "$HOME/epb7bg"
"$EPB" run "$HOME/epb7bg"
```
En otra terminal se puede abrir el escritorio preseleccionando rutas externas:
```bash
"$EPB" wallet-gui --node "$HOME/epb7bg"
```
Usa Recibir para copiar una dirección; la minería de ensayo a esa dirección
se hace mediante `"$EPB" wallet mine --node "$HOME/epb7bg" --to DIRECCION --count 101`.
Después Actualizar; la madurez es de 100 bloques. El historial necesita
sincronización del índice local por lotes y muestra salidas confirmadas, no
mempool ni contabilidad completa. La wallet muestra saldo consultado, no saldo en
tiempo real. Las transferencias se preparan en Polym enteros, exigen revisión
de destinatario e importes, contraseña para firmar, prueba de Core y segunda
confirmación para transmitir. Si cambia el estado de red, rehacer el plan; no
se reintenta automáticamente. No usa frases semilla: respaldo privado completo
del directorio con public.json y vault.gpg. No copiar claves ni respaldos al chat.

La CLI y el SDK CP35 siguen disponibles. El paquete no agrega móvil, QR,
hardware wallet, coordinador de minería, dirección HD ni custodia en la nube.
No usar fondos reales ni generar credenciales definitivas antes de 7E.
