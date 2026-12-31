# EPBTC CP44 — preparación del candidato de distribución

Este kit complementa EPBTC CHECKPOINT 42 y el nodo CP43 ya instalado. **No es todavía el lanzamiento público.** No se cambia ningún archivo de consenso ni los binarios Core/BPQA ya compilados. Los seis documentos públicos son los del génesis ya minado. No se incluyen bóvedas, contraseñas, llaves de pares ni directorios de datos.

Génesis: `00000000d2cdbb180eaa2dacdf93f769665ad42c17f95dab995c72e07405cdea`.
Bloque 100 del historial local comprobado: `00000000f6a0630bb8887a465c19f71dbb0d0d86cf9c535cb7c48d113ee70173`.
El bloque 100 se usa como comprobación de esta transferencia de datos, no como una nueva regla del consenso.

## Paso 1 — preparar la copia independiente

Desde la carpeta del proyecto, extraer y ejecutar (no usar sudo):

```bash
unzip -q EPBTC_CP44_KIT.zip -d EPBTC_CP44_KIT
python3 EPBTC_CP44_KIT/PREPARAR_CP44.py
```

La ubicación predeterminada de salida es `~/EPBTC_CP44_RUNTIME`. No se sobreescribe si ya existe. Si hay varios builds del mismo génesis, especificar:

```bash
python3 EPBTC_CP44_KIT/PREPARAR_CP44.py --runtime "$HOME/epb42-build-20261228-224428/runtime-candidate"
```

Se comprueban manifiesto, binarios, documentos públicos y parámetros nativos, y se genera un nuevo manifiesto para la copia. El script no inicia minería ni un nodo, ni solicita claves.

## Paso 2 — comprobar dos nodos independientes

Mantener funcionando el nodo CP43 original en otra terminal; si está detenido, iniciarlo con el comando CP43 habitual:

```bash
python3 EPBTC_CP43_LOCAL.py run
```

No ejecutar un segundo supervisor sobre el mismo datadir ni minar durante la prueba. En otra terminal:

```bash
python3 EPBTC_CP44_KIT/PROBAR_CP44.py
```

El script lee exclusivamente los bloques públicos del nodo original, genera dos nodos nuevos y una credencial de par distinta para cada uno, importa los bloques en A (con validación nativa de Core), empareja A y B mediante claves públicas y loopback, y espera que B sincronice con A. Compara altura, tip, número de UTXO, importe total y compromiso UTXO. No conecta el nodo fundador a los nodos de prueba. No abre puertos a Internet. Los nodos de prueba se detienen al final. El directorio de laboratorio queda local por si hay que diagnosticar; contiene claves privadas **solo de los pares de prueba**, no compartirlo.

Enviar únicamente el archivo JSON indicado `EPBTC_CP44_RESULTADOS_*.json`. No enviar directorios de billetera, contraseñas, claves ni logs completos.

## Funciones incluidas, para después de la comprobación

- Launcher CP44: operaciones locales `verify`, `init`, `peer-add`, `public`, `run`, `status`, `peers`, `block`, `wallet`, `wallet-gui`, `discover`, `explorer`.
- Minero SHA256d: `epbtc mine DIRECTORIO_NODO --address DIRECCION_MINERO --blocks 1 --threads 8 --confirm-mining`. No está limitado a altura 100 y conserva el reparto fijo, incluyendo comisiones al minero. Construye y verifica compromisos de transacciones y testigos; propone el bloque a Core antes de buscar nonce, manda la solución a Core y actualiza plantilla si cambia el padre. Sin minado automático. No se ha ejecutado en la cadena EPBTC real a altura 101.
- Exportación/importación pública de bloques: `epbtc export-chain DIRECTORIO_NODO ARCHIVO.jsonl` y `epbtc import-chain DIRECTORIO_NODO ARCHIVO.jsonl`. Diseñadas para transferir el historial del candidato, con comprobación del bloque 100; no son requisito del protocolo ni reemplazo de la sincronización P2P.
- Billetera: usa los mismos archivos originales y las mismas direcciones. Se modifican textos visibles de la interfaz para identificarla como candidata, no red de ensayo desechable. No se reemplazan bóvedas. SDK conserva la API de transacciones; se desactiva la antigua generación de bloques de ensayo por RPC.
- Explorador: índice local que cada operador puede ejecutar; no necesita un servidor central. Misma implementación de CP42.

## Evidencia y límites

Se ejecutó `test_baseline.py` contra Bitcoin Core 32.1 regtest en el entorno de desarrollo: un bloque con transacción witness de cartera real (de regtest), propuesta BIP22 aceptada, cálculo SHA256d verificado, bloque aceptado a altura 102; también propuesta vacía aceptada. Esta prueba no equivale a probar la política postcuántica EPBTC o su consenso nativo. La prueba de dos nodos con el candidato real se realiza en Mint. Se comprobaron además la sintaxis y los puntos de reemplazo de los archivos CP42. No se recompiló Core/BPQA en el entorno de desarrollo.

El transporte disponible requiere emparejamiento explícito de claves públicas (hasta ocho rutas configuradas por nodo) y no ofrece descubrimiento automático abierto. No se ha probado Internet real con este candidato. El código incluye una herramienta de descubrimiento de tarjetas firmadas existente, pero no se debe confundir con el emparejamiento automático. El futuro paquete público deberá dejar esta limitación clara.

La arquitectura conserva los módulos criptográficos de BPQA. No se certifica resistencia cuántica durante años específicos, ni irreversibilidad de la cadena con poca potencia de hash. Este paso tampoco asigna valor monetario ni certifica condición de producción. No se altera el perfil firmado del candidato, que sigue indicando que no se ha activado públicamente. Ninguna acción aquí publica la red ni realiza un segundo génesis.
