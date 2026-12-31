# EPBTC — fase 3C | Linux Mint 22.x x86-64

**Laboratorio privado de investigación, no versión de producción.** No contiene claves privadas de producción ni utiliza fondos reales. No requiere KVM, hipervisor, Docker, VPS, escritorio remoto, GPU ni privilegios de administrador para ejecutar los ensayos. Nunca se conecta a Bitcoin ni a una red pública EPBTC.

## Objetivo

Verificar en Linux Mint nativo la versión exacta de los binarios CP15: tres nodos, dos enlaces BPQA simultáneos, IPC UNIX 0600, publicaciones ZMQ TCP y UNIX, reorganizaciones naturales en alturas 250 y 270, aplicación real del adaptador de notificaciones, recuperación de observador, coherencia UTXO, contabilidad, separación de Bitcoin original y cierre. Se conserva la prueba CP15 por pipes como evidencia histórica; no hay alternativa por pipes dentro del arnés nativo.

El paquete incluye ocho ejecutables Linux x86-64 ya compilados en el laboratorio, con versiones máximas de símbolos GLIBC 2.39 y GLIBCXX 3.4.32; el ejecutor comprueba compatibilidad mediante el cargador. No se afirma que se hayan compilado de nuevo en Mint. También contiene fuentes exactas de CP15, dependencias fijadas por Cargo, parche e instrucciones para una compilación independiente posterior.

## 1. Preparación (con conexión a internet solo para instalar Python si falta la dependencia)

Extrae el ZIP en una carpeta nueva y abre una terminal dentro de EPBTC_MINT_3C. Usa el usuario normal, no sudo.

```bash
sha256sum -c SHA256SUMS
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-test.txt
.venv/bin/python ejecutar.py
```

Si todavía tienes el venv de las pruebas anteriores y contiene pyzmq 27.1.0, puedes usar directamente su intérprete y no instalar nada. No se necesita pycapnp para este arnés. Se requiere Python 3.12+, herramientas normales de Linux (ip, ldd), 2 GiB libres en carpeta y /tmp. No instalar globalmente ni modificar el sistema. Si el venv no puede crearse, Mint necesita python3-venv (instalación manual por el usuario); si falta ip, verificar iproute2. Los errores de cargador deben reportarse, no sustituir binarios silenciosamente. GLIBCXX depende de la versión instalada de libstdc++6.

Se imprimen nueve comprobaciones del preflight; en caso de bloqueo se genera igualmente un archivo de resultados. Preflight aprobado no significa que la prueba de red haya pasado.

## 2. Prueba nativa completa

Desconecta Wi-Fi, Ethernet y VPN después de la instalación y antes de ejecutar. El programa solo verifica que no hay rutas por defecto IPv4/IPv6; no altera interfaces, rutas ni firewall. Los nodos quedan restringidos a regtest, loopback, datadirs temporales de un usuario normal y puertos locales. No usa ~/.bitcoin ni las wallets existentes.

```bash
.venv/bin/python ejecutar.py --run
```

La salida se escribe en un directorio y su ZIP **EPBTC_RESULTADOS_3C_<fecha>.zip**. El ensayo es finito (272 bloques canónicos más ramas temporales), no minería productiva. El tiempo depende de los recursos de la máquina. Cierra otros trabajos pesados si lo deseas; no es necesario apagar el escritorio. El ejecutor impone un máximo de 30 minutos y limpia el grupo de procesos propio al finalizar o interrumpirse.

## 3. Devuelve únicamente el ZIP de resultados

Al terminar, adjunta aquí el archivo EPBTC_RESULTADOS_3C_<fecha>.zip que imprime el ejecutor, ya sea PASS, FAIL o BLOCKED. Incluye resumen, registros, resultados nativos, datos públicos de regtest, pruebas de inclusión y SHA-256. No incluye datadirs, claves del firmante, seeds, wallets ni cookies RPC. Si falla, conserva el ZIP con la evidencia; no cambies los algoritmos, puertos ni aserciones para forzar una aprobación.

## 4. Criterio de cierre

El resumen debe contener 9/9 preflight, las seis comprobaciones auxiliares, 13 comprobaciones principales (10 equivalentes CP15 en plataforma nueva y 3 nuevas de interfaz nativa), y evidencias independientes de los eventos ZMQ TCP y UNIX y del adaptador. Los 20 caminos/etapas de recepción no se suman como nuevas pruebas únicas. Se revisarán los hashes de los binarios y los archivos de resultados antes de declarar 3C cerrado.

La versión exacta del proyecto está en EPB-LAB, con manifiesto CP15 conservado. El manifiesto SHA256SUMS de esta carpeta cubre todos los archivos del paquete, incluidos binarios y arneses 3C. En CP15 las direcciones monetarias y las alturas de criptografía siguen siendo experimentales. La aprobación de 3C no autoriza mainnet, fondos reales, implementación de custodia definitiva ni alguna afirmación de ahorro económico o invulnerabilidad.
