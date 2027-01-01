# Seguridad y autocustodia / Security and self-custody

La comunidad es responsable de velar por la seguridad de la red mediante verificación independiente, revisión abierta del código, comunicación responsable de vulnerabilidades y adopción voluntaria de mejoras. EPBTC no cuenta con una autoridad central sobre el consenso ni con una llave maestra para administrar fondos.

En autocustodia, cada usuario conserva sus propias claves privadas, contraseñas, frases de recuperación y copias de seguridad. No es necesario entregar esas credenciales al protocolo ni a otros participantes. No publicar `peer.key`, credenciales RPC, archivos privados de wallet, tokens o respaldos. Utilizar copias locales cifradas de recuperación. La participación no requiere compartir claves privadas.

- Verificar SHA-256 de los paquetes descargados y ejecutar `epbtc verify`. Una suma SHA-256 comprueba integridad de contenido, no equivale por sí sola a una firma independiente de procedencia.
- Mantener RPC y Core internos; exponer únicamente el puente de red cuando corresponda, según [NETWORK.md](NETWORK.md).
- Revisar las características de las suites en [ARCHITECTURE.md](ARCHITECTURE.md).
- Para fallos sensibles, usar un canal privado de comunicación con los mantenedores de la implementación afectada cuando esté disponible; evitar publicar credenciales, datos personales o un exploit activo antes de coordinar su resolución. Los errores no sensibles pueden discutirse en el registro de incidencias público. No se requiere identidad personal para contribuir.

## English

The community is responsible for network security through independent verification, open review, responsible disclosure and voluntary adoption. There is no central consensus authority or master key to administer other users' funds. Self-custody users control their credentials and backups; never disclose private keys, passwords, recovery phrases, RPC credentials, tokens or wallet backups. Keep RPC internal, verify release checksums, and report sensitive flaws privately to maintainers of the affected implementation where a private channel is available.

The release-specific verification evidence is documented in [RELEASE_STATUS.md](RELEASE_STATUS.md).

