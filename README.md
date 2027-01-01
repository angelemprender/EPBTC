# Evolutionary Polymorphic Bitcoin (EPBTC)

**Independent peer-to-peer blockchain · Open source · No central authority**

[Español](#español) · [English](#english) · [Releases](https://github.com/angelemprender/EPBTC/releases) · [Documentation](#documentation--documentación)

## Español

EPBTC es un protocolo monetario digital independiente, descentralizado y de código abierto, derivado de Bitcoin Core 32.1. Combina prueba de trabajo SHA-256d, verificación independiente de bloques y transacciones, emisión programada y mecanismos criptográficos híbridos y poscuánticos para las operaciones protegidas del protocolo.

El software está preparado para participar en la construcción y expansión de la red pública EPBTC o incorporarse a la red existente mediante otros participantes alcanzables. Cada nodo verifica sus propias reglas de consenso. No requiere la autorización de una persona, empresa, institución ni servidor central.

La comunidad de participantes es la responsable de velar por la seguridad, continuidad, crecimiento y evolución de la red. Ningún participante tiene autoridad unilateral sobre los demás ni sobre las reglas de consenso. La participación de los desarrolladores originales se rige por las mismas reglas.

EPBTC no centraliza la custodia de fondos, contraseñas, claves privadas ni frases de recuperación. En autocustodia, cada usuario conserva el control de sus activos y credenciales; el protocolo no dispone de una llave maestra ni de una autoridad administrativa para transferir fondos de terceros.

Cualquier persona puede operar nodos, desarrollar integraciones, contribuir al código o crear servicios independientes: wallets, exploradores de bloques públicos o privados, pools de minería, sistemas de pago, SDK, herramientas de análisis y otras aplicaciones compatibles, conforme a las licencias del software. El desarrollo y la operación de estos servicios no requieren autorización central.

## English

EPBTC is an independent, decentralized, open-source digital monetary protocol derived from Bitcoin Core 32.1. It combines SHA-256d proof of work, independent block and transaction verification, scheduled issuance, and hybrid post-quantum cryptographic mechanisms for protected protocol operations.

The software is ready for participants to build and expand the public EPBTC network or join the existing network through reachable peers. Each node verifies the consensus rules independently. Participation requires no authorization from a person, company, institution or central server.

The community of participants is responsible for safeguarding the security, continuity, growth and evolution of the network. No participant has unilateral authority over others or the consensus rules. Original contributors participate under the same rules.

EPBTC does not centrally hold funds, passwords, private keys or recovery phrases. Self-custody users retain control of their assets and credentials; the protocol provides no master key or administrative authority to transfer other participants' funds.

Anyone may operate nodes, contribute to the code, develop integrations or create independent services, including wallets, public or private block explorers, mining pools, payment systems, SDKs, analytics and other compatible applications, subject to the applicable software licenses. Building or operating these services requires no central permission.

## Downloads / Descargas

| Platform / Plataforma | Components / Componentes | Release |
| --- | --- | --- |
| Linux AMD64 | Node, miner, explorer and graphical wallet / Nodo, minero, explorador y wallet gráfica | [CP53](https://github.com/angelemprender/EPBTC/releases/tag/v1.0.0-rc1-cp53) |
| Windows 11 AMD64 | Installation assistant with WSL2/WSLg / Asistente de instalación con WSL2/WSLg | [CP53 R5](https://github.com/angelemprender/EPBTC/releases/tag/v1.0.0-rc1-cp53-windows-r5) |

Download the release assets and follow [Getting started / Primeros pasos](GETTING_STARTED.md). Verify their published SHA-256 checksums before installation. The actual release identifiers and package versions are preserved.

## Protocol / Protocolo

| Parameter / Parámetro | Value / Valor |
| --- | --- |
| Nominal issuance ceiling / Límite nominal de emisión | 21,000,000 EPBTC |
| Smallest unit / Unidad mínima | 1 polym = 0.00000001 EPBTC |
| Consensus / Consenso | Proof of Work (SHA-256d) |
| Initial nominal block subsidy / Subsidio nominal inicial | 50 EPBTC |
| Target block interval / Intervalo objetivo | 600 seconds / segundos |
| Halving | 210,000 blocks / bloques |
| Difficulty adjustment / Ajuste de dificultad | 2,016 blocks / bloques |
| Coinbase maturity / Maduración | 100 blocks / bloques |

The complete issuance schedule, including initial and temporary distributions, rounding and reserve offset, is defined by the [public consensus profile](genesis/public/profile.json) and [consensus code](source/core/src/epb/coinbase_contract.hpp). See [Economics and consensus](CONSENSUS.md). / El calendario completo de emisión, incluidas sus distribuciones iniciales y temporales, redondeos y compensación de la asignación inicial, se encuentra en el perfil y el código de consenso públicos.

## Documentation / Documentación

- [Getting started / Primeros pasos](GETTING_STARTED.md)
- [Network and peer discovery / Red y descubrimiento](NETWORK.md)
- [Consensus and economics / Consenso y economía](CONSENSUS.md)
- [Cryptography and architecture / Criptografía y arquitectura](ARCHITECTURE.md)
- [Community governance and contributions / Gobernanza y contribuciones](CONTRIBUTING.md)
- [Security and self-custody / Seguridad y autocustodia](SECURITY.md)
- [Releases and validation / Versiones y verificaciones](RELEASE_STATUS.md)
- [Build and source provenance / Compilación y fuentes](BUILD.md)
- [License](LICENSE) · [Component licenses / Licencias de componentes](LICENSES.md)

The source tree in this branch preserves the CP51 base. CP53 adds the open peer discovery bridge and launcher; its corresponding source and build kit are published in the [CP53 release](https://github.com/angelemprender/EPBTC/releases/tag/v1.0.0-rc1-cp53). Historical artifacts and evidence remain available in [history/](history/) and [tests/](tests/). / Esta rama conserva la base CP51; las fuentes y el kit de compilación correspondientes a CP53 se publican en su release. El historial y las evidencias originales se conservan.

