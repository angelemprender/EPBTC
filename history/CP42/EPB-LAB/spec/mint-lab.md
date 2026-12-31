# Laboratorio nativo Linux Mint

No requiere otro Linux, máquina virtual, hypervisor, KVM, Docker, VPS ni acceso administrativo permanente. Use una carpeta dedicada bajo su usuario de Mint. Nunca ejecute los nodos de laboratorio apuntando a ~/.bitcoin ni a una wallet. Todos los tests inician y apagan instancias regtest temporales en loopback con puertos privados. No necesita GPU. Con 16 GB RAM se recomienda compilar con 3 trabajos, bajar a 2 si hay presión de memoria. No active servicios de inicio automático.

## Preparación (revisar en Mint antes de instalar)
El entorno de referencia usó C++20, CMake/Ninja, Rust 1.100.1 pinneado, dependencias de Bitcoin vía depends, Python con pycapnp 2.2.1 y pyzmq 27.1.0. Se necesita internet para dependencias originales y toolchain, y espacio libre para dos builds. No se han ejecutado los pasos de instalación de Mint en este entorno; se revisarán versiones de su equipo antes de ejecutarlos. Se recomienda entorno venv, no pip global. Dependencias típicas en Mint 22.x: build-essential, g++/gcc, pkg-config, cmake, ninja-build, python3, python3-venv, git, curl, ca-certificates, unzip, patch, autoconf, automake, libtool, bison, gperf. Versiones exactas del compilador y CMake de referencia: evidence/bitcoin-build-configuration.txt. Si la distribución no satisface C++20 y los requisitos del upstream, no sustituir silenciosamente la versión del código; ajustar el toolchain.

## Flujo
1. Extraer el archivo de checkpoint en carpeta nueva. Dentro de EPB-LAB, ejecutar `sha256sum -c CHECKPOINT_SHA256SUMS`.
2. Verificar espacio, compilador, herramientas y socket local. Crear y activar un venv con pycapnp 2.2.1 y pyzmq 27.1.0. Instalar Rust vía fuente oficial usando el toolchain pinneado en epb-sidecar/rust-toolchain.toml. No se instalan herramientas ni servicios globalmente desde los scripts del proyecto.
3. `EPB_BUILD_JOBS=3 ./scripts/build-epb-lab-nodes.sh` restaura y construye tanto original como candidato. No lanza instancias.
4. `CARGO_BUILD_JOBS=3 ./scripts/build-epb-sidecar.sh` compila y vuelve a verificar en la plataforma nueva.
5. `./scripts/run-epb-mint-lab.sh` genera carpeta de evidencias y su archivo tar.gz. Ejecuta pruebas pendientes de línea base, integración de IPC/ZMQ/reorg, dos nodos con túnel en loopback y verificaciones cruzadas de la compilación local.
6. Revisar códigos de salida, logs y datos antes de compartir. Enviar sólo el archivo de resultados que imprime el script. No enviar datadirs, wallets, seeds, cookies RPC o claves personales. No utilizar las claves ni scripts públicos del laboratorio para valor real.

La salida 0 del runner no demuestra que la red sea segura para producción. Esta prueba sigue siendo laboratorio e incluye funcionalidades aún sin consenso PQ obligatorio. Si el runner falla, no borrar evidencias y compartir el tar.gz; se continuarán las correcciones.

## Actualización checkpoint 05

Colab permitió verificar los casos originales mptest, ipc_tests e interface_ipc_cli.py (sin generación de bloques) y 9 comprobaciones de interfaces reales EPB. Pendientes de validación por primera vez: interface_ipc.py, interface_ipc_mining.py, interface_zmq.py y el flujo EPB completo de eventos ZMQ/IPC y reorganización. El runner local ejecuta asimismo las comprobaciones ya aprobadas cuando hay nuevos binarios construidos en Mint: es una verificación cruzada de compilación/plataforma, no nuevos casos de prueba. No se precisa KVM ni hipervisor.

## Actualización CP06

El ensayo de reproducción en Colab cerró el escenario acotado de propagación a través del túnel local, eventos ZMQ de conexión y desconexión, reconciliación del IPC y Merkle en ambos sidecars y auditoría, con 11 comprobaciones. El runner Mint ya previsto debe completar las tres pruebas originales con generación de bloques y la ejecución EPB original --full; la nueva prueba de reproducción no sustituye esas pruebas. Si se repite el nuevo arnés en Mint, hacerlo como verificación cruzada de binarios recién compilados y no contarlo como casos únicos nuevos. Ver STATUS.md para detalles.

## Actualización CP07 — cierre

Las cuatro ejecuciones originales pendientes se aprobaron en Linux Mint nativo con los binarios ya compilados del CP06: tres casos originales y EPB --full (13/13). Los logs acreditan IPC, ZMQ TCP/UNIX e IPv6, y parada limpia del nodo EPB. Preflight 9/9. No repetir estas pruebas salvo necesidad de regresión tras cambios o para comparar una nueva compilación. Ver `evidence/mint-cp07/` y STATUS.md. La validación no demuestra seguridad de producción ni integración PQ obligatoria.
