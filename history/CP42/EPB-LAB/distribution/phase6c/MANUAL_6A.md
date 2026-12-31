# EPBTC — nodo privado instalable (candidato de ensayo)

**Sin valor, no mainnet.** El paquete contiene exactamente los ejecutables CP28 utilizados en 5D Mint (20/20). El código de consenso, economía y puente BPQA no cambia. Linux x86_64; Python 3, Bash y glibc >= 2.38. No requiere sudo, Docker, KVM, servidores centrales ni conexión a Internet. No instala servicio ni inicia proceso automáticamente. Los hashes permiten comprobar integridad, no sustituyen autenticidad de la fuente.

## Instalación
Descargar EPBTC_NODO_PRIVADO_LINUX.sh, verificar el hash de la entrega, ejecutar:
    bash EPBTC_NODO_PRIVADO_LINUX.sh --install
Destino predeterminado: ~/.local/opt/epbtc-rehearsal. Puede elegirse otro con --prefix. No sobrescribe instalaciones. Aplicación y datos permanecen separados; no contiene wallet, firmador de fixture ni claves privadas.
    EPB="$HOME/.local/opt/epbtc-rehearsal/epbtc"
    "$EPB" verify
    "$EPB" --help

## Nodo persistente
Elegir un directorio NUEVO (fuera de la instalación, ruta corta: socket UNIX máximo 100 bytes):
    N="$HOME/epb-demo"
    "$EPB" init "$N"
    "$EPB" public "$N" > "$HOME/epb-demo-public.json"
    "$EPB" run "$N"
El proceso se mantiene en primer plano; Ctrl+C lo cierra. En otra terminal, definir EPB y N de nuevo:
    "$EPB" status "$N"
    "$EPB" peers "$N"
    "$EPB" block "$N" 0
Para minería de ensayo explícita (sin valor), en terminal de control:
    "$EPB" mine "$N" 1
Los bloques se guardan en N/data; nunca se usa ~/.bitcoin ni datos de otra red. Reiniciar con run del mismo N conserva estado. Los logs quedan en N/logs. No compartir N/peer.key, cookies RPC ni directorio completo; public solo exporta la credencial pública de transporte. La clave del transporte no es una clave de fondos.

## Conectar dos equipos privados (opcional)
Cada equipo debe usar el mismo paquete, un directorio independiente inicializado con init --private-lan y una dirección IPv4 privada RFC1918 mutuamente alcanzable. Intercambiar únicamente los archivos públicos por medio de confianza, verificar su identidad y SHA-256; ambos extremos configuran pin antes de iniciar. En A, con archivo de B: 
    "$EPB" peer-add "$N" b /ruta/b-public.json dial 192.168.1.20:39655
En B, con archivo de A:
    "$EPB" peer-add "$N" a /ruta/a-public.json accept 192.168.1.20:39655
Cambiar 192.168.1.20 por la IP privada real de B. El puerto es solo un ejemplo; evitar exponerlo a Internet. B acepta exclusivamente el pin de A. Core no escucha P2P directo; RPC local y proxy UNIX. Después, iniciar B y A con run y consultar peers. Si ambos nodos están en el mismo equipo, usar 127.0.0.1, carpetas distintas y --rpc-port diferente para cada uno. No se modifica el firewall/SO automáticamente. Las dos máquinas físicas no se han probado aquí; 5D comprobó tres nodos nativos en un anfitrión.

## Retirada y recuperación
Cerrar todos los procesos antes de retirar el software. La opción:
    bash EPBTC_NODO_PRIVADO_LINUX.sh --uninstall
retira únicamente el paquete exacto si coincide con su manifiesto y no hay archivos inesperados; no elimina N, sus claves ni datos. Si el instalado cambió, conservarlo e instalar una copia nueva en otra ruta. Para volver a usar N, instalar el mismo candidato y ejecutar run; no regenerar identidad. No usar esta versión para fondos reales ni para preparar una identidad definitiva.

## Fuente
La fuente correspondiente está en el checkpoint EPBTC_CHECKPOINT_31.zip: sources/, patches/, epb-sidecar/, scripts/build-phase5c.sh y distribution/phase6/. Los avisos de licencia existentes se incluyen. Es un paquete privado de ensayo, sin autorización de publicación pública. La eventual distribución definitiva necesitará la identidad y el génesis que minará el creador al final de las siete etapas.
