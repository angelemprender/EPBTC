# EPBTC 6B — descubrimiento distribuido (ensayo privado)

Mismos binarios de Core y puente CP28 (20/20 Mint 5D). Se añade un ejecutable Rust independiente de descubrimiento. No hay servidor obligatorio, semillas DNS, exploración de rangos IP ni conexiones automáticas a nodos descubiertos. Los operadores intercambian contactos públicos, no claves privadas. Una tarjeta está ligada al génesis/perfil del ensayo y a una identidad de transporte Ed25519 + ML-DSA-65; su vigencia es 24 h. No constituye autorización de acceso ni garantía de identidad humana, disponibilidad, seguridad o resistencia a Sybil.

Instalación opcional: bash EPBTC_NODO_PRIVADO_LINUX_6B.sh --install (Linux x86_64, glibc >= 2.38, Python 3, Bash; sin sudo). Destino ~/.local/opt/epbtc-rehearsal-6b, independiente de 6A. Puede reutilizar directorios de nodo de la misma identidad de ensayo, con los procesos detenidos. No inicia red ni servicios. Autoprueba nueva: bash EPBTC_NODO_PRIVADO_LINUX_6B.sh --self-test. Genera tres nodos desechables en loopback, tres directorios, intercambia contactos mediante sesiones híbridas y prueba una nueva ruta nativa Core si AF_UNIX está disponible. Devuelve JSON por terminal y EPBTC_RESULTADOS_6B_*.zip junto al instalador, sin claves ni datos del nodo; sin fondos.
 
Ejemplo del flujo (todos los directorios de nodo deben ser privados 0700; rutas locales y puertos de ejemplo, propios):
    EPB="$HOME/.local/opt/epbtc-rehearsal-6b/epbtc"
    N="$HOME/epb-demo"
    "$EPB" init "$N"
    "$EPB" discover card "$N/peer.key" 127.0.0.1:39656 "$N/self.json"
    "$EPB" discover init "$N/store.json" "$N/self.json"
    "$EPB" discover list "$N/store.json"

Cada participante elige un puerto de descubrimiento diferente si está en el mismo anfitrión. Intercambiar self.json de ambos pares a través de un canal de confianza y verificar la huella antes de operar. El primer contacto puede ser cualquier nodo participante; no hay una lista central obligatoria. Para dos equipos en LAN RFC1918, inicializar nodo con --private-lan y añadir --private-lan al final de cada comando discover, usando la dirección privada real del propio participante. No exponer puertos a Internet en esta versión.
UNO sirve un intercambio (escucha únicamente la dirección de su tarjeta, espera máximo 25 s):
    "$EPB" discover serve "$N/peer.key" "$N/self.json" "$N/store.json" "$N/peer-contact.json"
El otro sincroniza con la tarjeta del primero:
    "$EPB" discover sync "$N/peer.key" "$N/self.json" "$N/store.json" "$N/peer-contact.json"
Los dos conservan tarjetas recibidas válidas. Al consultar list se obtienen identificadores y endpoints de candidatos; se puede exportar la tarjeta original mediante discover export STORE ID OUT y obtener su pin público mediante discover pin STORE ID OUT. Seleccionar un contacto conocido explícitamente, intercambiar tarjetas con él, decidir puerto wire/roles dial y accept y usar peer-add conforme al manual de 6A. No se cambia el puente, se mantiene el máximo de 8 rutas por nodo y no se da acceso por descubrir una tarjeta. En el ensayo cada directorio admite máximo 32 contactos; no pretende escalar a producción con ese límite. Si caduca una tarjeta, emitir otra a un archivo nuevo y difundirla; los contactos antiguos no desplazan versiones más recientes. 
El instalador no contiene credenciales definitivas ni firmador de fixture. Código fuente, parches y scripts en checkpoint 32 (sources, epb-sidecar, distribution/phase6b); licencias incluidas. La preparación definitiva pública requiere identidad/génesis finales; este ensayo no habilita Internet, ni bootstrap público ni NAT traversal. CP25 sigue vigente.
