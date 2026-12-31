# EPBTC / BPQA — CP50: endurecimiento de firmas

**Ámbito:** candidato de laboratorio. No es un instalador, actualización de red, ni lanzamiento público. Conservar el nodo, el génesis, las bases de datos y las billeteras existentes sin cambios. Los resultados corresponden a copias de las fuentes y a claves desechables creadas para este ensayo.

## Cambios
- ML-DSA-65 y ML-DSA-87: API de firma aleatorizada de la dependencia `ml-dsa` con `getrandom::SysRng` y contexto vacío original.
- SLH-DSA-SHAKE-128f: API de firma con randomizer de 16 bytes procedente del sistema; buffer propio protegido por Zeroizing; contexto vacío original.
- Si falla el suministro de entropía al firmar se devuelve error. No hay retorno automático al modo determinista.
- Verificación, codificación, generación de claves, ML-KEM, IPC, transporte y consenso no fueron editados. No se añadieron versiones de dependencias; se habilitaron características de paquetes ya fijados.
- El manifiesto original de la distribución BPQA no se modifica ni se presenta como manifiesto del código parcheado. El manifiesto de este paquete y las huellas antes/después documentan específicamente CP50.

## Evidencia
`EPBTC_CP50_RESULTADOS.json` incluye resultados, huellas y alcance. `evidence/` conserva compilaciones y resultados cruzados; los fixtures contienen exclusivamente mensajes sintéticos, claves públicas y firmas de claves desechables. El código de prueba está separado del parche del producto. El archivo SHA256SUMS permite verificar este paquete.

## Reproducción en una copia de laboratorio
Se parte de las fuentes exactas de CP48 (los ocho archivos base están identificados por SHA-256 en el informe) con las carpetas `epb-sidecar/` y `upstream/bpqa/`. No aplicar este procedimiento a una instalación activa ni a otros árboles de fuentes. Guardar una copia sin cambios como referencia y otra como candidato.

Desde la raíz de la copia candidata, con el parche separado de las fuentes:

```sh
patch -p1 --dry-run < /ruta/CP50.patch
patch -p1 < /ruta/CP50.patch
```

El ensayo utiliza Rust 1.100.1, dependencias previamente almacenadas en caché y resolución `--locked --offline`. Copiar el archivo `epb-cp50-compat.rs` al directorio `epb-sidecar/src/bin/` de cada copia de laboratorio y compilarlo dentro de su propio directorio epb-sidecar con `cargo build --offline --locked --release --bin epb-cp50-compat`. Mantener los ejecutables de referencia y candidato en directorios distintos. La orden `emit` genera un fixture público sintético; `verify ruta_fixture.json` verifica el fixture del otro ejecutable. En la copia candidata ejecutar los tres tests filtrados por `cp50_entropy_failure_returns_error` (dos en el paquete bpqa-modules-pqc y uno en el binario de laboratorio epb-cp50-compat). No es necesario repetir los 180 casos anteriores para clasificar este cambio puntual; los resultados anteriores no constituyen validación integral de una versión nueva.

## Alcance de la decisión
El modo hedged es un endurecimiento compatible con el formato de firmas estándar, no una corrección de una vulnerabilidad demostrada. El modo determinista anterior está permitido por los estándares. No se realizaron ensayos físicos de canales laterales ni medición/certificación de la calidad de la entropía; tampoco se garantiza la limpieza de todas las copias temporales internas de las dependencias o el sistema. La generación de claves y el encapsulamiento conservan sus rutas anteriores, incluida la incertidumbre revisada en CP49 sobre el estado temporal de sus RNG. La inyección de fallo en este ensayo se limita a la firma; no simula un fallo real del sistema operativo. Validar la integración completa y la persistencia de datos en una compilación candidata antes de desplegar.
