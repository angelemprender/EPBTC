# CP41 — ensayo vigente

Este ensayo genera dos roles económicos fijos, prueba pagos normales de custodia y no incluye sucesión. Los cuatro monederos de ensayo son creador, custodio, minero y receptor ordinario.

# EPBTC 7E — ensayo completo desde cero (SIN VALOR)
**No es la red definitiva.** No usa las credenciales reales ni produce un génesis
usable para la futura red. Reproduce la ceremonia con identidades desechables,
recompensas reales del código de consenso y PoW fácil de ensayo para conseguir
100 confirmaciones sin gastar horas de CPU. La dificultad 1 real se mantiene como
decisión del proyecto, pero no se simula que se haya medido aquí.

## Ejecución en tu Mint
Extrae el ZIP en una carpeta propia. Abre una terminal gráfica de Cinnamon.
Desde el directorio donde está EPB-LAB:
    bash EPB-LAB/INICIAR_7E.sh --build-depends --jobs 3

No uses sudo. El script comprueba herramientas y un mínimo de 15 GiB libres,
reconstruye las fuentes fijadas e invoca depends de Bitcoin (puede necesitar
Internet para descargar dependencias verificadas por las recetas), CMake y
Cargo fijado. El equipo debe tener Python 3/Tk, GCC/C++20, CMake, Ninja, make,
patch, tar, unzip, pkg-config, GnuPG, rustc y Cargo versión 1.100.1.
No instala paquetes del sistema automáticamente. Si no están disponibles,
el ZIP de resultados dirá qué requisito faltó; no es un error del consenso.
La compilación completa puede tardar, no interrumpir salvo necesidad.
Con un toolchain depends ya preparado y de confianza, usar en su lugar:
    bash EPB-LAB/INICIAR_7E.sh --depends-toolchain /ruta/toolchain.cmake --jobs 3

El programa crea un directorio NUEVO bajo HOME, no reutiliza ninguno anterior.
Solicita exclusivamente una contraseña de ensayo, no usar contraseñas reales.
Genera roles 01/02/03, firma y mina génesis fácil, vuelve a compilar C++ y Rust
contra ese perfil, arma nodo, explorador, wallet CLI/GUI y SDK con la misma
identidad. Importa los roles 01/02 en dos billeteras distintas, crea una billetera
de minero y otra receptora, observa distribución bloque 1, verifica 99 y 100
confirmaciones, firma y transmite desde la asignación inicial, confirma y
comprueba el explorador. Usa Tk real y RPC real, no una maqueta.
Después ejecuta los arneses 7B GUI, 7C tres procesos y 7D de agilidad/benchmark.
Diferencias respecto de la versión final: prueba fácil (nBits 207fffff), prefijo
epbrehearsal, identidad propia; no exposición pública ni valor.
El modo de ensayo no permite importar credenciales definitivas ni aceptar un
génesis externo. No se minará la verdadera red desde este script.

## Docker opcional
Para probar dos contenedores reales en una red Docker interna, añadirse
`--docker-image NOMBRE_IMAGEN_LOCAL` al comando. Debe ser una imagen Linux
x86_64 instalada localmente con Python 3 y glibc compatible con los binarios
compilados en Mint. No descarga imágenes. Por ejemplo, preparar por cuenta
propia una imagen Ubuntu 24.04 con Python 3 y las bibliotecas de runtime
necesarias; no se publican puertos. La prueba usa dos contenedores aislados,
cada uno con datos y claves de prueba propios. Como CP37 solo permite dial
loopback o IP pública, dos relays TCP fijos dentro de la red interna
transportan los datos cifrados entre contenedores; no terminan BPQA ni cambian
consenso. Nodos intercambian bloques en ambas direcciones y comparan UTXO.
No equivale a Internet real; Internet requiere segundo equipo voluntario
y procedimiento INTERNET.md, sin exposición de RPC.
Sin --docker-image el resultado registra Docker NOT_TESTED.

## Resultados
El script genera **EPBTC_RESULTADOS_7E_*.zip** al lado del workspace, incluso
si falla una comprobación. Enviar **solamente** ese ZIP. No contiene bóvedas
GPG, peer.key, datadir, contraseñas ni cookies. Incluye resultados estructurados,
documentos públicos de la cadena de ensayo y diagnóstico de compilación acotado.
No compartir ninguna credencial local. No se borra un directorio existente.
Todos los procesos del ensayo se detienen automáticamente cuando termina el test.

Para visualizar manualmente las billeteras de prueba conservadas:
    RUTA="$HOME/epb7e-test-..."  # sustituir por la ruta que imprimió el ensayo
    "$RUTA/runtime/epbtc" run "$RUTA/node"
En otra terminal:
    "$RUTA/runtime/epbtc" wallet-gui
Abrir la billetera de ensayo wallets/creator y conectar el nodo local
node; también wallets/custodian, wallets/miner y wallets/receiver.
No reutilizar ninguna de esas direcciones o contraseñas en la red definitiva.

## Después
Con los resultados se corrige en un checkpoint nuevo si corresponde. No
borrar ni transformar el estado de prueba a producción. El procedimiento
definitivo será una ceremonia separada (contraseñas nuevas, credenciales
reales generadas solo en tu equipo, génesis dificultad 1 minado por ti),
y requiere sellado/compilación definitiva con el nuevo génesis y validar
que la wallet muestra las direcciones correspondientes. Solamente el ZIP
público del génesis podrá compartirse. No está habilitado este paso aún.
