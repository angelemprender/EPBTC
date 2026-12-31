# CP36 — Completar interfaz 7B (no nuevo incremento)
CP35 preservado; resultado del usuario Mint CP35 26/26, native_wallet PASS,
internet NOT_TESTED, ZIP CRC y manifiesto interno verificados. No se repite la
matriz de criptografía CP35. CP36 incorpora solo GUI Tk nativo en español,
controlador local y arnés, nuevo instalador autónomo y documentación. Se conserva
sin cambios el SDK CP35, firmador, todos los binarios de Core y BPQA, explorador,
consenso, reglas económicas y la identidad de ensayo. No hay dependencia de
servidor central ni credenciales definitivas.

Diseño: azul medianoche #0B1728, azul acero #14263C, dorado #D4AF37, turquesa
#22D3C5, platino #F1F5F9 y gris #94A3B8. Tema claro opcional. Resumen (saldo
gastable, recompensa inmadura, identidad), Recibir (dirección y copia), Enviar
(saldo UTXO, importes exactos en Polym, revisión del destino, permiso de firma,
contraseña local, test de Core, segundo permiso explícito de transmisión), Historial
(índice local de salidas confirmadas, limitado a 200, altura del snapshot),
Configuración (abrir/crear/restaurar/verificar, importar exclusivamente rol
económico en ensayo, nodo local, elección de índice). El envío se cancela o
consume tras autorización; el controlador no reintenta automáticamente ante
fallo y no almacena contraseña en configuración, logs ni archivo. Python/Tk y
sistema anfitrión son parte de la frontera de confianza; no se garantiza borrado
de memoria. No hay interfaz QR, cliente móvil, mecanización de minería ni custodia
de producción. CLI se conserva.

Validación del nuevo instalador: 16/16 checks offline de controlador (fixture:
clave pública auténtica, vault marcador no real, Core y operación de firma
simulados; pruebas de estado y autorizaciones, no evidencia criptográfica real).
Entorno local Tk instalado pero sin pantalla: intento Xorg dummy falló al crear
socket local; 7 checks GUI nativos pendientes Mint. 6 checks controlador contra
Core/GnuPG reales pendientes por AF_UNIX bloqueado. Total esperado en sesión
gráfica Mint: 29 checks nuevos; un fallo de pantalla o socket se distingue de PASS
nativo. La aceptación anterior CP35 es evidencia válida del motor, no de GUI.
No afirmar render o recorrido real hasta obtener ZIP. No iniciar 7C antes de
validar interfaz; 7A–7E intactos, sin incrementos nuevos. 7D fuentes y herramientas
según disponibilidad; 7E credenciales definitivas y génesis exclusivamente
después de decisión explícita del creador.
