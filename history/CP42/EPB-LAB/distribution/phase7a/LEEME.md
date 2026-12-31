# CP34 — 7A: nodo y explorador de ensayo
NO mainnet, NO valor. Mismo génesis y consenso de ensayo CP28, mismos binarios Core. Dos nuevos procesos Rust; no servidor central, semilla fija, DNS, conexión automática a tarjetas o autoridad del creador. IPv4 pública numérica explícita, no wildcard. Por defecto loopback; --public-rehearsal habilita direcciones públicas válidas (y bind privado local para NAT). No se abre Internet automáticamente. No usar red pública hasta configurar y probar con equipos propios, cortafuegos y puertos acordados; no tocar redes de terceros. No hay IPv6, descubrimiento de NAT, UPnP ni bootstrap sin ningún contacto inicial. El puerto NAT debe conservarse. Cada par Core requiere pin mutuo voluntario, alias local y puerto de transporte dedicado, máximo 8; la tarjeta de descubrimiento anuncia únicamente el puerto de descubrimiento. La sesión abierta de descubrimiento es voluntaria (una sesión por invocación) y el servidor no necesita conocer antes a la identidad del cliente; la tarjeta firmada y la sesión híbrida autentican posesión, no reputación, identidad humana ni resistencia a Sybil. El primer contacto puede ser cualquier participante; no se necesita permiso del creador/custodio. Se limita a 32 tarjetas y permite intercambio sin intermediario.

Autoprueba:
    bash EPBTC_PRUEBA_MINT_7A.sh --self-test
Instalación opcional (separada de CP33, no inicia procesos):
    bash EPBTC_PRUEBA_MINT_7A.sh --install
    EPB="$HOME/.local/opt/epbtc-rehearsal-7a/epbtc"
    "$EPB" init "$HOME/epb7a" --public-rehearsal
La configuración CP34 es distinta de CP33; usar directorio nuevo, no migrar datos reales. No usar mine para fondos reales: usa destino sintético y 7B debe implementar wallet y dirección de recompensa adecuada.
Descubrimiento local:
    N="$HOME/epb7a"
    "$EPB" discover card "$N/peer.key" 127.0.0.1:39656 "$N/self.json" --public-rehearsal
    "$EPB" discover init "$N/store.json" "$N/self.json" --public-rehearsal
Servidor (un intercambio; puede aceptar identidad antes desconocida):
    "$EPB" discover serve-open "$N/peer.key" "$N/self.json" "$N/store.json" 127.0.0.1:39656 --public-rehearsal
Cliente (obtener tarjeta firmada del servidor de cualquier contacto):
    "$EPB" discover sync-open "$N/peer.key" "$N/self.json" "$N/store.json" "$N/server.json" --public-rehearsal
Para dos equipos propios con IP pública, anunciar su endpoint público real, escuchar en su dirección propia (pública o RFC1918 si NAT con port-forward explícito). El cliente que no acepta conexiones puede emitir tarjeta de loopback solo para ensayo; no se anuncia como reachable público. No se contacta automáticamente una tarjeta. Verificar identidad, exportar pin usando discover pin STORE ID OUT, y configurar peer-add como en 6B: rol dial con endpoint del receptor, accept con bind local y pin opuesto. Un puerto wire distinto por receptor/par. Core continúa solo por socket UNIX; RPC solo loopback, no se exponen credenciales.
Explorador local independiente:
    "$EPB" explorer sync --node "$N" --db "$HOME/epb7a-index.sqlite"
    "$EPB" explorer serve --db "$HOME/epb7a-index.sqlite" --port 8788
Abrir http://127.0.0.1:8788. Ejecutar sync por lotes (máx 1000) regularmente mientras el nodo funciona. Indexa bloques confirmados de la cadena activa, txid, salidas, gastos y direcciones emitidas por Core; no incluye mempool ni balance gastable/madurez, presenta saldo UTXO en snapshot, no exactitud en tiempo real. Reorganización conciliada y consultas con transacción de lectura. RPC fijo de solo lectura local; HTTP no ejecuta RPC ni escribe DB. Para publicar externamente, operador debe configurar proxy web separado con límites/HTTPS; no se abre servicio público por defecto. El explorador no es fuente de consenso, cualquier operador crea su índice. Límites de resultados informados. La prueba sintética no es prueba de Core; el caso nativo real requiere socket UNIX (Mint). La comunicación pública multinodo real y las pruebas con wallet se reservan a 7C. 
