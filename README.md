# Evolutionary Polymorphic Bitcoin (EPBTC)
**ANGEL EMPRENDER LTD** — CP51 / release candidate · 31 December 2026

Repositorio del software EPBTC, una red independiente derivada de Bitcoin Core 32.1 con validación híbrida Ed25519 + ML-DSA-87 y componentes BPQA. **La publicación del código y de los instaladores no activa la red pública.** No se inicia minería automáticamente.

## Descargas / Downloads

Los paquetes Linux AMD64 oficiales corresponden a las versiones siguientes:

| Componente | Versión |
| --- | --- |
| Nodo, minero y explorador | `1.0.0~rc1+cp51` |
| Wallet gráfica | `1.0.0~rc1+cp51.wallet2` |

- [Instaladores e integridad](release/linux-amd64/)
- [Manual en español](release/linux-amd64/LEEME.md) · [English manual](release/linux-amd64/README_EN.md)
- Release propuesto: `v1.0.0-rc1-cp51` (prerelease de software, no activación de red).

Windows: se prevé utilizar estos mismos paquetes Linux mediante WSL2/WSLg. El asistente automático aún no forma parte de esta versión y su prueba funcional está pendiente.

## Código fuente / Source
- [Core C++](source/core/): árbol Bitcoin Core 32.1 con los parches acumulados del candidato y el encabezado generado desde el génesis público.
- [CP51 Rust y BPQA](source/CP51/fuentes/): fuentes correspondientes de los seis ejecutables Rust endurecidos; dependencias fijadas, parche CP50 y evidencia.
- [Runtime](source/runtime/): fuentes Python y lanzadores extraídos del paquete verificado.
- [Wallet final](source/wallet/): fuentes, empaquetador y pruebas de la wallet aprobada.
- [Identidad pública](genesis/): génesis, perfil y documentos públicos de roles; no incluye claves privadas.
- [Empaquetado](packaging/): generadores originales de paquetes y distribución.
- [Pruebas](tests/) y [desarrollo previo](history/): arneses, notebooks, informes y checkpoints públicos seleccionados.

[Construcción y alcance](BUILD.md) · [Licencias](LICENSES.md) · [Estado de publicación](RELEASE_STATUS.md)

## Integridad
Verificar todos los archivos de los instaladores desde el directorio de descarga:
```sh
sha256sum -c SHA256SUMS
```
Comprobar además las huellas de los instaladores publicadas en el commit etiquetado. Una suma SHA-256 es una comprobación de integridad, no una firma independiente de procedencia.

## Security and scope
This repository publishes software and laboratory evidence, not an active public network. The public-internet P2P test, the Windows WSL2/WSLg installer test and a recovered non-zero-balance spend remain outside the verified scope. The cryptographic primitives, integration tests and evidence do not imply a formal security certification or absolute quantum resistance. Do not expose RPC publicly or publish recovery files, credentials or private wallets.
