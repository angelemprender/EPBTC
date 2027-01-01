# Versiones y verificaciones / Releases and validation

## Distribución / Distribution

| Component | Release | Version |
| --- | --- | --- |
| Linux AMD64 node, miner, explorer | [CP53](https://github.com/angelemprender/EPBTC/releases/tag/v1.0.0-rc1-cp53) | `1.0.0~rc1+cp53` |
| Linux AMD64 graphical wallet | [CP53](https://github.com/angelemprender/EPBTC/releases/tag/v1.0.0-rc1-cp53) | `1.0.0~rc1+cp53.wallet2` |
| Windows 11 AMD64 assistant (WSL2/WSLg) | [R5](https://github.com/angelemprender/EPBTC/releases/tag/v1.0.0-rc1-cp53-windows-r5) | CP53 R5 |

CP51 y R4 se conservan como versiones históricas. Los identificadores de versión, el génesis, el perfil y los archivos originales no se modifican mediante cambios de documentación. / CP51 and R4 are preserved as historical releases; documentation updates do not change version identifiers, genesis, profile or artifacts.

## Evidencia técnica / Engineering evidence

Se utilizaron sistemas locales, máquinas virtuales, infraestructura y servicios computacionales de terceros (Google Colab y Cloudflare), con alcances distintos. Los resultados describen las operaciones efectivamente observadas; no constituyen patrocinio, certificación ni validación independiente por los proveedores.

| Verificación / Verification | Resultado y alcance / Result and scope |
| --- | --- |
| CP51 packaging, native probe, launcher integrity | PASS; exact package and identity verification |
| CP48 / CP49 / CP50 / CP51 | PASS in the recorded suites (17/17, 19/19, 18/18, 16/16); see [tests](tests/) and [source/CP51](source/CP51/) |
| Google Colab | C++/Rust IPC and multi-node/replay exercises in hosted compute environments; see the preserved notebooks and reports in [tests](tests/) and [history](history/) |
| CP44 Internet transport | Two authenticated node identities exchanged blocks through Cloudflare Access TCP; the endpoints ran on the same operator's host. Node B reached height 153. Distinct-host WAN topology is not inferred from this result. |
| Cloudflare directory exercise | Worker/KV health and contact registration verified, including HTTP 401 without authorization and HTTP 201 with authorized registration. CP53 does not depend on that service. |
| CP52 open admission and continuity | PASS, three independently generated local identities using real Core; B synchronized to height 153 from A, then C synchronized from B with A stopped and no prior authorization of C in B. |
| CP53 signed discovery | Three Rust discovery tests PASS; signatures, profile, expiry, identity checks and contact propagation exercised. |
| CP53 native integration | PASS; C learned and authenticated A from B, and real Core C connected by the learned route. Loopback, no mining or chain import in this check. |
| CP53 installed packages | Payload and hashes checked, packages installed on Mint; original Core and wallet payload retained. |
| Linux wallet | Functional checks and zero-balance recovery verified; a recovered non-zero-balance spend was not included. |
| Windows R4 | Completed resumed installation; local node READY and graphical wallet creation and balance update verified. [R4 evidence](release/windows-amd64/EVIDENCIA_LABORATORIO.md). |
| Windows R5 | Version gates, hashes, preserved launchers, script syntax and Node (open) logic checked. R4's Windows execution evidence is historical; R5 was not separately exercised on a Windows host in this update. |
| CP53 public WAN | Direct CP53 synchronization between separate Internet hosts and the availability of a live bootstrap peer are not established by the above evidence. See [NETWORK.md](NETWORK.md) for joining through any reachable participant. |
| Source reproducibility | Historical patch and identity checks preserved; no new full byte-for-byte Core rebuild assertion. |

The CP53 release contains its associated source/evidence assets. The [CP53 release](https://github.com/angelemprender/EPBTC/releases/tag/v1.0.0-rc1-cp53), [R5 release](https://github.com/angelemprender/EPBTC/releases/tag/v1.0.0-rc1-cp53-windows-r5), [history](history/), [tests](tests/) and [build provenance](BUILD.md) give the version-specific records.

## Alcance / Scope

La disponibilidad y sincronización en Internet se comprueban en tiempo real contra pares alcanzables. Esta página registra versiones y resultados de ingeniería, no presupone la cantidad de participantes conectados cuando se consulta. El software permite a los participantes construir, expandir o incorporarse a la red sin autorización central. Las denominaciones y campos históricos de los informes y del perfil se conservan sin modificar.

Network availability and synchronization are checked against reachable peers at run time. This page records software releases and engineering evidence, not a live participant count. The software allows participants to build, expand or join the network without central authorization. Original report and profile fields are preserved.

