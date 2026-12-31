# Estado del proyecto — versión 0.2.0

## Entrega implementada

1. Especificación BPQA/1 con contratos, perfiles, transcripciones y formatos.
2. Armazón Rust con políticas, registro de proveedores y claves de confianza.
3. Firmas reales clásicas, duales y postcuánticas.
4. Dos KEM reales, con interfaces separadas de las firmas.
5. Recarga de políticas, continuidad histórica y rechazo de configuraciones incompletas.
6. Rotación y revocación locales; conservación explícita de claves públicas anteriores.
7. Demostrador completo y aplicaciones de documentos y actualizaciones.
8. Esquemas JSON, vector público y verificación independiente.
9. Licencia GPL-3.0-only y avisos de procedencia y dependencias.

## Límites y trabajos posteriores

- Auditoría externa del protocolo, la composición y las dependencias.
- Integración productiva de custodia de claves y protección de políticas.
- Adaptadores específicos para TLS, archivos cifrados o HSM, según el producto elegido.
- Negociación entre pares y despliegues distribuidos, si fueran necesarios.
- Adopción de la especificación por implementaciones externas.

Estos puntos no están simulados ni anunciados como implementados.
Los resultados de compilación y validación están en docs/VALIDATION.md.
