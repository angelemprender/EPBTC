# Matriz de aceptación técnica (versión de planificación)

Estos criterios no constituyen implementación ni resultados aprobados. Cada etapa posterior debe aportar evidencia independiente y reproducible antes de progresar. Se conserva la versión base para comparaciones diferenciales. Ninguna duración de bloque real ni dato de rendimiento se promete sin medir.

| Dominio | Responsable / frontera | Evidencia de aceptación |
|---|---|---|
| Consenso y emisión | Motor C++; reglas matemáticas deterministas | Mismos resultados que Bitcoin sobre vectores no afectados; límites temporales de subsidio, conservación en Polym, rechazo por sobreemisión y reorg; vectores independientes de la nueva autorización PQ. |
| Minería y validación | Motor dueño del UTXO; canal de consulta de minería | Construcción y aceptación de bloques de laboratorio; rechazar recompensas incompatibles; comprobar que el custodio y BPQA no deciden qué bloques ganan; comparar latencia con línea base. |
| Transporte P2P | Pares EPB con túneles autenticados según política; sin gateway | Compatibilidad versionada, autenticación de pares, tráfico cifrado entre pares protegidos, reconexión, límites de recursos y ausencia de fallback silencioso a una protección inferior. No atribuir al transporte protección de firmas públicas o datos en extremos comprometidos. |
| Autorización de transacciones | Reglas públicas de gasto cuya verificación es obligatoria | Vectores canónicos y de rechazo para algoritmos elegidos; binding a transacción/red/versión; activación por altura reproducible; todos los validadores deben coincidir incluso ante reinicio o reorganización. |
| Almacenamiento y estado | UTXO C++; observador Rust y compromisos independientes | El observador reconstruye el estado público sin escribir en UTXO; detecta lag, reinicio y pérdida de eventos y reconcilia con el tip canónico; dos instancias observadoras producen misma raíz para las entradas públicas equivalentes. |
| Aplicaciones y escalado | Interfaces documentadas y adaptadores separados | SDK y explorador no obligatorios para consenso; rutas de pago y confirmación verificables; privacidad de llaves y coherencia esperada tras reorg; pruebas de compatibilidad de clientes. |
| Política criptográfica | BPQA Rust, módulos versionados; activación determinista donde afecte consenso | Pruebas de cambio de módulos, vectores y política de transición versionados; no permitir que la elección local haga variar la validez determinista de una transacción. Una prueba de transporte o módulo no valida por sí sola la criptomoneda. |

## Requisitos comunes

- Sin procesos que crucen memoria nativa de C++ ↔ Rust; IPC con contratos explícitos, privilegio mínimo y acceso local restringido, tiempo y cuotas acotados. Los contratos no utilizarán representación de tipos internos de C++ como protocolo de red.
- Sin dependencia obligatoria de DNS, explorador, servicio del custodio, backend de empresa o firmante único para el consenso. Los servicios de descubrimiento pueden ser opcionales, auditables y sustituibles.
- Diferenciar fallos de infraestructura de datos inválidos. Ante indisponibilidad de un verificador obligatorio, no relajar reglas ni asumir que una transacción o bloque es inválido por defecto; el nodo no debe declarar validación correcta hasta poder verificar. Recuperar o detener el procesamiento correspondiente de manera explícita.
- Mantener versiones, hashes, pruebas y migraciones documentadas. Los compromisos Merkle requieren serialización canónica y política de reorganización. Datos locales y globales no se mezclan automáticamente en una raíz de consenso.
- La evaluación de rendimiento se compara con la línea base original usando el mismo hardware, parámetros, carga y métricas (latencia percentil, CPU, memoria, tamaño de datos y propagación). No establecer porcentajes de mejora sin medición.
- Antes de génesis: cerrar importes, plazos, scripts de recompensa y sucesión, identidad de red y formatos de compromisos; revisar compatibilidad de licencias, derechos de nombre y revisión independiente. El código no publica nombres personales, pero los criterios económicos y operativos deben poder explicarse a la comunidad con transparencia.
