# 3C — preparación del cierre nativo

Estado: **paquete preparado; ejecución nativa pendiente de Linux Mint**.
Base CP15 íntegra. No se cambia el consenso, emisión, génesis, worker obligatorio, proveedores BPQA, túnel, observador ni adaptador existentes. Se agregan únicamente pruebas y automatización.

## Cambios del arnés

El original scripts/test-phase3b7-regtest.py queda intacto. La copia test-phase3c-native.py recupera los diez escenarios de CP15 y reemplaza el observador por pipe de laboratorio por epb-sidecar serve y su contrato serializado sobre UNIX. Usa un socket nuevo en el mismo diario privado al reiniciar; verifica modo 0600. Cada nodo publica hashblock y sequence sobre TCP loopback y UNIX de ZMQ; verifica la configuración mediante RPC y los mensajes mediante suscripciones independientes. Para evitar interferir con los ancestros del observador, la reconciliación de las dos reorganizaciones permanece explícita; el adaptador original se activa en B a 271 para demostrar la reconciliación de 272 **sin refresh manual de B** y antes de su fallback periódico de 120 segundos. Se confirma C detenido y recuperado, y las pruebas CP15 conservan altura y contabilidad. El ayudante phase3c_native.py valida las tramas IPC, mensajes y orden de cambios. Los tests auxiliares verifican lógica con datos sintéticos, no son una prueba de red.

Las dos reorganizaciones deben emitir en ese orden dos desconexiones y tres conexiones en A y B, por ambos transportes. En la maduración y bloque final los tres nodos entregan conexión y hashblock. El resumen registra veinte verificaciones de recepción por etapa/transporte (6+4+4+6), 13 comprobaciones principales (10 regresiones de plataforma/versión, 3 nuevas de interfaces), 24 pruebas finales de inclusión, tres diarios, verifychain(4,0), tres puntas a 272, 834 UTXOs, 2.408.640.000.000 Polym y 100.000 Polym de comisiones. No se suman regresiones repetidas como pruebas únicas.

## Reproducibilidad y límite

El ZIP incluye las fuentes CP15 y ocho binarios precompilados completos; no se afirma compilación reproducible bit a bit desde un toolchain Mint. El inventario binario incluye SHA-256 y versiones de símbolos. El ejecutor comprueba el contenido, plataforma, espacio, cargador, pyzmq, sockets nativos y ausencia de ruta por defecto; reconstruye solo el árbol original requerido para el framework de tests, no recompila. Revisión de la compilación independiente sigue disponible según scripts/build-epb-lab-nodes.sh y scripts/build-epb-sidecar.sh. Si no coinciden ABI, herramientas o sockets, se bloquea y registra evidencia; no se cambia ni debilita la configuración del host o del código.

El entorno de preparación no permite AF_UNIX ni AF_NETLINK. Por tanto no se presenta el paquete ni las pruebas auxiliares como aprobación nativa. Cuando el usuario devuelva el ZIP se comprobarán manifiesto, logs, resultados, comprobaciones semánticas, eventos, binarios y límites antes de marcar 3C y el prototipo de investigación como cerrado. No habilita lanzamiento público ni las dos direcciones definitivas.
