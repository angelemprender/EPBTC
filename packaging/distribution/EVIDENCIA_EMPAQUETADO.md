# Comprobación de la consolidación CP51 · 31 de diciembre de 2026

Se ejecutaron siete pruebas del generador, sin instalar ni iniciar EPBTC.
La Wallet utilizada en las pruebas es el DEB real aprobado por el operador,
SHA-256 865c01587551a96cf757ba3d7d0f31450a28c653f5705c3f35a05a4e93748837.
Su ZIP fuente se conserva sin modificación.
El Node utilizado en estos tests es un fixture inerte, no un Node de otra red:
no contiene binarios ejecutables reales ni identidades. Solo se sustituye la
validación de la identidad nativa en esa prueba; se exige la comprobación
real en el equipo del operador al consolidar su DEB original.

| Comprobación | Resultado |
|---|---|
| Wallet real y fuentes aprobadas, hash, versión, arquitectura, dependencia | PASS |
| Payload de Node fixture y manifiesto original | PASS |
| Rechazo de archivo privado/extra | PASS |
| Rechazo de script de instalación no permitido | PASS |
| Rechazo de diferencia del runtime | PASS |
| Rechazo de hash original incorrecto | PASS |
| Generación integral del ZIP, copia exacta, manifiesto, exclusión de archivo personal, no sobrescritura | PASS |

El Node CP51 real, que se generó en Linux Mint con el génesis definitivo,
no está disponible en este entorno. El operador deberá ejecutar
GENERAR_DISTRIBUCION.py para obtener los dos DEB consolidados y el informe
de su verificación real. El script no recompila ni sustituye el Node.
Las pruebas anteriores de Wallet no se repitieron. La recuperación con
saldo cero y los siete controles funcionales anteriores se confirmaron
por el operador. No se ensayó un gasto de la identidad recuperada.
Windows/WSL2 e Internet público permanecen sin comprobar.
