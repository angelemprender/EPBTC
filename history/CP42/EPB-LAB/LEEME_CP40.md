# HISTÓRICO: CP40 SUPERADO POR CP41 — NO ejecutar estas instrucciones.

# EPBTC CP40 — preparación de custodia antes del génesis
No es un lanzamiento ni un nuevo incremento de las siete etapas. CP39/7E aprobó el ensayo de ciclo de vida en Mint; la recuperación por separado del creador, custodio y minero dio 9/9, con sus direcciones originales. CP40 integra el respaldo **pre-génesis** de los roles 01/02/03, independientemente del nodo; no altera reglas monetarias, consenso ni BPQA.

## 1. Probar sin generar credenciales reales
Desde el directorio EPB-LAB del kit:
```bash
bash PREPARAR_CREDENCIALES_EPBTC.sh self-test
```
Usa identidades aleatorias desechables, ejecutables nativos originales y GnuPG local. No mina, no compila, no abre puertos ni requiere nodo ni los archivos de 7E. Exporta en HOME únicamente un informe JSON sanitario sin direcciones, claves o contraseñas; las credenciales de esta autoprueba se descartan. El test nativo local es funcional, no una auditoría o certificación de resistencia cuántica.

## 2. Crear las identidades definitivas candidatas (solo cuando decidas, en tu equipo)
Se piden tres contraseñas nuevas e independientes y se comprueban otra vez al desbloquear las COPIAS. No uses las de ensayo. No pegues contraseñas en comandos o chats. Debes usar una terminal gráfica o local; no sudo.
```bash
bash PREPARAR_CREDENCIALES_EPBTC.sh prepare \
  --source "$HOME/EPBTC_CREDENCIALES_CANDIDATAS" \
  --economic-backup "$HOME/EPBTC_RESPALDO_ECONOMICO" \
  --authority-backup "$HOME/EPBTC_RESPALDO_AUTORIDAD" \
  --confirm-local-credentials
```
Las tres rutas deben ser nuevas, no anidadas y con padre existente, privado en escritura y propio. Puedes sustituir las dos rutas de copia por destinos en discos externos cifrados con permisos POSIX (por ejemplo ext4 dentro de almacenamiento cifrado) y guardar autoridad por separado. Si usas HOME, las copias son distintas pero **no independientes del fallo del mismo disco**. Conserva al menos una copia fuera del equipo y no almacenes las contraseñas junto a las bóvedas.

- source/public y source/vaults: documentos públicos y bóvedas GPG de 01 (creador), 02 (custodio), 03 (autoridad); ceremony.json indica que no hay génesis ni lanzamiento. El documento EPBTC_CREDENCIALES_PUBLICAS.json contiene solo documentos públicos, aun así no hace falta enviarlo en este momento.
- economic-backup: roles 01 y 02. authority-backup: rol 03 únicamente. El rol 03 no recibe recompensa; no es una billetera económica.
- Los originales no se modifican al exportar. Se verifican permisos, hashes, relación rol/ceremonia, pruebas públicas y descifrado de las COPIAS usando los firmadores originales por pipe; no vuelcan claves en archivo ni stdout. La verificación junta solo las copias en un directorio temporal privado, comprueba el conjunto y deriva las dos direcciones candidatas Bech32m epb1 localmente. El informe compartible no contiene direcciones, hashes de bóvedas ni rutas.
- El procedimiento no crea aún una billetera normal de minería, porque la identidad de wallet ordinaria está ligada al génesis y perfil sellados. Se generará y verificará después de minar el génesis y sellar el runtime definitivo, antes de minar bloques con recompensa. No reutilizar ninguna billetera del ensayo.

## 3. Exportar otra copia en cualquier momento
```bash
bash PREPARAR_CREDENCIALES_EPBTC.sh backup \
  --source "$HOME/EPBTC_CREDENCIALES_CANDIDATAS" \
  --economic-backup "/ruta/segura/economico-nuevo" \
  --authority-backup "/otra/ruta/segura/autoridad-nueva"
```
La operación no requiere nodo activo. Los destinos deben ser nuevos; si una copia falla, conserva los archivos existentes y usa destinos nuevos. El formato cifrado es el exportado, no material privado en texto plano.

## 4. Verificar o restaurar sin los originales
```bash
bash PREPARAR_CREDENCIALES_EPBTC.sh verify \
  --economic-backup "$HOME/EPBTC_RESPALDO_ECONOMICO" \
  --authority-backup "$HOME/EPBTC_RESPALDO_AUTORIDAD"
```
Para materializar una copia restaurada compatible con el futuro generador de génesis, añade `--restore-to "$HOME/EPBTC_CREDENCIALES_RESTAURADAS"` (ruta nueva). El procedimiento restaura solamente archivos cifrados. Se mantiene el original intacto.

## 5. Límites
La vía histórica `genesis.py prepare` queda explícitamente bloqueada en CP40. No se mina un génesis real; tampoco se levanta una red definitiva. La compilación de CP39 solo acepta el perfil de ensayo y está pendiente adaptar y comprobar el sellado del candidato. No se modificó el minero, los parámetros monetarios, los binarios nativos ni se afirma resistencia cuantitativa a ataques cuánticos. El candidato conserva dificultad inicial 1 y recompensa cero del génesis. No enviar fondos antes de la red definitiva. El test de perfil usa un timestamp fijo únicamente para comprobar parámetros, no decide la futura fecha.

Al terminar self-test o prepare/verify, enviar **solo EPBTC_CP40_RESULTADOS_*.json**. Nunca las bóvedas, directorios de respaldo, contraseñas, ni las credenciales completas.
