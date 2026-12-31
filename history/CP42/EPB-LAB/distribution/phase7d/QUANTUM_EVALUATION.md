# 7D — Protocolo de evaluación y evidencia
Objetivo: medir directamente primitivas reales, distinguir compatibilidad de resistencia,
y mostrar el alcance técnico del cambio criptográfico sin atribuirle un ahorro económico
ni una fecha de rotura. Ningún resultado de este documento está rellenado por anticipado.

## Inventario de primitivas del candidato
| Función | Primitivas | Referencia |
|---|---|---|
| Autorización de gastos reservados, suite 1 | Ed25519 + ML-DSA-65 | FIPS 204 (ML-DSA) |
| Suite 2 | Ed25519 + SLH-DSA-SHAKE-128f | FIPS 205 (SLH-DSA) |
| Suite 3 | Ed25519 + ML-DSA-87 | FIPS 204 (ML-DSA) |
| Establecimiento de claves del túnel | X25519/DH-KEM y ML-KEM-768 | FIPS 203 (ML-KEM) |
| Protección de registros | HKDF-SHA256 y ChaCha20-Poly1305 | código transport.rs |
| Cadena/consenso | Merkle, prueba de trabajo y estructuras derivadas de Bitcoin | código C++ existente |

Las referencias de algoritmos NO certifican estas bibliotecas o la red. El inventario
no implica que todos los tipos de output ordinario tengan firma PQ obligatoria.
El benchmark no mide el túnel completo, las estructuras hash de consenso ni todos
los caminos de validación. No prueba seguridad de la composición, implementación,
gestión de claves, canales laterales, minería o almacenamiento en reposo.

## A. Medición real offline en Mint o Colab
Ejecutar el instalador --crypto-only: solo extrae un ejecutable Rust y un script en
un directorio temporal; no inicializa nodo, no mina, no despliega P2P, no usa cuenta
o claves reales, no descarga dependencias. Linux x86_64 y glibc compatible (>=2.34
para este binario: requisito derivado de ELF). Colab queda condicionado a sus
recursos y reglas; no se ha comprobado su runtime en esta entrega.
20 nuevas claves por algoritmo + una muestra de calentamiento descartada; firmas
válidas verificadas y alteraciones de mensaje/firma rechazadas. KEM compara secreto
compartido local por cada muestra, sin exportarlo. Nanosegundos de reloj monotónico:
muestras ordenadas, mediana inferior, p95 nearest rank, mínimo y máximo.
No usar resultados de una plataforma como si fueran de otra.
No comparar nanosegundos de proveedor con latencia de red. Repetir en condiciones
documentadas (equipo, temperatura, carga), distinguir build y runtime. No presentar
la medición del proveedor como prueba de ataque cuántico.

## B. Interoperabilidad opcional con implementación independiente
Open Quantum Safe liboqs: https://openquantumsafe.org/liboqs/
API de firmas: https://openquantumsafe.org/liboqs/api/doxygen/sig_8h.html
Si el operador ya instaló liboqs desde fuente confiable y registra su versión:
    epbtc crypto-lab --samples 20 --oqs-installed
El arnés invoca liboqs para verificar una firma de prueba de cada suite PQ
emitida por el proveedor EPBTC; comprueba rechazo del mensaje alterado.
Solo material público. Si una variante no está habilitada, NOT_SUPPORTED;
si falla una comprobación, FAIL. No se ejecutan instalaciones automáticas.
Es interoperabilidad de firma unidireccional, no validación de KEM independiente,
no todos los vectores ACVP. Para una evaluación formal posterior:
- NIST ACVP: https://pages.nist.gov/ACVP/
- FIPS 203: https://csrc.nist.gov/pubs/fips/203/final
- FIPS 204: https://csrc.nist.gov/pubs/fips/204/final
- FIPS 205: https://csrc.nist.gov/pubs/fips/205/final
Usar vectores oficiales de las versiones exactas, documentar casos compatibles,
resultados esperados y observados; no contabilizar verificaciones no ejecutadas.

## C. Agilidad de las suites (solo testnet privada en Mint)
El arnés --self-test mide operaciones reales de wallet y confirmación en bloques
de ensayo. Un UTXO de suite 1 se gasta hacia suite 2; otro, separado, hace un
pago suite 1 → 1 y ambos deben aparecer en el mismo bloque; posteriormente
suite 2 → 3 y suite 3 → 1. Se mide preparación, firma con preflight, broadcast
con revalidación, vsize y ventana total incluyendo minería artificial. Se observa
RPC cada 250 ms de espera (no frecuencia garantizada); se conservan muestras
y fallos. Verificación de misma supervisión y génesis, sin reiniciar voluntariamente.
No establece 100% de disponibilidad ni latencia real de mainnet.
La prueba cubre **migración de fondos entre suites ya admitidas**. Para incorporar
una suite que no reconoce una versión antigua se requiere coordinación de las
reglas de consenso; ver evidencia histórica 3B6 y cambio delimitado en
spec/phase3b6-integral-migration.md. La prueba 3B6 anterior no se repite aquí.
No se afirma que puedan retirarse verificadores de UTXO vivos o que cambiar la
suite del túnel sea igual a cambiar la suite de autorización. La estructura base
y los contratos pueden conservarse si la nueva familia resulta compatible.

## D. Evaluación cuántica de recursos y horizontes
Microsoft Quantum Resource Estimator: https://learn.microsoft.com/en-us/azure/quantum/intro-to-resource-estimation
Qualtran: https://github.com/quantumlib/Qualtran
Qiskit Aer: https://github.com/Qiskit/qiskit-aer
El estimador y Qualtran son útiles para recursos de algoritmos cuánticos a partir
de modelos/circuitos especificados; los simuladores como Aer comprueban modelos
pequeños, no la rotura de un algoritmo de parámetros reales. No hay una simulación
real de ataque aquí ni sería válido extrapolar una demostración de juguete.
Una evaluación seria exige una estimación técnica publicada y trazable específica
de la familia, parámetros y modelo de amenaza, distinguiendo recursos lógicos
y físicos, corrección de errores, profundidad/tiempo, hipótesis de hardware,
y límites del modelo. Registrar en quantum-assessment-template.json el DOI/URL,
versión de herramienta, método, supuestos, datos y limitaciones; conservar su
salida original. Repetir cuando cambien tecnología, dependencias o investigación.
Las categorías de seguridad NIST no equivalen a cantidades de años. Para diciembre
2031 y diciembre 2036, estado inicial INDETERMINADO. Solo comunicar una proyección
condicionada si fuentes y resultados reproducibles justifican ese escenario,
no una garantía temporal o una certificación o una afirmación automática.

## E. Evidencia de coste de adaptación (no monetario)
Reutilizar los registros de CP14/3B6 para alcance de los archivos cambiados, contratos
preservados, coordinación necesaria, tiempos de compilación y continuidad observada.
La nueva evidencia aporta tamaños, verificaciones y latencias de las operaciones
de migración de fondos. No estima el coste de I+D, contratación, riesgo, adopción
o implantación. No comparar contra un contrafactual inventado. La evaluación
económica corresponderá a las empresas a partir de la evidencia y sus necesidades.

## F. Alcance pendiente
7C y GUI se conservan; --network-test corresponde a tres procesos locales;
Docker en redes privadas y dos equipos por Internet son pruebas distintas,
no equivalentes. La ruta actual de marcado público no admite dial privado RFC1918;
una prueba Docker con direcciones privadas requiere un perfil de ensayo explícito
y no se da por aprobada por loopback. No habilitar exposición automática.
En Colab se permite únicamente aquí la rama offline, nunca minería ni P2P.
No se requiere auditoría externa para continuar; no confundir ausencia de
auditoría con certificación. Nada de este laboratorio autoriza publicación,
génesis definitivo, fondos reales o afirmación de inmunidad.
