# Actualización CP30 / R2

El primer ensayo en Mint obtuvo 14/20. R2 corrige exclusivamente el laboratorio: reloj real desde el arranque y antes de la propagación de transacciones; diagnóstico de mempools y mensajes de red por nodo. Ejecutar EPBTC_PRUEBA_MINT_5D_R2.sh. Autoprueba 10/10; red R2 pendiente. Los datos de CP29 de abajo se conservan como referencia histórica.

# EPBTC 5D — prueba integral privada CP28 / punto de recuperación CP29

**Preparada; resultado real pendiente de Linux Mint.** El sistema de compilación no permite crear sockets UNIX (EPERM). No se reemplazó UNIX por TCP, no se abrió red exterior ni se ejecutó el génesis definitivo.

## Uso
En Mint Linux x86_64, ejecuta el script autónomo desde su ubicación:
    bash EPBTC_PRUEBA_MINT_5D.sh
No requiere root, Docker, hipervisor, instalación de paquetes ni Internet. Python 3 y Bash; binarios incluidos. El ejecutable C++ requiere glibc >= 2.38 (los componentes Rust, >= 2.34); validar efectivamente en Mint. Usa puertos TCP dinámicos exclusivamente 127.0.0.1, tres directorios temporales independientes, sockets UNIX con permisos privados y las identidades efímeras del transporte. No usa datos ni nodos ya instalados. El paquete comprueba su integridad antes de comenzar. Puede tardar varios minutos en sincronizar y minar los 102 bloques desechables.

El programa produce EPBTC_RESULTADOS_5D_<identificador>.zip junto al script, con resultados, logs y SHA256SUMS. Envía solo ese ZIP, haya PASS, FAIL o BLOCKED. No envía datos por red; no incluye archivos de claves, cookies RPC, bóvedas, wallets ni directorios de cadena. El script cierra los procesos propios y elimina los directorios temporales de ensayo. Si se produce una terminación anómala (SIGKILL, corte de energía), la limpieza no puede garantizarse; no borra instalaciones ajenas.

El modo opcional --self-test comprueba el guion offline, no prueba nodos conectados ni cierra 5D. Se ha ejecutado aquí: 7/7. La ejecución normal en el entorno de compilación produjo BLOCKED 0/20 por AF_UNIX, tal como está previsto.

## Cobertura de las veinte comprobaciones
1. Preflight UNIX/TCP loopback.
2. Integridad e identidad CP28.
3. Tres identidades de transporte efímeras independientes.
4. Topología A—B—C y pines.
5. Génesis exacto e identidad en tres procesos reales.
6. Dos enlaces híbridos nativos.
7. Rechazo de rutas locales desconocidas y puerto ajeno.
8. Emisión y pagos h1: 10.500 EPBTC inicial + porcentaje personal; custodio, resto a minero.
9. Propagación A→B→C.
10. Propagación inversa y UTXO coincidente.
11. Partición y bifurcación local.
12. Reconexión y reorganización por mayor trabajo, compromiso UTXO idéntico.
13. Rechazo coinbase inmadura.
14. Madurez hasta 100 bloques y PoW de ensayo.
15. Transacción real que crea UTXO protegido y comisión a minero.
16. Worker Rust rechaza una firma PQ modificada y admite la válida de ensayo.
17. Gasto híbrido confirmado y propagado, tres nodos.
18. Coincidencia de emisión acumulada y compromiso UTXO a altura 102.
19. Persistencia, reinicio y verifychain nivel 4.
20. Detención y limpieza.

## Alcance
PoW fácil de laboratorio, cero valor, sin seeds públicos. La dificultad definitiva 1 se conserva para la ceremonia final del creador al completar las siete etapas. Los beneficiarios aleatorios de CP28 no tienen claves recuperables porque fueron desechadas; el gasto protegido utiliza UTXO de prueba separado con firmador de fixture y no gasta la asignación personal ni del custodio. No se prueba en 5D una sucesión real de los roles de ese génesis; se conserva la cobertura previa de los contratos y pruebas de roles de CP21/CP22. No se repite el reajuste completo de 2016 bloques ya ensayado en 4C. El script no reclama certificación de resistencia cuántica. No hay auditoría ni revisión formal como condición, conforme CP25.

La prueba integrada se considerará registrada al recibir y comprobar un resultado real 20/20. No es autorización de lanzamiento. Si falla, se corrige sobre el mismo candidato de ensayo sin cambiar la economía, y se repite solo lo necesario.
