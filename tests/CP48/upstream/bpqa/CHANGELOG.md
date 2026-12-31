# Historial

## 0.2.0 — 14 de diciembre de 2026

- Primera especificación experimental BPQA/1 y formatos independientes del lenguaje.
- Nuevos contratos separados para firmas y KEM; eliminación de operaciones simuladas.
- Proveedores reales Ed25519, ML-DSA-65, SLH-DSA-SHAKE-128f, DHKEM y ML-KEM-768.
- Política JSON determinista con perfiles completos, estados y recarga validada.
- Sobres separados versionados y transcripción binaria común.
- Huellas de clave vinculadas a algoritmo y material público; confianza explícita.
- Conservación de perfiles antiguos, rotación y revocación de claves.
- Nuevos demostradores, verificaciones independientes y pruebas de conformidad.
- Código nuevo y modificado bajo GPL-3.0-only, conservando los avisos Apache-2.0 de la base.

Cambio incompatible con 0.1.0: no se aceptan las firmas ni las encapsulaciones simuladas
de aquella versión. Las antiguas operaciones hash y derive no se anuncian como capacidades
de algoritmos de firma.

## 0.1.0 — Base recibida

Workspace y boceto de enrutamiento. Los métodos predeterminados producían hashes de
referencia, no implementaciones de RSA, ECDSA, ML-DSA o KEM. No se mantienen como opción
de ejecución en esta entrega.
