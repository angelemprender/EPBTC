# Modelo de confianza y límites

Esta entrega es una referencia funcional experimental. Los algoritmos operan realmente;
el protocolo propio y sus integraciones no han pasado una auditoría externa. Las bibliotecas
RustCrypto postcuánticas seleccionadas declaran que no han sido auditadas de forma independiente.

## Componentes confiables

El integrador controla el ejecutable, los proveedores registrados, las políticas y el
almacén de claves. Un proveedor malicioso puede comprometer el proceso: los traits no crean
una barrera de aislamiento. Los proveedores locales se incluyen al compilar o se registran
como objetos de código ya confiable.

Las claves públicas se autorizan explícitamente. Una huella valida la identidad de unos
bytes, no la identidad civil o los permisos de su titular. La aplicación debe pinnear
sus claves de publicación, clientes o autoridades por un canal externo autenticado.

## Propiedades implementadas

- Todos los componentes obligatorios firman perfil, modo, contexto, algoritmos, identidades
  de clave y contenido mediante una transcripción sin ambigüedades.
- Las firmas dobles requieren ambas verificaciones; no existe fallback automático.
- Los resultados anteriores mantienen su algoritmo y clave, sujetos a aceptación actual.
- Los identificadores conocidos conservan parámetros y longitudes.
- Una política inválida no cambia parcialmente la configuración en ejecución.
- Las claves privadas no implementan serialización ni impresión de sus contenidos.
- Los resultados negativos de verificación se registran como errores.
- El núcleo no utiliza unsafe; esto no implica que todas sus dependencias carezcan de él.

## Límites de esta entrega

El armazón conserva claves privadas en memoria; no incluye una bóveda, HSM, TPM,
protección de swap o aislamiento del sistema operativo. El borrado de búferes se aplica
con zeroize y las características disponibles de los proveedores, sin prometer eliminación
de todas las copias temporales.

La política se carga desde configuración confiable. Su número de revisión impide retroceder
dentro de una sesión; no implementa un contador persistente ni autenticación de políticas.

No se negocian algoritmos por red. El sobre de firma no proporciona frescura, fecha confiable,
número de secuencia, expiración o protección contra repetición. Esos datos deben estar en el
mensaje que define la aplicación y ser comprobados por ella.

Mantener claves antiguas como confiables no resuelve la validación histórica de largo plazo.
Los sellos de tiempo, evidencias de revocación y renovaciones de firmas pertenecen a una capa
de conservación específica.

Los KEM solo establecen secretos. No se ofrece un canal autenticado ni cifrado de archivos.
El rechazo implícito de ML-KEM no confirma integridad.

El demostrador usa claves efímeras y solo exporta datos públicos. Los vectores deterministas
usan semillas conocidas que deben permanecer limitadas a pruebas.

## Antes de una integración productiva

Se necesitan revisión criptográfica del formato y de la composición dual, evaluación de
los proveedores, políticas de confianza y rotación propias del producto, y controles de
custodia y actualización. El uso de FIPS 203/204/205 no constituye una validación FIPS 140
del módulo de software ni una certificación de este proyecto.
