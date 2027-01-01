# Primeros pasos / Getting started

## Linux AMD64

1. Descargar los paquetes de nodo y wallet y su manifiesto de [CP53 Releases](https://github.com/angelemprender/EPBTC/releases/tag/v1.0.0-rc1-cp53).
2. Verificar las huellas publicadas. Desde la carpeta de los paquetes, si se descargaron todos los archivos que enumera el manifiesto:

   ```bash
   sha256sum -c SHA256SUMS
   sudo apt install ./EPBTC_NODE_LINUX.deb ./EPBTC_WALLET_LINUX.deb
   epbtc verify
   epbtc open --help
   ```

3. Inicializar una identidad propia como usuario normal, en un directorio nuevo (no reutilizar ni borrar otros nodos):

   ```bash
   epbtc init "$HOME/EPBTC_NODO" --rpc-port 28461
   ```

4. Obtener una tarjeta pública firmada y vigente de cualquier participante alcanzable. Iniciar el nodo con la ruta real de dicha tarjeta:

   ```bash
   epbtc open "$HOME/EPBTC_NODO" --public --seed /ruta/tarjeta-publica.json
   ```

5. En otra terminal, verificar el estado:

   ```bash
   epbtc peers "$HOME/EPBTC_NODO"
   epbtc status "$HOME/EPBTC_NODO"
   ```

Comparar el génesis, la altura y el hash del último bloque con otros participantes. READY señala que el proceso inició; comprobar también pares y sincronización. Si desea ofrecer un contacto inicial a otros operadores, siga [NETWORK.md](NETWORK.md).

## Windows 11 AMD64

Descargar [CP53 R5](https://github.com/angelemprender/EPBTC/releases/tag/v1.0.0-rc1-cp53-windows-r5), verificar el ZIP y sus archivos según el manifiesto de la versión, extraerlo y seguir su LEEME. El asistente utiliza WSL2/WSLg y los mismos paquetes Linux; el acceso Node (open) permite iniciar la modalidad de descubrimiento con un contacto vigente o una agenda existente. La modalidad de salida no requiere abrir puertos entrantes. R5 conserva los accesos anteriores de nodo y wallet.

## Wallet y herramientas / Wallet and tools

La aplicación gráfica de la wallet se ejecuta con `epbtc-wallet`. Los comandos `epbtc wallet`, `epbtc explorer` y `epbtc mine` conservan sus interfaces de la base; consultar la ayuda y los manuales de la distribución antes de utilizarlos. Instalar o iniciar el nodo no inicia minería automática.

## English

Verify the release checksums, install both Linux packages, run `epbtc verify`, create your own isolated node directory, and use the commands above to join through a fresh signed contact obtained from any reachable participant. Check peer connections and block synchronization; READY alone denotes process startup. Windows R5 uses WSL2/WSLg and includes an outbound Node (open) launcher. Follow its bundled instructions. Mining is not started automatically. See [NETWORK.md](NETWORK.md) and [SECURITY.md](SECURITY.md).

