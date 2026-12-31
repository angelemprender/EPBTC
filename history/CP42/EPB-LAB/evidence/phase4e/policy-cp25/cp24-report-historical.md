# EPBTC CP24 — Fase 4E: revisión de preparación y decisión de publicación

**Fecha:** 27 de diciembre de 2026. **Base:** CP23, red privada CP22/23. **Estado:** revisión interna/documental completada; auditoría independiente externa pendiente. **Decisión técnica:** GO para investigación privada sin valor; NO-GO para testnet pública y mainnet. No se solicitan claves, se crean fondos reales, se publica software en repositorios públicos ni se autoriza una red abierta.

## 1. Resumen ejecutivo

Evolutionary Polymorphic Bitcoin (EPBTC), con Polym = 10⁻⁸ EPBTC, combina un núcleo Bitcoin Core C++ derivado de la versión fijada 32.1 y BPQA/Rust mediante límites de proceso y mensajes explícitos. El objetivo verificable es facilitar la evolución criptográfica y reducir el esfuerzo, el tiempo y el impacto de futuras migraciones; su costo de ingeniería dependerá de evaluación externa. La arquitectura no promete invulnerabilidad cuántica, anonimato, resistencia al compromiso del host ni seguridad económica heredada de Bitcoin.

Se incorporaron los resultados nativos del usuario: Mint (12/12 grupos, 15 archivos verificados) y Docker (16/16, 44 archivos). No se suman como 28 pruebas funcionales únicas porque sus escenarios se solapan. El nuevo análisis documental/aritmético tiene 19/19 controles aprobados, incluido cotejo con el ZIP original Mint y verificación de fuente reconstruida. No es auditoría externa; la misma asistencia que desarrolló el prototipo efectuó la revisión. No se mide rendimiento, escalabilidad, seguridad adversarial de producción o ahorro monetario.

Se conservan código, binarios, reglas económicas, génesis y dependencias de CP23. Este incremento agrega exclusivamente documentación, evidencia y herramientas de revisión que no ejecutan nodos.

## 2. Evidencia y trazabilidad

| Elemento | Resultado y alcance |
|---|---|
| CP23 | ZIP SHA-256 c9319c8959d983e426f74cb9e6d0ee0d56f670641fe51cb478a13e342ec5c5dc; 813 archivos del manifiesto histórico correctos. |
| Fuentes | Tar Bitcoin y ZIP BPQA cotejados con hashes fijados. Reconstrucción limpia por aplicación de parches sin tolerancia (fuzz 0): 2.065 archivos bajo src; CP22 → CP23 solo cambia src/init.cpp y src/net.cpp. No es compilación independiente ni demuestra correspondencia bit a bit de binarios recompilados. |
| Binarios | Manifiestos CP21/CP22 y CP23 aprobados. Los 16 archivos del ZIP Mint original coinciden con distribución CP23. SHA-256 original 91ec0528b03bd9d0526c2a73c9e5b6372588c43f4ee7c99db133fb924a616f4d. |
| Dependencias Rust | 75 entradas en Cargo.lock; 71 de registro con checksums, 4 locales. Inventario, no SBOM completo ni análisis de vulnerabilidades. |
| CP21 (4B3B) | 15 grupos de red + 4 aislamiento; madurez, gasto real de prueba, rotación, reorg y recuperación; altura 106. |
| CP22 (4C) | 15 grupos de red, altura 2017; 4.126 casos diferenciales de aritmética de dificultad. No se reejecutan ni cuentan dos veces. |
| CP23 (4D) Mint | 12/12 grupos nativos con tres nodos y UNIX, dos enlaces, caída del intermedio, sincronía y persistencia. 15/15 archivos. |
| CP23 (4D) Docker | 16/16 grupos con dos contenedores, red interna, sin puertos publicados; identidades distintas, UNIX 0600, autenticación BPQA, ida/vuelta, reconexión y persistencia. 44/44 archivos. |
| CP24 | 19 controles de conciliación y aritmética independientes del evaluador anterior (no independencia organizativa). Ninguna nueva prueba de red; no se repiten las equivalentes. |

Génesis candidato de prueba (no definitivo): 74cc7726aac783d2a00594651cea044b13d69b37171855ee0ffd37e19186e459. Hash canónico del perfil: 9b39a945fa5660bf5b56484a70ea223f1f53f0df1ced865c1409fee273382392. Reconstrucción del encabezado SHA256d y comparación con objetivo compacto confirmadas. El perfil CP22 congelado contiene una descripción histórica de la frontera de red; su endurecimiento CP23 se registra en despliegue sin reescribir perfil ni génesis.

Docker regtest: alturas 3, 5 y 7 con UTXO idéntico. Tras reinicio ambos nodos alcanzaron altura 7, hash 7b7d70a09084c6dd03f8ee4eb8c4486a756bbe13521f39da48dbbaeee5b7dccb, UTXO 697de5f695b3043e7a8b8708ed62ae30084f62c2fb5500413c67ccb07b34c988. Los registros muestran conexiones rechazadas durante parada/reinicio y autenticación posterior; no hubo error de cierre o sincronización. Los contenedores comparten un anfitrión; no sustituyen la prueba entre equipos físicos.

## 3. Economía y gobernanza

La opción B ratificada se conserva íntegra. 01 es rol personal, 02 rol institucional; identificadores, no nombres ni figuras jurídicas inscritos en consenso. Dos roles de cobro no significan dos claves: existe credencial separada de designación, que no recibe recompensa. Los scripts y claves de prueba son descartables.

| Regla | Valor exacto |
|---|---|
| Unidad | 100.000.000 Polym = 1 EPBTC. |
| Asignación inicial 01 | 10.500 EPBTC en altura 1, coinbase con madurez según perfil (100 bloques); no saldo gastable inmediato en génesis. |
| Compensación de emisión anticipada | 0,05 EPBTC/bloque, alturas 1–210.000 inclusive; total 10.500 EPBTC. |
| 01 periódico | 1 % del subsidio ordinario ajustado, alturas 1–262.800 inclusive. |
| 02 periódico | 1 % del subsidio ordinario ajustado, alturas 1–420.480 inclusive. |
| Minero | 98 % del subsidio ordinario ajustado durante coexistencia, 99 % tras extinguir 01, 100 % tras extinguir 02, sujeto a redondeo entero; todas las comisiones. |
| Sucesión 02 | Designación autorizada cambia exclusivamente asignaciones futuras desde h+1. Última inclusión de designación h420479, último pago h420480. No se recuperan UTXOs entregados ni se prolongan ventanas por esa autoridad. |
| Plazos | 5 y 8 años teóricos a 600 s/bloque (365 días/año); no fechas de calendario garantizadas. |

Recalculo por intervalos constantes (12 fronteras más suma completa), sin importar el evaluador original:

| Emisión programada suponiendo cobro íntegro | EPBTC |
|---|---:|
| Nominal gastable, excluida recompensa de génesis y con redondeo de halving | 20.999.949,9769 |
| 01: inicial | 10.500 |
| 01: periódica | 118.094,75 |
| 01: total | 128.594,75 |
| 02: total | 157.454,625 |
| Minería: subsidios (sin comisiones) | 20.713.900,6019 |
| Suma asignada | 20.999.949,9769 |

Comisiones son redistribución, no emisión adicional. Son máximos programados, no saldo real, valoración, garantía de precio o financiación. El creador puede designar una figura institucional futura conforme a las reglas; uso de recursos y transferencia jurídica del control institucional quedan fuera del consenso. Las constantes de esta versión no son modificables unilateralmente por credencial de designación; una comunidad puede adoptar un fork distinto. No prometer inmutabilidad absoluta ante cambio coordinado de software.

## 4. Revisión criptográfica y de arquitectura

- Transporte: X25519 híbrido con ML-KEM-768 para establecimiento de sesión, autenticación Ed25519 + ML-DSA-65, ChaCha20-Poly1305 y HKDF-SHA256. Los enlaces privados probados fijan claves públicas antes de permitir flujo de Core. El túnel protege tránsito entre extremos cooperantes, no convierte la cadena pública en datos secretos.
- Autorización: Ed25519 + ML-DSA-65, Ed25519 + SLH-DSA-SHAKE-128f y Ed25519 + ML-DSA-87. Las obligaciones de autorización y sucesión deben comprobarse en consenso; el transporte no las sustituye ni valida por sí mismo cada salida histórica, script o mecanismo de firma Bitcoin. Hace falta revisión exhaustiva de cobertura, continuidad y dominio de firma. Verificación obligatoria de salidas de laboratorio y migración fue ensayada en CP09–CP16 y CP21/22, no garantiza toda futura clase de salida.
- BPQA/Core independientes por proceso; un verificador ausente puede detener el nodo (se comprobó recuperación CP21). No usar fallo local como decisión divergente de consenso. Auditar determinismo, límites de tamaño/CPU, interacción con mempool, validación, reorg y recuperación.
- Tres suites autorizables en candidato CP22 desde altura 1, sin retiro automático. Falta política final de sustitución/continuidad para red pública. Negociación de transporte no puede decidir unilateralmente las reglas de gasto.
- NIST estandariza ML-KEM, ML-DSA, SLH-DSA, no certifica BPQA o EPBTC. Revisar versiones, vectores oficiales y erratas aplicables; examen externo de integración híbrida, generación y conservación de claves, separación de dominios, errores, disponibilidad y bibliotecas.
- Árbol de compromisos del observador es evidencia de su ventana registrada; no reemplaza Merkle de Bitcoin, no prueba UTXO global ni certifica siete capas universales.
- PoW SHA256d y dificultad baja de regtest no dan seguridad económica de una red pública. Un fork comparte código, no hashrate, participantes, liquidez o incentivos.

## 5. Registro de puertas de aceptación

Los estados pendientes distinguen carencia de evidencia de fallo de seguridad demostrado. No publicar con fondos ni considerar la arquitectura certificada mientras estén abiertos. Priorización por dependencia de publicación, no puntuación CVSS.

| ID | Área / evidencia faltante | Puerta verificable | Estado |
|---|---|---|---|
| E01 | Criptografía e integración híbrida, erratas, vectores de proveedores. | Informe externo independiente con alcance/versiones/hashes y correcciones revalidadas. | Bloqueante |
| E02 | Consenso: determinismo, coexistencia y retiro de suites; continuidad de salidas y firma histórica. | Especificación acordada, vectores y pruebas de transición, clases de salida permitidas, ausencia de divergencias revisada. | Bloqueante |
| E03 | Extinción efectiva del portador y sucesión h420479/420480/420481. Aritmética y prototipo comprobados, no cadena real a esa frontera. | Integración de ventana exacta y reorg de frontera sin valor, sin cambiar constantes de publicación. | Bloqueante |
| E04 | Red multi-equipo: loopback, Mint y Docker en mismo anfitrión. Bootstrap manual, límite de 8 rutas. | Prueba privada entre equipos físicos, participantes independientes, configuración y descubrimiento sin servidor obligatorio. | Bloqueante testnet pública |
| E05 | Distribución: trazabilidad, no build independiente limpio reproducible completo; dependencias/SBOM/avisos. | Dos compilaciones independientes con receta versionada y divergencias explicadas, inventario de dependencias y licencias. | Bloqueante |
| E06 | Custodia y recuperación, claves/fixtures públicos de prueba, separación de autoridad y entidad jurídica. | Procedimiento local de generación, rotación, respaldo y recuperación ensayado con identidades de prueba. | Bloqueante |
| E07 | Presupuesto de recursos y operación: sin métricas representativas ni disponibilidad de verificadores bajo carga. | Medir validación, CPU/RAM, tamaño/ancho de banda, sincronía y fallos, con criterios predefinidos. | Bloqueante apertura |
| E08 | Seguridad económica: política de emisión ratificada, dificultad e incentivos públicos no ratificados. | Evaluación independiente de participación/minería y reorganización; parámetros e identidad definitiva autorizados aparte. | Bloqueante mainnet |
| E09 | MIT de Bitcoin, GPL-3.0-only sidecar/BPQA; titularidad y distribución pública no revisadas por tercero. | Revisión de grafo de licencias, entrega de fuente correspondiente bajo términos aplicables, avisos, titularidad, denominación y marca. | Bloqueante publicación |
| E10 | Comunicación y agilidad: no hay ahorro monetario probado; riesgo de prometer invulnerabilidad. | Material que distinga pruebas/hipótesis/límites, medición del esfuerzo evitado antes de afirmaciones cuantificadas. | Bloqueante afirmaciones comerciales cuantificadas |

### Condiciones para revisión independiente

Entregar CP24, hashes, evidencia original, fuentes, parches, perfil candidato, dependencias y resultados; nunca semillas o claves privadas. Solicitar informe trazable con fecha, experiencia, independencia/conflictos, versiones revisadas, método y alcance, resultados reproducibles, severidad, impacto, recomendaciones, estado de correcciones y revalidación. Toda corrección de código exige checkpoint nuevo y regresión proporcional al cambio. Ausencia de hallazgos en una inspección no demuestra seguridad.

## 6. Evaluación de eficiencia de migración (sin atribuir ahorros monetarios)

Comparar dos rutas sobre la misma versión, requisitos, variantes y equipo: integración tradicional y cambio de módulo mediante fronteras BPQA. Registrar horas de ingeniería para investigar y seleccionar primitive, adaptación, compatibilidad, cambios al núcleo, revisión, ensayos y despliegue; archivos/interfaces modificados; regresiones, continuidad de estado/servicio y soporte. Medir tiempo de ingeniería y operativo por separado, registrar incertidumbre y comprobar requisitos de seguridad comparables. Cada empresa aplicará costos y riesgos de su contexto; no inferir ahorro en dólares de benchmarks de latencia.

## 7. Licencias, distribución e identidad

Textos MIT y GPL de entrega presentes; licencia declarada del sidecar GPL-3.0-only. Paquete fuente conserva fuentes fijadas, parches, Rust y contratos; no es prueba de cumplimiento de todas las obligaciones de distribución. Revisar código fuente correspondiente de binarios cubiertos por GPL, build y dependencias pertinentes, según términos aplicables; separación de procesos no permite presumir conclusión jurídica sobre obras combinadas. Denominación EPBTC, eventual asociación o confusión con Bitcoin, titularidad y condiciones jurídicas de entidades requieren asesoría competente en jurisdicciones de publicación. No se decide marca registrada ni cumplimiento regulatorio en CP24. No necesita figurar el custodio por nombre en consenso.

## 8. Decisión y siguientes entregas

- **GO:** conservar y compartir privadamente el paquete técnico CP24 con revisores identificados, seguir regtest sin valor y añadir pruebas dirigidas E01–E10.
- **NO-GO testnet pública:** faltan preparación operativa, auditoría independiente, build reproducible y decisiones de alcance. Apertura de una red de valor nulo requiere autorización separada.
- **NO-GO mainnet:** además faltan génesis y parámetros definitivos, seguridad de red, custodia local, decisión de lanzamiento y revisión jurídica. Nunca lanzar automáticamente.

Se considera finalizada la **revisión interna 4E**. La puerta original de 4E (auditoría/evidencia independiente) no se declara cumplida. Fase 4 lista para validación externa dirigida, no lista para mainnet o publicación general. No repetir 4D salvo cambios de versión, plataforma o escenario material.

Reproducción: Python 3.11+, ejecutar scripts/review-phase4e.py con --output /ruta/nueva.json y opcional --mint-package /ruta/EPBTC_MINT_4D.zip. Para reconstrucción de fuentes, bash scripts/reconstruct-phase4e-source.sh /ruta/absoluta/nueva. Se incorporaron los ZIP originales de Mint y Docker en evidence/phase4e/inputs/. Se conserva el script histórico Docker sin payload; el autónomo exacto está guardado aparte con SHA-256 a2970fc504c5f97508141423a65d7182315cc5455639a1d45b8fa14135f7a582. La conciliación original utilizó el ZIP Mint preservado. No se ejecutan nodos ni binarios distribuidos en esta fase.

### Referencias externas para el revisor (consultadas el 27-12-2026)

- NIST FIPS 203 (ML-KEM), https://csrc.nist.gov/pubs/fips/203/final — estándares y nota de errata.
- NIST FIPS 204 (ML-DSA), https://csrc.nist.gov/pubs/fips/204/final — estándares y nota de erratas.
- NIST FIPS 205 (SLH-DSA), https://csrc.nist.gov/pubs/fips/205/final.
- NIST CSWP 39upd1, Considerations for Achieving Crypto Agility, https://doi.org/10.6028/NIST.CSWP.39-upd1 — criterios de agilidad y continuidad.
- Texto GPLv3 incorporado en proyecto y referencia https://www.gnu.org/licenses/gpl-3.0.html — especialmente condiciones de distribución de código objeto, sección 6; no sustituye análisis jurídico.
