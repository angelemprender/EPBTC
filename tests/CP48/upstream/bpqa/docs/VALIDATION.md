# Validación de BPQA 0.2.0

Fecha de entrega: 14 de diciembre de 2026 (America/Caracas).
Estado: implementación de referencia funcional y experimental.

## Resultados

| Comprobación | Resultado |
|---|---|
| Formato Rust, cargo fmt --check | Correcto |
| Clippy, workspace y todos los targets, -D warnings | Correcto, sin advertencias |
| Pruebas Rust | **36 aprobadas, 0 fallidas** |
| Compilación optimizada del workspace | Correcta |
| Aplicación de documentos | Ejecutada; exige ambas firmas |
| Aplicación de actualizaciones | Ejecutada; verifica el perfil dual |
| Demostrador de migración y sustitución | Todos los controles correctos |
| Interoperabilidad independiente | **10 comprobaciones aprobadas** |
| Esquemas JSON | 17 documentos aprobados contra 4 esquemas |

Las 36 pruebas Rust se distribuyen en 29 de conformidad del armazón, 3 de contratos,
3 del ejecutable y 1 vector de respuesta conocida RFC 8032. Las comprobaciones negativas
verifican que las entradas alteradas o no autorizadas se rechacen.

## Interoperabilidad comprobada

- Firma Rust Ed25519 verificada por una implementación Python independiente.
- Firma Python Ed25519 verificada por el ejecutable Rust.
- Rechazo por Rust de un mensaje alterado firmado por Python.
- Cinco verificaciones con OpenSSL de componentes emitidos por Rust: Ed25519 clásico,
  Ed25519 y ML-DSA del perfil dual, ML-DSA individual y SLH-DSA.
- Firmas ML-DSA y SLH-DSA generadas por OpenSSL y verificadas por Rust.

Python reconstruye de forma independiente las huellas y la transcripción de firma.
OpenSSL comprueba las primitivas criptográficas; no implementa todo BPQA. Los KEM se
comprobaron entre instancias independientes del armazón Rust, con importación explícita
de claves, serialización de los sobres y comparación de secretos. No se afirma una
comprobación cruzada de KEM con OpenSSL en esta entrega.

## Transición y extensión

El demostrador ejecutó sucesivamente los perfiles clásico, dual obligatorio y postcuántico.
Verificó las firmas anteriores después de cambiar la política, utilizó SLH-DSA como tercer
algoritmo y conservó la verificación después de cambiar el proveedor local de Ed25519.
Una política estricta posterior rechazó el perfil clásico.

El ensayo de extensión incorpora SLH-DSA después de crear el motor y vuelve a utilizar
las mismas llamadas sign/verify. El cambio de proveedor del demostrador usa dos instancias
de Ed25519-Dalek con identificadores distintos; la independencia criptográfica se comprueba
por separado mediante Python/OpenSSL.

Los estados solo lectura impiden operaciones nuevas y permiten procesar información
anterior. Deshabilitar un algoritmo rechaza también sus resultados históricos.

## Entorno

- platform: Linux x86_64
- rustc: rustc 1.100.1 (20ddd0171 2026-11-25)
- cargo: cargo 1.100.1 (3acc79c0c 2026-11-05)
- openssl: OpenSSL 3.5.10 1 Dec 2026 (Library: OpenSSL 3.5.10 1 Dec 2026)
- python: 3.12.16
- cryptography: 50.0.0

El demostrador optimizado terminó en 46 ms en una ejecución local.
Es una medición puntual del flujo completo, no un benchmark estable ni una predicción
para otros equipos. El demostrador sin optimización tomó aproximadamente 18,5 segundos,
dominados por SLH-DSA en ese perfil de compilación.

## Evidencias incluidas

Los registros finales de compilación y pruebas están en docs/validation/.
Los mensajes, sobres, claves públicas y resultados públicos del demostrador están en
tests/fixtures/demo/. No se incluyen claves privadas ni secretos compartidos.
El vector reproducible Ed25519 está en tests/vectors/ed25519-v1.json; su semilla es pública.

## Límites de la conclusión

Estas comprobaciones prueban funcionamiento e interoperabilidad en los casos incluidos.
No son una auditoría externa, una prueba formal de la composición dual, una certificación
FIPS ni una evaluación de la aplicación final que integre el armazón. La custodia productiva
de claves, la autenticación de políticas y las integraciones específicas se describen en
SECURITY.md y spec/BPQA-1.md.
