# CP38 — incremento 7D, 27-12-2026
Se entrega el laboratorio de medición criptográfica y evolución de suites, sin
cambiar el proyecto de red previo. La aceptación queda diferida a la instalación
completa de Mint, a petición del creador. Especificación del ensayo: 
distribution/phase7d/QUANTUM_EVALUATION.md y quantum-assessment-template.json.
 
Nuevo ejecutable de evaluación: mismo workspace y dependencias congeladas,
SignatureProvider y KemProvider reales de BPQA y adaptador ML-DSA-87 de EPBTC.
Compilación de release offline con Cargo --locked, feature epb5-rehearsal.
No se añadieron dependencias ni se modificó el lock. Las firmas y KEM usan material
efímero; no se solicita ninguna clave del creador ni del custodio. El código de
red no importa el ejecutable. El arnés independiente de liboqs es opcional
(si está instalado), y no se descarga ni ejecuta en la instalación por defecto.

Nuevo arnés local: 8 controles previstos de migración y continuidad de RPC; además
benchmark del proveedor. No equivale a un cambio de consenso arbitrario. No se
repite la evidencia de activación por altura del histórico 3B6. El instalador
conserva los modos 7C/GUI y ofrece crypto-only para ejecución estrictamente offline.
Conocer la arquitectura técnica puede facilitar evaluación económica por terceros;
no se ha estimado reducción de costes empresariales. Los horizontes diciembre
2031 y diciembre 2036 permanecen indeterminados; ningún benchmark mide una fecha
de rotura cuántica. Se documentan herramientas y fuentes para estimación futura
sin presentar simulaciones de juguete como evidencia de resistencia.

Validación de construcción registrada en evidence/phase7d, no ejecución de
aceptación ni pruebas externas. Docker multinodo y dos equipos por Internet
continúan pendientes; CP37 requiere un perfil explícito para dial privado
RFC1918 en Docker. CP37 permanece recuperable y el consenso/SDK/wallet/moneda
no se modifican. Siguiente: 7E (preparación final de la entrega y génesis del
creador tras las comprobaciones, no minado ni lanzamiento por el asistente).
