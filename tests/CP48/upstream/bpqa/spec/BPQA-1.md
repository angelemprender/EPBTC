# BPQA/1 — Especificación de la Arquitectura Bifurcada Postcuántica

Estado: experimental. Revisión de esta entrega: 0.2.0. Fecha: 14 de diciembre de 2026,
America/Caracas. Versión del formato y de la interfaz de proveedores: 1.

Los términos DEBE, NO DEBE y PUEDE establecen requisitos de esta especificación.
Una implementación puede estar escrita en cualquier lenguaje. Los traits Rust
concretan la interfaz local de referencia; los formatos y las reglas de este documento
son los elementos independientes del lenguaje.

## 1. Objetivo y composición

El armazón conecta implementaciones de primitivas mediante contratos estables.
Los módulos pertenecen a dos familias: clásica y postcuántica. La política selecciona
combinaciones completas de módulos y limita sus usos.

La configuración dual_required combina firmas de ambas familias. Es un perfil de
composición; no es una tercera familia de algoritmos.

La continuidad significa que una aplicación puede conservar sus llamadas y procesar
resultados anteriores cuando dispone de sus claves, proveedores y políticas de
aceptación. No promete transformar automáticamente información antigua ni mantener
operaciones cuando se eliminan componentes que todavía necesitan.

Esta especificación define un contrato local y formatos de intercambio. No define
un handshake de red, una negociación automática entre pares ni un reemplazo de TLS.

## 2. Identificadores y versiones

Los identificadores de algoritmo, proveedor, perfil y contexto son cadenas ASCII
de 1 a 128 bytes. Se permiten letras minúsculas, dígitos y . - _ : /.

Los identificadores distinguen parámetros y codificaciones. Un conjunto de parámetros
distinto requiere otro identificador. Un identificador de algoritmo conocido NO DEBE
cambiar de significado.

La implementación de referencia utiliza API_VERSION=1 y FORMAT_VERSION=1.
Una versión diferente DEBE rechazarse explícitamente. No se interpreta como la versión
conocida más cercana. La versión 0.2.0 identifica el software, no el formato.

El proveedor es una elección local: su identificador y versión NO forman parte de la
identidad de una clave ni de una firma. Dos proveedores del mismo algoritmo pueden
intercambiarse si mantienen exactamente el contrato de codificación.

## 3. Contratos de proveedores

Un ModuleDescriptor declara api_version, provider_id, implementation_version y
AlgorithmDescriptor. Este último declara id, family, capability, public_key_len,
secret_key_len, output_len y shared_secret_len.

Las capacidades de esta entrega son signature y kem. Los proveedores se registran
por interfaces distintas. El armazón NO DEBE usar una operación de firma como si fuera
un KEM ni viceversa.

Un proveedor de firmas DEBE implementar generación de claves, derivación de clave pública,
validación de clave pública, firma y verificación. Un proveedor KEM DEBE implementar
generación de claves, derivación y validación de clave pública, encapsulación y
desencapsulación. Ninguna operación criptográfica tiene una implementación simulada
predeterminada.

El armazón DEBE rechazar proveedores duplicados y contratos incompatibles para un
algoritmo ya registrado. Las longitudes devueltas DEBEN coincidir con el descriptor.

Los proveedores son código confiable que admite el integrador. Los contratos no aíslan
un proveedor malicioso. La referencia enlaza los crates al compilar. La instalación
durante una ejecución recibe objetos Rust ya construidos; no descarga ni ejecuta plugins
remotos y no utiliza carga dinámica de bibliotecas.

## 4. Algoritmos de esta entrega

Todas las longitudes de esta tabla están expresadas en bytes.

| Identificador | Familia y capacidad | Pública | Secreto local | Firma o encapsulación | Secreto compartido |
|---|---|---:|---:|---:|---:|
| ed25519 | clásica, firma | 32 | semilla de 32 | 64 | 0 |
| ml-dsa-65 | postcuántica, firma | 1952 | semilla de 32 | 3309 | 0 |
| slh-dsa-shake-128f | postcuántica, firma | 32 | clave FIPS de 64 | 17088 | 0 |
| dhkem-x25519-hkdf-sha256 | clásica, KEM | 32 | escalar serializado de 32 | 32 | 32 |
| ml-kem-768 | postcuántica, KEM | 1184 | semilla d||z de 64 | 1088 | 32 |

Ed25519 corresponde a PureEd25519 de RFC 8032. DHKEM corresponde a
DHKEM(X25519, HKDF-SHA256), KEM ID 0x0020 de RFC 9180, en modalidad base.
Las claves privadas DHKEM contienen el escalar serializado por el proveedor, no
el IKM de DeriveKeyPair.

ML-DSA-65, ML-KEM-768 y SLH-DSA-SHAKE-128f corresponden a los parámetros finales
de FIPS 204, 203 y 205, respectivamente. Las claves y firmas públicas son sus
codificaciones binarias sin envoltura ASN.1.

Para ML-DSA y SLH-DSA se utiliza la operación pura, sin prehash y con el contexto
propio del algoritmo vacío. El contexto de aplicación BPQA está dentro de la
transcripción firmada. La referencia permite la firma determinista definida por
estos algoritmos.

Las semillas de claves nuevas proceden del sistema operativo. Cuando un proveedor
requiere un CSPRNG infalible, la referencia inicializa ChaCha20Rng con 32 bytes nuevos
del sistema y devuelve error si falla esa obtención inicial.

Estos identificadores normalizan las codificaciones de la referencia. Otras
codificaciones privadas requieren un contrato/adaptador explícito.

## 5. Claves y confianza

La identidad de una clave pública se calcula así:

```text
frame(x) = longitud de x como u32 big-endian || x
K = ASCII("BPQA-KEY-ID-V1") || 0x00
    || frame(UTF8(algorithm))
    || frame(public_key_bytes)
key_id = "sha256:" || hexadecimal_minúsculo(SHA-256(K))
```

SHA-256 se utiliza aquí como huella de identificación. No sustituye al algoritmo de firma.

Un documento de clave pública contiene exclusivamente format="bpqa-public-key",
version=1, algorithm, key_id y public_key. public_key se codifica en Base64 estándar
con relleno. El receptor DEBE recalcular la huella y validar la codificación de la clave.

Una huella identifica bytes; no identifica por sí sola a una persona, empresa o función.
La aplicación DEBE incorporar las claves a su almacén de confianza mediante una decisión
externa autenticada. NO DEBE confiar automáticamente en claves recibidas con una firma.

La referencia no incluye claves públicas en el sobre de firma. La verificación consulta
exclusivamente su almacén explícito de confianza. La aplicación mantiene la relación entre
esas claves, sus titulares y sus permisos de negocio. Puede aislar almacenes por aplicación,
cliente o contexto.

Las claves privadas y los secretos compartidos utilizan SecretBytes, sin Clone ni Serialize,
con Debug redactado y borrado al liberar su búfer. Esto no garantiza el borrado de todas las
copias de memoria, registros del procesador, swap o volcados del proceso.

La rotación puede cambiar la clave seleccionada para operaciones nuevas y conservar claves
públicas anteriores. Revocar una clave la elimina del almacén de confianza y retira su secreto
local. La referencia no administra certificados ni listas de revocación externas.

## 6. Perfiles de firma

Un perfil declara id, mode y algorithms, en orden.

| Perfil de referencia | Modo | Algoritmos en orden |
|---|---|---|
| sig.ed25519.v1 | single | ed25519 |
| sig.dual.ed25519.ml-dsa-65.v1 | dual_required | ed25519, ml-dsa-65 |
| sig.ml-dsa-65.v1 | single | ml-dsa-65 |
| sig.slh-dsa-shake-128f.v1 | single | slh-dsa-shake-128f |

single requiere exactamente una firma. dual_required requiere exactamente dos firmas:
primero una clásica y después una postcuántica. Ambas DEBEN verificar correctamente.

Cada componente firma la misma transcripción, que incluye el perfil, el modo, el contexto,
la lista completa y ordenada de algoritmos, todas las identidades de clave y el mensaje.
Retirar un componente o convertir el sobre dual en uno clásico invalida su firma restante.

Esta composición es un formato experimental de esta arquitectura. No se presenta como una
firma compuesta estandarizada por IETF ni como una combinación con prueba formal de seguridad.

## 7. Sobre y transcripción de firma

Un SignatureEnvelope contiene exclusivamente:

| Campo | Tipo y significado |
|---|---|
| format | cadena constante bpqa-signature |
| version | entero 1 |
| profile | identificador del perfil |
| mode | single o dual_required |
| context | dominio de aplicación esperado por el receptor |
| components | lista ordenada de algorithm, key_id y signature |

signature utiliza Base64 estándar con relleno. El mensaje es externo: la firma es separada.
Los espacios y el orden de propiedades JSON no afectan a la transcripción.

La secuencia exacta de bytes firmados es:

```text
ASCII("BPQA-SIGNATURE-V1") || 0x00
|| u32be(version)
|| frame(UTF8(profile))
|| u8(mode_tag)
|| frame(UTF8(context))
|| u32be(component_count)
|| para cada componente, en su orden:
       frame(UTF8(algorithm)) || frame(UTF8(key_id))
|| u64be(message_length)
|| message_bytes
```

mode_tag=1 para single y 2 para dual_required. frame se define en la sección 5.
Las firmas no aparecen dentro de esta transcripción.

Al verificar, la implementación DEBE:

1. Validar tipo de sobre, versión, tamaños y estructura.
2. Comparar el contexto con uno proporcionado por la aplicación receptora.
3. Comprobar que el perfil está en su lista local de aceptación.
4. Exigir coincidencia exacta entre modo, orden y algoritmos del perfil y el sobre.
5. Resolver cada key_id contra claves ya confiables y del algoritmo correcto.
6. Aplicar el estado local de cada módulo.
7. Reconstruir la transcripción y verificar todas las firmas requeridas.

El perfil de firma predeterminado actual NO DEBE usarse para reinterpretar un sobre anterior.
El receptor tampoco debe obtener su contexto esperado del propio sobre sin validación externa.

## 8. Mecanismos de establecimiento de secretos

Un KemProfile declara id y algorithm. Los perfiles de referencia son
kem.dhkem-x25519.v1 y kem.ml-kem-768.v1.

Un KemEnvelope contiene exclusivamente format="bpqa-kem", version=1, profile,
algorithm, recipient_key_id y ciphertext en Base64 estándar con relleno.

El emisor DEBE obtener la clave destinataria de su almacén de confianza. La
desencapsulación DEBE utilizar el perfil, algoritmo y clave destinataria registrados
en el sobre, siempre que su política actual los acepte.

Esta entrega devuelve el secreto compartido separado del sobre. No lo serializa en el
resultado de demostración ni en las trazas. No hay combinación híbrida de KEM en BPQA/1.

El sobre KEM no autentica sus metadatos ni la identidad del remitente. No ofrece cifrado de
mensajes, confidencialidad de archivos, confirmación de clave ni protección contra repetición.
El integrador DEBE utilizar un protocolo autenticado y una composición KDF/AEAD revisada para
esos fines. Reutilizar DHKEM no significa que el armazón implemente todo HPKE.

ML-KEM aplica rechazo implícito: una encapsulación alterada de longitud válida puede producir
un secreto diferente sin devolver un error. La aplicación NO DEBE interpretar el éxito de la
desencapsulación como prueba de integridad o autenticación.

## 9. Política y estados

La política JSON declara version, revision, módulos, perfiles, listas de aceptación y
perfiles predeterminados. Los campos predeterminados pueden ser null o estar ausentes si
las listas correspondientes están vacías. Así se permiten despliegues solo de firmas,
solo de KEM o con ambas capacidades.

Cada ModuleRule vincula un algoritmo con un provider_id y un estado:

| Estado | Generar / firmar / encapsular | Verificar / desencapsular |
|---|---|---|
| active | permitido | permitido |
| read_only | rechazado | permitido |
| disabled | rechazado | rechazado |

El estado controla operaciones, no cargas de CPU o de memoria de un plugin. Un módulo
deshabilitado puede seguir enlazado en el ejecutable.

La selección de proveedores es explícita y determinista. Si falla un proveedor o falta un
componente obligatorio, la operación DEBE devolver error. NO DEBE intentar otro algoritmo,
reducir el perfil dual ni continuar con el componente restante.

Los perfiles predeterminados DEBEN existir, estar aceptados y utilizar módulos activos.
Las listas de aceptación establecen el mínimo real de verificación. Conservar perfiles
clásicos aceptados conserva su seguridad clásica aunque las nuevas firmas sean postcuánticas.

Una recarga DEBE validar íntegramente la política antes de modificar el estado activo.
Un rechazo conserva la política anterior. La revisión DEBE aumentar en el armazón en ejecución.
Los perfiles no pueden redefinirse durante la sesión, incluso si se retiraron previamente.

El control de revisión de esta referencia es local al proceso. La aplicación DEBE conservar
su versión mínima confiable y el historial/pines que necesite al reiniciar. Las políticas
deben llegar por un canal administrativo autenticado; su JSON no contiene una firma propia.

## 10. Límites y errores

- JSON completo: máximo 1 MiB por documento.
- Mensaje firmado: máximo 16 MiB.
- Campo binario decodificado: máximo 65536 bytes.
- Identificador/contexto: máximo 128 bytes ASCII.
- Políticas: máximo 32 entradas en cada lista y al menos un módulo.
- Los campos desconocidos y las propiedades estructurales JSON duplicadas se rechazan.
- Los identificadores duplicados en listas de políticas se rechazan.
- Base64 debe ser canónico: al recodificar se obtiene exactamente la cadena original.

Los códigos de error estables incluyen unsupported_version, invalid_input,
invalid_policy, provider_contract, missing_provider, duplicate_provider,
unknown_profile, policy_rejected, unknown_key, invalid_key, verification_failed,
crypto_failure, randomness_unavailable, serialization e io.

Las trazas de referencia contienen secuencia local, revisión, acción, perfil y resultado.
No contienen mensajes, claves ni secretos. Se conservan hasta 1024 eventos en memoria.
Este registro no es una bitácora resistente a alteraciones ni una prueba de no repudio.

## 11. Evolución y conformidad

Agregar un algoritmo o proveedor puede conservar BPQA/1 si respeta sus contratos y formatos.
Cambiar la transcripción, el significado de campos o la composición requiere otra versión.

Una implementación debe declarar qué capacidades, perfiles y algoritmos soporta. La
compatibilidad entre pares exige un conjunto compartido; instalar un módulo en un lado
no instala ni negocia automáticamente ese módulo en el otro.

La referencia incorpora un vector Ed25519 reproducible con semilla pública de prueba.
Python implementa de forma independiente la transcripción y la huella para comprobar ese
subconjunto. Las pruebas con OpenSSL comprueban las primitivas Ed25519, ML-DSA y SLH-DSA;
no convierten a OpenSSL en una implementación completa del protocolo BPQA.

Las pruebas de conformidad cubren aceptación por claves confiables, cambios de política,
rotación, revocación, sustitución, extensiones, integridad de las firmas y rechazo de
configuraciones incompletas. Los esquemas JSON describen estructura; el motor aplica las
comprobaciones semánticas que un esquema no expresa.

## 12. Referencias primarias

- [NIST CSWP 39-upd1, Crypto Agility](https://csrc.nist.gov/pubs/cswp/39/upd1/considerations-for-achieving-crypto-agility/final)
- [FIPS 203 — ML-KEM](https://csrc.nist.gov/pubs/fips/203/final)
- [FIPS 204 — ML-DSA](https://csrc.nist.gov/pubs/fips/204/final)
- [FIPS 205 — SLH-DSA](https://csrc.nist.gov/pubs/fips/205/final)
- [RFC 8032 — EdDSA](https://www.rfc-editor.org/rfc/rfc8032.html)
- [RFC 9180 — HPKE](https://www.rfc-editor.org/rfc/rfc9180.html)
- [RustCrypto ML-DSA](https://docs.rs/ml-dsa/0.1.3/ml_dsa/)
- [RustCrypto ML-KEM](https://docs.rs/ml-kem/0.3.8/ml_kem/)
- [RustCrypto SLH-DSA](https://docs.rs/slh-dsa/0.2.0/slh_dsa/)
