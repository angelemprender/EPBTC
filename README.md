# Evolutionary Polymorphic Bitcoin (EPBTC)
**ANGEL EMPRENDER LTD** — CP51 · software EPBTC · 31 December 2026

Repositorio del software EPBTC, una red independiente derivada de Bitcoin Core 32.1 con validación híbrida Ed25519 + ML-DSA-87 y componentes BPQA. **La publicación del código y de los instaladores no activa la red pública.** No se inicia minería automáticamente.

## Descargas / Downloads

Los paquetes Linux AMD64 oficiales corresponden a las versiones siguientes:

| Componente | Versión |
| --- | --- |
| Nodo, minero y explorador | `1.0.0~rc1+cp51` |
| Wallet gráfica | `1.0.0~rc1+cp51.wallet2` |

- [Instaladores e integridad](release/linux-amd64/)
- [Manual en español](release/linux-amd64/LEEME.md) · [English manual](release/linux-amd64/README_EN.md)
- Etiqueta de los paquetes Linux: `v1.0.0-rc1-cp51` (publicación de software, sin activación de red).

**Windows 11 AMD64:** [descargar EPBTC Windows R4](release/windows-amd64/EPBTC_WINDOWS_AMD64_R4.zip) · [manual, código fuente e integridad](release/windows-amd64/). Las pruebas de laboratorio realizadas arrojaron resultados satisfactorios: instalación reanudada con R4, nodo local en estado READY, wallet gráfica, creación de billetera y actualización de saldo. La instalación utiliza WSL2/WSLg y los mismos paquetes Linux verificados.

## Código fuente / Source
- [Core C++](source/core/): árbol Bitcoin Core 32.1 con los parches acumulados de CP51 y el encabezado generado desde el génesis público.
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
This repository publishes software and laboratory evidence, not an active public network. The performed Windows laboratory tests yielded satisfactory results. See [Windows evidence](release/windows-amd64/EVIDENCIA_LABORATORIO.md) for the exact scope. Public-internet connectivity and synchronization can be evaluated when the public network is activated; a recovered non-zero-balance spend is outside the tested scope. The cryptographic primitives, integration tests and evidence do not imply a formal security certification or absolute quantum resistance. Do not expose RPC publicly or publish recovery files, credentials or private wallets.
