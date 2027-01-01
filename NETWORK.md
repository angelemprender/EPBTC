# Red y descubrimiento / Network and peer discovery

Cada participante genera su propia identidad y verifica los bloques localmente. CP53 implementa descubrimiento descentralizado por tarjetas de contacto firmadas, intercambio autenticado entre pares y admisión sin una lista central de autorizaciones. No depende de cuentas Cloudflare, de un directorio obligatorio, DNS semilla central ni de un nodo de los desarrolladores originales.

## Construir o expandir la red / Build or expand the network

Un participante que dispone de IPv4 pública alcanzable puede ofrecer un contacto inicial a otros participantes. Configurar únicamente el puerto TCP externo 39645 hacia el puente EPBTC (no hacia Core ni RPC), siguiendo la política de su propia red. Sustituir las direcciones de ejemplo por las reales:

```bash
epbtc open "$HOME/EPBTC_NODO" --public --listen IP_LOCAL:39645 --advertise IP_PUBLICA:39645
```

Compartir exclusivamente la tarjeta pública `open-contact-public.json` generada en el directorio del nodo. Su vigencia es de 24 horas; se renueva mientras se ejecuta el supervisor.

## Incorporarse / Join

```bash
epbtc open "$HOME/EPBTC_NODO" --public --seed /ruta/tarjeta-publica.json
```

Puede obtener el contacto de cualquier operador. El cliente admite hasta cuatro tarjetas iniciales, conserva hasta 32 contactos y valida identidad, firmas, caducidad, génesis, perfil y endpoint antes de admitir rutas aprendidas. En reinicios puede reutilizar la agenda de contactos existente.

El intercambio inicial requiere al menos un par alcanzable y una tarjeta vigente o una agenda utilizable. Si todos los contactos han caducado o son inaccesibles, conseguir uno nuevo. Las tarjetas son referencias de conectividad, no permisos ni votos de consenso. El modo abierto de CP53 utiliza IPv4, sin DHT general ni traversal NAT automático. Un operador detrás de NAT puede participar mediante conexiones salientes; quien anuncie un listener necesita que el puerto anunciado sea alcanzable.

## English

Each operator owns an independently generated peer identity. CP53 uses signed contact cards, authenticated peer exchange and direct identity verification before an automatically discovered route reaches Core. No creator's node, mandatory central directory or central authorization is required. Initial connection requires a reachable participant and a valid contact or usable cache; public cards expire after 24 hours. The current open transport uses IPv4 (no general DHT or automatic NAT traversal). A contact is a connectivity reference, not a consensus authority.

The encrypted public bridge uses external TCP 39645 when advertised; Core P2P (39644) and RPC remain internal to the node architecture. Never forward RPC to the public Internet. See [GETTING_STARTED.md](GETTING_STARTED.md) and [ARCHITECTURE.md](ARCHITECTURE.md).

