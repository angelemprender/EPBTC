# EPBTC CP23 — laboratorio privado Linux Mint (fase 4D)

**Sin valor. No es mainnet ni red pública. No usar claves ni fondos reales.**

Ejecutables Linux x86_64 ya compilados. GLIBC máxima requerida 2.38 (Core), GLIBCXX 3.4.32. Requiere Python 3, AF_UNIX y TCP loopback, espacio local; sin sudo, Docker, hipervisor, paquetes Python externos ni Internet. No se modifica el sistema.

## Prueba integral

Descomprimir en una carpeta local. Abrir Terminal en esa carpeta. Ejecutar:

    bash run-mint.sh

El arnés crea tres nodos descartables, genera credenciales de transporte temporales, prueba arranque protegido, propagación en ambos sentidos, apagado, recuperación y reinicio. Verifica hashes antes de ejecutarlos. Al final produce EPBTC_RESULTADOS_4D_*.zip. Adjuntar ese ZIP incluso si falla. Las claves temporales y los datadirs no se incluyen.

El entorno de desarrollo bloqueó la creación de sockets AF_UNIX; la prueba estricta aguarda Mint. Una prueba separada con sustituto TCP loopback y nodos CP22 comprobó lógica de enlaces y propagación; el sustituto no figura en este paquete. Los binarios CP23 se compilaron y sus restricciones de arranque se probaron. No se da por aprobado el aislamiento UNIX hasta recibir resultados nativos.

## Uso manual local (opcional, después del ensayo)

    python3 epb-node.py verify
    python3 epb-node.py init /tmp/epb-a --rpc-port 29643
    python3 epb-node.py run /tmp/epb-a

En otra terminal:

    python3 epb-node.py status /tmp/epb-a
    python3 epb-node.py block /tmp/epb-a 0
    python3 epb-node.py peers /tmp/epb-a

Parada normal: Ctrl+C en la terminal del supervisor. Las carpetas conservan el estado. No utilizar directorios ajenos ni una clave que tenga valor.

### Pares privados

Se intercambia exclusivamente peer.pub.json; verificar su SHA-256 por canal independiente. Cada par tiene alias, clave pública fijada, rol dial/accept y endpoint del puente. Para dos máquinas en LAN privada, ambas deben crear su nodo con --private-lan y elegir endpoints RFC1918; no abrir a Internet, no reenviar puertos. El que acepta usa su propia IP LAN; el que marca usa la IP remota. Descubrimiento manual por ahora, sin DNS/servidor central. Cambios de pin requieren decisión del propietario con nodo parado; sin reemplazo silencioso. RPC sólo loopback. P2P Core sin listener; los extremos Core se conectan por socket UNIX a su puente, y los puentes se autentican entre sí.

Los datos de la cadena son públicos por diseño. No se garantiza invulnerabilidad cuántica ni seguridad frente a administrador local comprometido. 8 rutas máximo por nodo, 16 peticiones locales simultáneas, un enlace activo por par. No se cambia consenso, génesis, asignación ni política económica de CP22. Licencia Bitcoin MIT; sidecar BPQA GPL-3.0-only. Fuentes y parches en checkpoint CP23.
