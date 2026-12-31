# EPBTC — CP33, distribución de ensayo privado
No es mainnet. No usar fondos reales. El génesis definitivo y la habilitación de la red pública se reservan a etapa 7 y a la decisión del creador. Linux x86_64, glibc >= 2.38, Python 3, Bash, usuario sin sudo. No requiere hipervisor, Docker, servidor de actualizaciones ni Internet para instalar.

## Instalación y selección
Obtenga el archivo autónomo y su SHA-256 por un canal de confianza independiente; compruebe el archivo **antes** de ejecutarlo. Un manifiesto incluido en el mismo archivo solo detecta alteraciones respecto a ese archivo, no autentica a su distribuidor. No hay firma definitiva de distribución en esta etapa. No se necesitan claves del creador para instalar.

    sha256sum EPBTC_NODO_PRIVADO_LINUX_6C.sh
    bash EPBTC_NODO_PRIVADO_LINUX_6C.sh --install
    bash EPBTC_NODO_PRIVADO_LINUX_6C.sh --status

Instala dos versiones exactas y comprobadas en ~/.local/opt/epbtc-rehearsal-managed/releases/32 y 33; current apunta a la activa. La 33 contiene el mismo motor C++/Rust, mismo génesis y perfil que 32, y añade el manifiesto de versión y manual. No cambia consenso. Las dos versiones son ensayo, sin valor. No sobrescribe el directorio del instalador 6B ni migra automáticamente datos. El mismo usuario puede seguir usando su directorio de datos de 6B sin copiarlo. Los binarios son los previamente ensayados, no una recompilación nueva.

    EPB="$HOME/.local/opt/epbtc-rehearsal-managed/current/epbtc"
    "$EPB" verify
    "$EPB" init "$HOME/epb-nodo"    # solo para un nodo NUEVO
    "$EPB" public "$HOME/epb-nodo"
    "$EPB" run "$HOME/epb-nodo"

Para un nodo existente NO ejecutar init. Conservar credenciales, configuración, pines de pares y datos en directorio externo al paquete. Consultar manuales originales de 6A/6B en el código fuente para rutas y descubrimiento. Red limitada a loopback o LAN privada configurada explícitamente, contactos con pin aceptado voluntariamente.

## Actualizar/revertir
Antes de cambiar el selector, detener todos los nodos que usen este paquete, cerrar procesos de descubrimiento y guardar copia local segura de los datos y credenciales. El gestor NO inspecciona, altera, borra, detiene ni copia los datos de nodo; tampoco puede detectar todos los procesos que usen otras rutas. El cambio solo afecta a invocaciones futuras y no migra la base de datos.

    bash EPBTC_NODO_PRIVADO_LINUX_6C.sh --rollback
    bash EPBTC_NODO_PRIVADO_LINUX_6C.sh --update
    bash EPBTC_NODO_PRIVADO_LINUX_6C.sh --status

Rollback selecciona CP32 y update CP33, ambos previamente instalados y compatibles exactamente. Se comprueba contenido, red, versión y almacenamiento antes de modificar el enlace current atómicamente. Si la versión objetivo está alterada, rechaza el cambio. No se fuerza selección desde la red. Para una versión futura deberá obtenerse otro instalador confiable, con comprobaciones de compatibilidad y autorización explícita; no se permite instalar una versión arbitraria ni volver a un formato de datos incompatible. No es un protocolo de actualización criptográfica remota ni un rollback de la blockchain.

CP33 contiene código y herramientas propios y upstream bajo sus licencias respectivas; consultar el paquete de fuentes. Los resultados únicamente acreditan las pruebas funcionales registradas, no invulnerabilidad ante ataques cuánticos ni ahorros económicos demostrados.
