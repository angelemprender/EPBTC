# EPBTC — laboratorio privado para Linux Mint (Checkpoint 06)

Este paquete contiene los 203 archivos del CP06, siete ejecutables experimentales idénticos a los compilados en el laboratorio original, los dos archivos de fuentes fijadas y un lanzador para las cuatro pruebas que faltan. No recompila ni modifica las pruebas originales. **No es la moneda definitiva, no usar para valor real ni para conectarse a mainnet.** Los pagos de laboratorio son gastables por cualquiera. No contiene claves reales. No hay instalación de servicios, KVM, Docker ni acceso administrativo.

## Pasos (Linux Mint 22.3, x86_64)
1. Extrae el ZIP completo en una carpeta nueva. Abre una terminal dentro de `EPBTC_MINT_CP06` (donde está este archivo).
2. Con internet conectado, prepara un entorno Python local (si ya tienes Python con esas dos versiones, puedes usarlo):

   ```bash
   python3 -m venv .venv
   .venv/bin/python -m pip install -r requirements-test.txt
   .venv/bin/python ejecutar.py
   ```

   Si falta el módulo venv, instala el paquete oficial python3-venv de Mint/Ubuntu tras revisar la solicitud del gestor de paquetes. No instales las librerías Python con sudo ni globalmente. El preflight comprueba integridad del paquete, CPU/sistema, cargador de binarios, espacio, imports y sockets. No ejecuta los cuatro casos.
3. Después de un preflight correcto, desconecta físicamente Ethernet y desconecta Wi-Fi y VPN. Cierra otras instancias de nodos de prueba para evitar conflictos de puertos. El script no cambia interfaces ni red; verifica ausencia de rutas predeterminadas como comprobación adicional, no como garantía de aislamiento. Las pruebas originales pueden utilizar una escucha P2P comodín, de modo que se exige el laboratorio desconectado de todas las redes externas. No uses un equipo remoto vía SSH para este paso.
4. Ejecuta:

   ```bash
   .venv/bin/python ejecutar.py --run
   ```

   Se ejecutan exclusivamente las tres pruebas originales Bitcoin Core y el arnés original EPB --full. Cada prueba tiene datadir temporal separado, sin apuntar a ~/.bitcoin. Los bloques regtest son locales, sin recompensa económica. No se abre una red pública. El orden es secuencial. No se modifican scripts de upstream, consenso, reglas de pagos ni módulos BPQA. No se cuentan los resultados previos como nuevas pruebas.
5. Al finalizar (aunque haya un fallo), se genera `EPBTC_RESULTADOS_MINT_<fecha>.zip` en esta carpeta. Comparte **solo** ese ZIP después de revisar los logs. No compartas wallets, cookies RPC, bases de datos o claves. Puedes volver a conectar internet después de que termine la ejecución. No se incluye el contenido de los datadirs temporales en el ZIP.

## Validación esperada
- Las tres pruebas oficiales deben finalizar con código 0, sin omisiones de subpruebas requeridas.
- EPB --full debe finalizar con código 0 y las 13 comprobaciones aprobadas. Diez ya validadas parcialmente en el laboratorio anterior; tres comprueban las interfaces locales reales en el arnés original.
- `RESUMEN.json` documenta estado y códigos de salida. Una ejecución omitida, parcial o fallida no cierra la etapa.
- Los binarios requieren x86_64, GLIBC hasta 2.39 y libstdc++ hasta GLIBCXX_3.4.32/CXXABI_1.3.15. El preflight validará el cargador concreto en el equipo; la compatibilidad no está garantizada hasta ejecutarlo allí. Si falla, no sustituyas bibliotecas del sistema; usa la receta de compilación nativa del CP06 bajo `EPB-LAB/spec/mint-lab.md`.
- El lanzador se validó estructuralmente. El laboratorio actual no permite AF_UNIX/AF_NETLINK, por lo que los cuatro resultados de Mint están pendientes y no se simulan. Las dependencias Python requieren instalación local explícita; no se copian paquetes al sistema.

Ver `EPB-LAB/STATUS.md` para alcance de las evidencias existentes y limitaciones del proyecto. El objetivo de EPBTC es demostrar reducción de coste, tiempo e impacto de migración criptográfica, no invulnerabilidad cuántica.
