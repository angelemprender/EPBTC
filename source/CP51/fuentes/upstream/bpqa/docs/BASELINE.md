# Procedencia y cambios de la base

Se utilizó el workspace local existente bpqa-project, versión declarada 0.1.0, con cinco
crates. Su archivo LICENSE declaraba Apache License 2.0 y Copyright (c) 2026 BPQA Project.

Se conservan los nombres de los paquetes y su división general. Los contratos,
proveedores, política, registro, armazón y herramientas se reimplementaron.

La base incluía proveedores nominales que heredaban operaciones simuladas mediante
SHA-384. Usaba material idéntico como clave pública y privada en sus demostraciones.
Esas operaciones fueron eliminadas. No hay modo de simulación alternativo en 0.2.0.

Se sustituyó la política YAML por JSON con esquema y validación explícita. Los criterios
implícitos basados en jurisdicción, duración y puntuaciones nominales se sustituyeron por
perfiles elegidos por el integrador.

Los avisos de la base se conservan en NOTICE y LICENSES/Apache-2.0.txt.
El código nuevo/modificado se entrega bajo GPL-3.0-only. Cada dependencia conserva su
licencia original.

Esta entrega se guarda con un nombre de versión nuevo, conservando intacta la base
local utilizada para la comparación.
