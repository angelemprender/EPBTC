# EPBTC — Windows AMD64 · CP51 R4

**Evolutionary Polymorphic Bitcoin · ANGEL EMPRENDER LTD**  
Fecha: 31 de diciembre de 2026.

## Resultados de laboratorio

Las pruebas de laboratorio realizadas arrojaron resultados satisfactorios.

| Verificación | Resultado observado |
| --- | --- |
| Windows 11 Enterprise LTSC (AMD64), máquina virtual KVM | Operativo |
| WSL 2 y Ubuntu 24.04 LTS, instancia dedicada a EPBTC | Operativos |
| Instalación reanudada con el asistente R4 | Completada |
| Inicio manual del nodo local | Estado READY observado |
| Apertura de la wallet gráfica mediante WSLg | Operativa |
| Creación de una billetera de prueba | Satisfactoria |
| Visualización del saldo inicial y actualización | 0 EPBTC, actualización correcta |
| Interfaz de la wallet | Suite indicada: Ed25519 + ML-DSA-87 |

La evidencia corresponde a la instalación progresiva en el entorno de laboratorio Windows, seguida de su finalización con R4 y las comprobaciones visuales de nodo y wallet. No se incluyen capturas con datos personales, credenciales ni información privada.

## Alcance

- Distribución Windows 11 AMD64 mediante WSL2 y WSLg.
- Los cinco scripts ejecutables son idénticos, byte por byte, a la versión R4 utilizada en el laboratorio; se actualizó únicamente la documentación y los manifiestos.
- El nodo usa el mismo paquete Linux AMD64 CP51; la wallet utiliza el paquete CP51.wallet2. El asistente fija sus hashes SHA-256 y verifica su instalación.
- El lanzamiento manual del nodo se limita al laboratorio local. La instalación no inicia minería ni activa la red pública.
- La minería en Windows y el ensayo integral de una instalación R4 desde un Windows sin WSL no se ejecutaron en este entorno. No se presentan como pruebas realizadas.
- La publicación de los archivos no equivale al lanzamiento de la red.

## English

The performed laboratory tests yielded satisfactory results. The Windows 11 Enterprise LTSC AMD64 virtual machine ran WSL2 and the dedicated Ubuntu 24.04 instance. The R4 setup completed the remaining installation steps; the local node reached READY; the graphical wallet opened, a test wallet was created and its zero balance was refreshed successfully.

The five executable scripts are byte-for-byte identical to the laboratory-tested R4 distribution. Only the documentation and manifests have been updated. Mining on Windows and a complete R4 setup from a clean Windows installation without WSL were not run in this environment. Publishing software does not activate the public network.

Official repository: https://github.com/angelemprender/EPBTC
