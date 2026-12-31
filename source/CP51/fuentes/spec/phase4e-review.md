# EPBTC CP25 — Fase 4E: cierre y política de validación comunitaria

**Fecha:** 27 de diciembre de 2026. **Base:** CP24. **Estado:** 4E cerrada como entrega de desarrollo privado; eliminadas todas las revisiones formales obligatorias previas. Política de desarrollo y publicación, no regla de consenso ni orden de lanzamiento.

## 1. Decisión del creador

El desarrollo y el arranque de EPBTC no estarán condicionados a una auditoría externa, una revisión formal interna, una certificación de terceros ni una revisión previa por parte de la comunidad. La comunidad podrá estudiar el código abierto, instalar sus nodos, examinar el comportamiento de la red en funcionamiento, reportar problemas y contribuir mejoras. No existe un auditor obligatorio ni se exige esperar una opinión, informe o aprobación comunitaria antes del lanzamiento.

Se mantienen la compilación, las comprobaciones funcionales, la depuración y las pruebas necesarias para desarrollar y operar los componentes. Estas son labores de ingeniería, no revisiones formales que condicionan el proyecto. Las pruebas internas ya efectuadas se conservan como evidencia histórica; no se repiten por este cambio de política.

El dictamen y las diez puertas obligatorias de revisión del informe CP24 quedan sustituidos por esta decisión. Su historial permanece en evidence/phase4e/policy-cp25/cp24-report-historical.md. Cualquier auditoría o revisión por terceros que se produzca será voluntaria, no un requisito de avance, publicación o lanzamiento. La revisión comunitaria podrá hacerse **después de que la red esté funcionando**.

## 2. Evidencia ya obtenida

| Evidencia de desarrollo | Resultado histórico |
|---|---|
| CP21, 4B3B | 15 grupos de red y 4 de aislamiento; madurez, gasto de laboratorio, sucesión y reorganización. |
| CP22, 4C | 15 grupos de red, altura 2017; 4.126 casos diferenciales de aritmética de dificultad. |
| CP23, 4D Mint nativo | 12/12 grupos, 15/15 archivos de evidencia. |
| CP23, 4D Docker | 16/16 grupos, 44/44 archivos de evidencia; comunicación bidireccional, pérdida/reconexión y persistencia en dos contenedores del mismo anfitrión. |
| CP24, 4E | 19/19 conciliaciones documentales y aritméticas; 828 archivos del checkpoint verificados. |

No se suman pruebas solapadas como pruebas funcionales únicas. No existe certificación independiente de toda la red. CP25 no ejecuta nuevos ensayos ni altera el éxito histórico. Se conserva el propósito de facilitar la evolución de la criptografía y reducir el esfuerzo de investigación e integración de futuras migraciones, no garantizar resistencia cuántica absoluta. Cada empresa podrá valorar el impacto económico de la arquitectura según sus propias condiciones.

La reconstrucción anterior verificó 2.065 archivos de fuente y determinó que el overlay CP23 cambia solo src/init.cpp y src/net.cpp respecto de CP22. No constituye compilación binaria reproducible independiente. La distribución CP23 Mint original coincide con los 16 archivos distribuidos; Docker usó el mismo paquete verificado. El entorno de pruebas sigue siendo regtest privado sin valor y emplea claves de fixture. El hash de génesis candidato permanece 74cc7726aac783d2a00594651cea044b13d69b37171855ee0ffd37e19186e459.

## 3. Reglas acordadas, sin modificaciones

- Moneda EPBTC (Evolutionary Polymorphic Bitcoin), 100.000.000 Polym por EPBTC.
- 10.500 EPBTC de asignación inicial del rol 01 en altura 1, sujeta a madurez coinbase del perfil; compensación exacta de 0,05 EPBTC/bloque desde 1 hasta 210.000 inclusive.
- 01: 1 % del subsidio ordinario ajustado durante 262.800 alturas, equivalentes a cinco años teóricos. 02: 1 % durante 420.480 alturas, equivalentes a ocho años teóricos. El minero recibe 98 %, 99 % o 100 % según vigencia, redondeo de unidades y todas las comisiones.
- 01 y 02 son identificadores económicos, no nombres. Autoridad de designación separada no cobra, no modifica porcentajes/ventanas y no recupera asignaciones previas. El creador conserva la capacidad limitada de designar al custodio futuro conforme al protocolo.
- Emisión programada, suponiendo cobro íntegro: 20.999.949,9769 EPBTC; 01 total 128.594,75, 02 total 157.454,625 y minería 20.713.900,6019 (comisiones redistribuyen, no emiten). No implica precio o valoración.
- Proceso Core C++ y BPQA Rust separados. No se introduce FFI in-process ni servidor obligatorio. Hipervisor y KVM opcionales.

## 4. Modelo comunitario tras el arranque

1. Difusión del código fuente, reglas, herramientas de construcción, documentación y evidencia pertinente, acompañados de identificadores de versión, hashes, avisos y términos de licencia aplicables. No distribuir claves privadas ni información personal de laboratorios.
2. Operación de nodos independientes por participantes que decidan hacerlo. Ningún tercero tiene atribuciones de aprobación general sobre consenso.
3. Participación voluntaria: ejecutar pruebas propias, evaluar implementaciones, reportar errores y proponer mejoras, a través de canales públicos que el proyecto determine.
4. Correcciones e incrementos reproducibles, con historial de cambios y pruebas funcionales pertinentes. Las decisiones de protocolo siguen el mecanismo de adopción compatible; no autoridad unilateral del custodio.
5. La comunidad no tiene obligación de producir una auditoría ni de aprobar el lanzamiento. Tampoco una revisión pública equivale por sí sola a una garantía de seguridad.

## 5. Información técnica pendiente (no puertas de aprobación)

Se conservan como información de trabajo, sin exigir certificación ni informe de un revisor antes de continuar o lanzar: migración/retirada de suites y continuidad de salidas históricas; extinción efectiva del portador a las alturas ratificadas; prueba multi-equipo y bootstrap; trazabilidad de compilaciones y dependencias; custodia/recuperación; límites de recursos y rendimiento; identidad, génesis y parámetros de la red definitiva; licencias y denominación; medición comparativa de esfuerzo de ingeniería. Las observaciones se podrán abordar mediante desarrollo y contribuciones comunitarias. No se exige completar una auditoría, revisión interna o externa ni obtener aprobación de terceros sobre estas materias.

Se distingue el **hecho técnico** de que aún se está operando un prototipo regtest (con parámetros y claves de prueba) de una restricción formal de publicación. La versión operativa que se decida publicar tendrá que configurarse para su finalidad; CP25 no transforma automáticamente el prototipo en una mainnet, no define nuevas claves o parámetros y no modifica ni arranca una red. Toda acción de lanzamiento, anuncio o publicación efectiva se hará cuando el creador la instruya. No hay dictamen GO/NO-GO condicionado a revisión.

## 6. Alcance del presente control

Cambio exclusivamente documental de acuerdo con las instrucciones explícitas del creador. Código de C++/Rust, binarios, scripts de validación, economía, perfil candidato, génesis, evidencia histórica y dependencias se conservan. El script de conciliación CP24 sigue disponible como herramienta histórica voluntaria: sus textos de decisión corresponden al momento en que fue elaborado y no son condiciones vigentes de CP25.

**Conclusión:** fase 4E cerrada. Continúa el desarrollo y la preparación de la red sin auditorías ni revisiones formales previas obligatorias. Las evaluaciones de la comunidad serán voluntarias y posteriores a la puesta en funcionamiento. Esta decisión no afirma invulnerabilidad, certificación o seguridad económica garantizada.
