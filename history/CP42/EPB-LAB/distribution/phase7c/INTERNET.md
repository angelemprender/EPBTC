# Procedimiento de aceptación 7C entre dos equipos controlados por el operador
No ejecutar todavía. Solo para ensayo sin valor después de completar la fase de
desarrollo. No realizar descubrimiento de terceros, escaneos ni pruebas en
equipos ajenos. El mecanismo funciona con dos participantes voluntarios; no
requiere infraestructura central de EPBTC.

1. En cada equipo, instalar el paquete final de ensayo; abrir terminal como
   usuario ordinario. Crear directorios de ensayo nuevos, verificar hashes y
   usar puertos propios distintos no utilizados. El RPC de Core debe permanecer
   en 127.0.0.1, nunca detrás de un port-forward. Para conocer conectividad
   pública real y resolver NAT/CGNAT o cortafuegos, coordinar con los operadores
   y su proveedor; no se modifican automáticamente sus configuraciones.
2. Cada nodo crea su propia identidad; intercambiar solo tarjetas públicas
   firmadas por un canal acordado. El receptor anuncia su IPv4 pública y puerto
   de descubrimiento acordados; su escucha puede enlazarse a la IP local propia
   si existe NAT con el mapeo autorizado. El cliente puede usar un contacto
   loopback de ensayo cuando no se anuncia como reachable. Los puertos de
   descubrimiento y de transporte son diferentes. Ninguna semilla fija.
   `epbtc discover --help` no es una interfaz de ayuda formal del binario;
   las operaciones establecidas son las siguientes:

       epbtc init DIRECTORIO_NUEVO --rpc-port PUERTO_LOCAL --public-rehearsal
       epbtc discover card DIRECTORIO/peer.key IP_Y_PUERTO_ANUNCIADOS DIRECTORIO/self.json --public-rehearsal
       epbtc discover init DIRECTORIO/store.json DIRECTORIO/self.json --public-rehearsal

   Los argumentos en mayúsculas son marcadores, no valores reales.
3. Intercambiar tarjetas mediante una única sesión voluntaria con los dos
   operadores. El receptor ejecuta `discover serve-open KEY SELF STORE BIND --public-rehearsal`
   y el otro `discover sync-open KEY SELF STORE TARJETA_RECEPTOR --public-rehearsal`.
   Verificar las identidades públicas con `discover list STORE --public-rehearsal`.
   Seleccionar manualmente la identidad conocida del otro y generar el pin con
   `discover pin STORE ID PIN_PUBLICO --public-rehearsal`. Mantener ambos nodos
   detenidos al instalar configuración. En cada lado `peer-add DIRECTORIO ALIAS PIN_PUBLICO MODO ENDPOINT`;
   uno en dial a endpoint público acordado y el otro en accept en bind local
   propio, con puerto destinado únicamente al puente BPQA. Los alias son locales.
   No exponer RPC ni permitir P2P Core directo; no añadir rutas desconocidas.
4. Iniciar ambos supervisores con `epbtc run DIRECTORIO`, comprobar
   `epbtc status DIRECTORIO` y `epbtc peers DIRECTORIO` localmente. Crear
   billeteras de ensayo independientes (suite disponible elegida), nunca
   importar claves definitivas. La wallet CLI o GUI solo usa el nodo propio.
   El primer operador mina bloques de ensayo hacia su propia dirección;
   tras madurez y sincronización, envía una pequeña cantidad de ensayo a
   la dirección pública del segundo, que confirma su recepción e intercambia
   de vuelta. No usar fondos reales. Registrar los TXID públicos y su altura.
5. Detener la minería mientras se capturan los informes de estado. En cada
   equipo, con su nodo propio y los mismos TXID/alturas:
   
       epbtc network-report snapshot --node DIRECTORIO --tx ALTURA:TXID --out informe-local.json

   Se puede repetir `--tx` hasta 12 comprobaciones. Exportaciones no sobrescriben
   archivos. Intercambiar exclusivamente JSON de informe público. En cualquiera
   de los equipos:

       epbtc network-report compare informe-a.json informe-b.json

   MATCH implica mismo génesis/perfil, punta, altura, total y compromiso UTXO;
   transacciones incluidas en los mismos bloques, identidades de nodo diferentes.
   El informe es autodeclarado, no es un certificado de Internet, hardware
   distinto ni una prueba criptográfica de origen físico. Anotar por separado
   que los equipos están efectivamente en redes diferentes y la sesión se
   estableció usando el endpoint público acordado. No capturar cookies, IP
   de terceros, claves ni logs privados. Si no hay dos redes accesibles,
   consignar INTERNET NOT_TESTED; no sustituir con loopback.
6. Cerrar procesos con Ctrl+C y retirar permisos externos que el operador
   haya habilitado expresamente. Conservar solo resultados de prueba.
