# EPBTC — CP38 / 7D
Candidato de laboratorio privado sin valor real. No es el génesis definitivo.
No se ejecutaron las pruebas de aceptación en esta entrega; se prepararon para
la validación final en Mint, conforme a lo acordado.

**No hace falta instalar ahora.** Cuando llegue el momento:
- `bash EPBTC_PRUEBA_MINT_7D.sh --self-test`: proveedor y migración real de
  fondos entre las tres suites con control de continuidad en un nodo temporal local.
- `bash EPBTC_PRUEBA_MINT_7D.sh --crypto-only`: solo criptografía offline
  (Mint o runtime Linux x86_64 compatible de Colab). No minería, RPC, P2P ni claves reales.
- `bash EPBTC_PRUEBA_MINT_7D.sh --network-test`: recoge 7C sin cambiar su arnés.
- `bash EPBTC_PRUEBA_MINT_7D.sh --gui-test`: arnés pendiente CP36.
- `bash EPBTC_PRUEBA_MINT_7D.sh --install`: instalación local nueva; no sobrescribe.
  `~/.local/opt/epbtc-rehearsal-7d/epbtc crypto-lab --samples 20`: benchmark local
  opcional, imprimirá JSON. Con liboqs instalado independientemente, añadir
  `--oqs-installed` para verificar material público con otra implementación.
- `bash EPBTC_PRUEBA_MINT_7D.sh --uninstall`: retira solo instalación intacta,
  no directorios de datos separados.

Los modos de prueba generan ZIP de resultados al lado del script; enviar solo
ese ZIP. GUI/SDK/Core requerirán el entorno Mint x86_64 documentado en CP37,
Python y GnuPG; GUI también Tk. No se instalan dependencias automáticamente.
Leer lab/QUANTUM_EVALUATION.md para alcance, fuentes y criterio de evidencia.
Consenso, política monetaria, binarios anteriores, SDK y wallet no cambiados.
No se promete resistencia cuántica durante 5 o 10 años sin evidencia suficiente.
