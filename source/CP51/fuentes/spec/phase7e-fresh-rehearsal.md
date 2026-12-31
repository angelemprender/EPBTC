# CP39 — 7E, primer ciclo de entrega: ensayo completo en Mint
A petición expresa del creador se difiere todo el génesis y las credenciales
definitivas. La versión de pruebas debe nacer desde un génesis propio, construir
las aplicaciones y comprobar las asignaciones, billetera y envío real.
No es la conclusión de la validación de 7E ni permiso de lanzamiento.

## Alcance
Un único punto de entrada INICIAR_7E.sh produce un workspace nuevo e independiente.
Verifica el manifiesto, crea tres credenciales desechables con bóvedas separadas,
firma perfil y génesis fresco, recompila C++ y Rust contra dicha identidad, comprueba
coincidencia entre sonda nativa y documento público, reúne wallet/SDK/explorador,
y prepara una prueba live de importación de roles 01/02, minería a nueva dirección,
bloque 1 con 10.500,4995 EPBTC personal, 0,4995 al custodio y 48,951 al minero,
regla de madurez y transferencia confirmada con visualización real de Tk.
El rol 03 es autoridad de designación institucional, sin asignación económica.
El nuevo entorno conserva CP38; no se alteran las reglas monetarias o el gate.
Se usa PoW fácil exclusivo de ensayo, no dificultad 1 real. El mismo proceso
de generación y sellado de identidad se ejercita en rehearsal; el generador
actual rehúsa la producción, de forma deliberada, hasta recibir los resultados.

Se vuelve a utilizar 7B GUI, 7C integración y 7D sin cambiar sus aserciones;
la nueva cadena justifica volver a ejecutarlos. Para Docker se incluye
un ensayo opcional con imagen local y red internal; dos proxies TCP de
propósito fijo atraviesan la barrera RFC1918 de CP37 sin modificar su política
de descubrimiento o permitir tráfico a terceros. Internet real no se afirma.
Los resultados se guardan en ZIP estructurado únicamente con datos públicos
y cola de diagnóstico de compilación, sin contraseñas, bóvedas o datadir.
Los wallets de ensayo cifrados y bloques permanecen en la notebook para
inspección manual; no se borran instalaciones anteriores.

## Validación en construcción
Se verificó la integridad del CP38 original. La sintaxis, reconstrucción exacta
del perfil histórico CP28 a partir de pruebas públicas y mapeo de identidad
en fuentes Python se comprobaron sin generar nuevas claves, minar, lanzar
nodos ni ejecutar pruebas de aceptación en el entorno del asistente.
Se incluye el caché de Cargo de CP33 copiado íntegro; no hay toolchain ni
dependencias C++ descargadas en el paquete. Puede requerirse aprovisionarlas
en Mint. La compilación fresca, GUI real, transacciones, Docker y prueba de
Internet permanecen pendientes. Ni producción ni resistencia cuántica a
5 o 10 años se dan por demostradas. No se agrega una etapa al plan.
