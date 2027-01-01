# Arquitectura y criptografía / Architecture and cryptography

EPBTC integra el Core C++ derivado de Bitcoin Core 32.1 con componentes Rust/BPQA y herramientas Python. La validación de bloques y la gestión de la cadena son locales; el puente de red procesa autenticación híbrida y transporte cifrado. CP53 añade intercambio descentralizado de contactos firmados sin sustituir el Core ni las reglas económicas.

| Área / Area | Componentes / Components |
| --- | --- |
| Consenso y cadena / Consensus and chain | Core C++, proof of work SHA-256d |
| Salidas protegidas / Protected outputs | Ed25519 + ML-DSA-65; Ed25519 + SLH-DSA-SHAKE-128f; Ed25519 + ML-DSA-87, según suite |
| Identidad de pares / Peer identity | Ed25519 + ML-DSA-65 |
| Establecimiento de claves / Key establishment | X25519-based DHKEM + ML-KEM-768 |
| Derivación y cifrado / Derivation and encryption | HKDF-SHA256; ChaCha20-Poly1305 |
| Descubrimiento / Discovery | Signed contact cards, authenticated exchange, expiry and direct peer verification |
| Aplicaciones / Applications | Python launcher, wallet GUI and SDK, explorer; mining tools |

La protección híbrida se aplica a las operaciones y formas de salida protegidas por las suites del protocolo; las salidas convencionales no adquieren automáticamente esas propiedades. La prueba de trabajo mantiene SHA-256d. El RPC es local y no constituye una interfaz pública de red. Los detalles de los parámetros y suites están en el [perfil público](genesis/public/profile.json) y sus implementaciones en [source/core](source/core), [source/CP51/fuentes](source/CP51/fuentes) y el [kit CP53](https://github.com/angelemprender/EPBTC/releases/tag/v1.0.0-rc1-cp53).

Hybrid protection applies to the protected operations and output forms governed by the protocol suites; conventional outputs do not automatically acquire those properties. Proof of work remains SHA-256d. RPC is local. Consult the linked source and profile for the implemented behavior, and [RELEASE_STATUS.md](RELEASE_STATUS.md) for the evidence and scope of verification.

