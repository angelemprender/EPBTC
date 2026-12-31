# EPBTC — checkpoint 41: creador y custodio sin sucesión

**Versión de ensayo, sin valor y sin lanzamiento.** Sustituye CP40: no ejecutar el procedimiento de autoridad del checkpoint anterior.

## Reglas vigentes

- 01: dirección de recompensa personal, controlada por el creador.
- 02: segunda dirección de recompensa, también controlada por el creador, destinada al sostenimiento del proyecto. El titular puede pagar normalmente a una empresa, fundación o institución. No existe designación dentro del protocolo, cambio de destino, autoridad 03, llave maestra ni recuperación de fondos ya transferidos.
- Minero: wallet común, distinta de 01 y 02; no es una autoridad ni tiene clave especial. Puede existir cualquier número de mineros.
- Los dos scripts se comprometen por génesis (versión EPBS 02, 75 bytes). Cada nodo comprueba las recompensas directamente a partir de esos scripts fijos; sin carrier por bloque y sin worker de sucesión. La dirección de minería individual se decide por el minero.
- Asignación 10.500 EPBTC en la coinbase del bloque 1 (génesis sin emisión), con madurez de 100 bloques. 1% personal hasta altura 262800 inclusive (~5 años); 1% custodio hasta 420480 inclusive (~8 años). Mineros: 98%, 99%, 100% según periodo, de la emisión ordinaria descontada la recuperación programada de reserva (0,05 EPBTC por bloque 1–210000). Todas las comisiones al minero. Sin cambio en los 8 decimales, halvings o política PoW.
- Las direcciones no contienen nombres ni empresas en el consenso. La pública es visible y los movimientos son transacciones normales; no se promete anonimato. Conserva ambas claves cifradas; perder todas las copias no concede recuperación extraordinaria.

## Ensayo integral nuevo

En tu Linux Mint, desde donde descargaste EPBTC_CHECKPOINT_41.zip:

```bash
KIT=$(mktemp -d "$HOME/epbtc-cp41-XXXXXX") && \
unzip -q EPBTC_CHECKPOINT_41.zip -d "$KIT" && \
bash "$KIT/EPB-LAB/INICIAR_7E.sh" --build-depends --jobs 3
```

Elige una contraseña SOLO de ensayo. El script crea un workspace nuevo, compila el motor C++ y Rust con un génesis desechable, prueba la distribución, madurez, firma, explorador, envío normal de custodia, identidad de recompensas, interfaces de wallet y arneses 7B/7C/7D. El informe CP41 tiene schema epbtc-7e-cp41-fixed-payouts-v2. Envía solo EPBTC_RESULTADOS_7E_*.zip. No enviar contraseñas, bóvedas ni archivos de wallet. No sobrescribe ni reinicia una cadena previa.

## Ceremonia local de credenciales (opcional, después de confirmar ensayo)

De la raíz EPB-LAB, prueba sin identidades reales:

```bash
bash PREPARAR_CREDENCIALES_EPBTC.sh self-test
```

Si se autoriza preparar las credenciales candidatas de verdad:

```bash
bash PREPARAR_CREDENCIALES_EPBTC.sh prepare \
  --source "$HOME/EPBTC_CP41_CREDENCIALES" \
  --economic-backup "$HOME/EPBTC_CP41_RESPALDO" \
  --confirm-local-credentials
```

Las rutas deben ser nuevas, fuera del kit y no anidadas. Dos contraseñas diferentes, al menos 16 caracteres y máximo 1024 bytes. Conserva copias adicionales en soporte separado y seguro; un respaldo en el mismo SSD no protege de su fallo. No uses sudo. No es necesario exportar claves en texto plano ni comunicar las contraseñas. El kit no mina, no conecta, no inicia nodo y no crea fondos.

Para comprobar las copias posteriormente:

```bash
bash PREPARAR_CREDENCIALES_EPBTC.sh verify \
  --economic-backup "$HOME/EPBTC_CP41_RESPALDO"
```

Solamente el informe EPBTC_CP41_RESULTADOS_*.json es compartible; no contiene direcciones ni claves. La ceremonia de génesis definitivo permanece bloqueada hasta tener el mecanismo de build y arranque definitivo validado. CP40 y los checkpoints anteriores son históricos: el estado de ensayo y las identidades no se reutilizan. Se conserva el documento ratificado original solo como referencia de las cantidades económicas; sus pendientes históricos sobre sucesión no aplican a CP41.

## Validación en este entorno

- Herramientas Rust de ceremonia recompiladas desde código fuente.
- Pruebas 5A: 19; 5B: 30; recuperación de copias cifradas, contraseñas y controles negativos: aprobadas.
- Sonda C++ nativa de 45 comprobaciones, con tipos de Bitcoin y bibliotecas estáticas de la compilación anterior: aprobada. Verificación del parser de destinos, todos los límites de altura, pagos exactos y rechazo de marcadores de sucesión heredados.
- Sonda de perfil C++: recompilación de parámetros de cadena y serialización exacta del génesis final de ensayo, raíz de Merkle, PoW y reparto de altura 1 coinciden con Rust/Python; sintaxis final de miner.cpp y validation.cpp aprobada.
- No se presenta el bitcoind anterior como binario CP41. El ensayo integral con recompilación fresca, GUI y transporte en Mint está pendiente.
- Esta corrección no es una afirmación de resistencia cuántica absoluta ni de horizonte futuro. La arquitectura y perfiles criptográficos de gasto se conservan.

Código vigente: patches/epb-core-cp41-fixed-payouts.patch (aplicado en último lugar), reference/phase7e/fixed_payout_probe.cpp, distribution/phase7e/run-7e.py y distribution/phase5b. Las fases anteriores y otros binarios de laboratorio se conservan únicamente como material histórico del checkpoint; no son para ejecutar en producción.
