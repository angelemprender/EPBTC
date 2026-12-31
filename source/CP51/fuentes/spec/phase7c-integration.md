# CP37 — 7C integración y aceptación diferida
El creador ha indicado que las pruebas integrales se harán cuando el proyecto
esté completamente instalado en su notebook. Por tanto se prepara el arnés,
paquete y protocolo de aceptación ahora, pero no se ejecuta ninguna prueba
nueva de red, wallet, GUI ni criptografía contra nodos. CP36 conservado, CP35
Mint 26/26 evidencia histórica del motor (no de la GUI), CP36 16/16 offline
del controlador, GUI real pendiente. Comprobación de sintaxis e inventario
del paquete CP37 son controles de construcción, no pruebas de aceptación.
No se modifica consenso, economía, génesis de ensayo, Core, Rust, SDK, wallet,
GUI ni explorador; solo lanzador, orquestación y reporte de lectura.

## Matriz de aceptación (16 condiciones integradas)
1–3 tres identidades privadas nuevas, descubrimiento voluntario y topología
A–B–C con pin mutuo y puertos loopback distintos. 4–5 tres bóvedas GnuPG
(esquemas 1,3,2) y dos nodos previamente sincronizados. 6–8 minado de 101 bloques
de ensayo y madurez, A->B, relay, B mina confirmación 102. 9 C ingresa tardíamente
y alcanza la punta a través de B. 10–11 B->C, relay a A y C, C mina 103 y cambio B
0.598 EPBTC, recepción C 0.4 EPBTC. 12–13 C->A con suite 2, relay via B, A confirma
104, saldo gastable C 0.295 EPBTC. 14 C se detiene, B mina 2 bloques, C reinicia y
alcanza altura 106. 15 tres reportes de punta, compromiso UTXO, recuento, total, tres
inclusiones. 16 tres índices SQLite independientes con mismo tip, inclusión y
UTXO de cada wallet, incluidos inmaduros de minería. No se prueba la suite 2
contra un nodo vivo hasta ejecutar este arnés. El plan es un test loopback con
tres procesos de la misma notebook, no prueba pública por Internet. Los valores
son casos de ensayo, no fondos ni recompensas de producción.
El script limita comandos RPC de informe a lectura de un nodo local propio
mediante cookie local. No se exponen RPC o claves, no se implementan endpoints
arbitrarios, no se descubre ni se realizan solicitudes a terceros.
Se usa proceso supervisor por nodo. Directorios privados temporales, limpieza
después de detener procesos, sin datos de usuario en informes. Si AF_UNIX no está
disponible el test informa BLOCKED y no PASS. La CLI de snapshot/compare permite
comparar informes capturados por dos operadores en distintos equipos y redes
de forma explícita y voluntaria. Incluye comprobación de identidad de nodo,
cadena estable durante snapshot y tres comparaciones de estado; esquema estricto,
sin IP, cookies, claves, paths o logs de nodo. La igualdad de los informes no
demuestra equipo físico distinto ni la ruta de transporte; protocolo manual
INTERNET.md, que solo usa mecanismos CP34 ya desarrollados. No automatiza
apertura de puertos, firewall ni NAT. Para Internet verdadero hace falta un
segundo equipo propio o participante autorizado y conectividad alcanzable.
Actualmente pin mutuo, bootstrap manual, IPv4 pública numérica; sin dial LAN
privado, IPv6, NAT traversal automático, mesh automática ni garantía de
permissionless public connectivity. No declarar Internet PASS.

## Distribución
Paquete 7C conserva nodo/descubrimiento/explorador, CLI, GUI, SDK, firmador
y script aceptación 7B GUI separado mediante --gui-test. --self-test prepara
y ejecuta únicamente los 16 casos integrales 7C con datos efímeros cuando el
operador lo solicite. CP37 no contiene claves nuevas ni binarios nuevos.
7D es el siguiente incremento de desarrollo; 7E mantiene génesis y lanzamiento
pendientes de resultados y autorización expresa. No se agrega ningún incremento.
