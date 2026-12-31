# Armazón, módulos y política

```mermaid
flowchart TD
    App["Aplicación"] --> Core["Armazón BPQA"]
    Policy["Política validada"] --> Core
    Trust["Claves autorizadas"] --> Core
    Core --> Registry["Registro de proveedores"]
    Registry --> Classical["Módulos clásicos"]
    Registry --> PQ["Módulos postcuánticos"]
    Classical --> Result["Sobre versionado"]
    PQ --> Result
    Result --> Receiver["Verificador y política receptora"]
```

Los proveedores implementan operaciones. El armazón conoce los contratos y los perfiles;
no depende de los crates de algoritmos. Su Cargo.toml solo importa proveedores en
dev-dependencies para las pruebas.

El registro distingue provider_id de algorithm_id. Cambiar la implementación local de
Ed25519 conserva algoritmo, claves y sobres si el nuevo proveedor cumple su codificación.

Las firmas se verifican por el perfil registrado en cada resultado. El perfil
predeterminado actual se utiliza para crear resultados nuevos.

## Separación de capacidades

SignatureProvider y KemProvider son interfaces distintas. La configuración puede
incluir una sola capacidad o ambas. Los campos predeterminados null, junto con listas
vacías, omiten una capacidad completa.

Los perfiles duales contienen dos proveedores de firma independientes. Las claves son
independientes y cada componente firma la transcripción común completa.

## Recarga

La recarga valida referencias, estados, tipos, perfiles, versiones e historial antes
de sustituir la política. La API mutable de Rust serializa este cambio respecto de las
operaciones sobre la misma instancia. Para uso compartido concurrente, el anfitrión
puede coordinar la instancia con sus mecanismos habituales de sincronización.

La sustitución de políticas es local al proceso. Incorporar código nuevo al binario
requiere recompilar y desplegar una versión. Las sesiones de red, el despliegue sin
interrupción y la custodia externa requieren decisiones del producto integrador.

## Prueba de extensión

El ensayo third_algorithm_is_installed_without_core_changes inicia el motor con dos
algoritmos de firma, registra SLH-DSA, carga una política que lo selecciona y sigue
usando sign/verify. También verifica el resultado anterior después de la incorporación.

El demostrador de cambio de proveedor utiliza una segunda instancia de Ed25519-Dalek
con otro identificador local. Prueba el contrato de sustitución; no representa por sí
solo dos implementaciones criptográficas independientes. La comprobación Python/OpenSSL
aporta implementaciones independientes para las primitivas indicadas.

## Documentación normativa

La especificación completa y las reglas de intercambio están en spec/BPQA-1.md.
