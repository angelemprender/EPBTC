# SDK EPBTC v0.1 — 7B, ensayo sin valor
Python 3 (biblioteca estándar), proceso firmador Rust; no FFI. No es SDK de producción.
Los tres perfiles de salida de ensayo ya existen en Core; no se altera el consenso.
Una identidad por billetera, respaldo local de public.json y vault.gpg;
sin frase semilla ni recuperación remota. GnuPG AES-256/S2K y contraseña fuerte.
No compartir el vault, contraseña o directorio de nodos. La restauración exige ambos
archivos y la contraseña. Python y el sistema operativo siguen formando parte
de la frontera de confianza; no se garantiza borrado de memoria ni resistencia a un
host comprometido. El proceso firmador recibe la solicitud canónica, no comprueba
la cadena independiente; el SDK consulta Core y muestra la operación al usuario.
La API es experimental, no congelada hasta completar 7C/7D y el génesis.
No hay soporte móvil, hardware wallet, interfaz gráfica ni red definitiva.

## Integración local
Instalar el paquete 7B. Ejecutar Python con -B para no modificar el árbol verificado.
Agregar el directorio wallet/ a sys.path. El SDK no acepta claves por argumentos
ni llama RPC de Bitcoin externa.
```python
import epbtc_sdk as epb
import wallet
from pathlib import Path
root = Path.home() / "epb-wallet-test"
public = wallet.pub(root)
address = epb.address(epb.public_script(public))
node = epb.Node(Path.home() / "epb7b")
balance = node.balance(public)
# plan = node.plan(public, direccion_de_ensayo, 100000000, 100000)
# Mostrar plan completo y solicitar autorización independiente del usuario.
# signed = epb.sign_plan(plan, callback_firmador_autorizado)
# node.test(plan, signed)
# Solo con confirmación explícita:
# node.broadcast(plan, signed, approved=True)
```
La callback recibe bytes EPB3 por entrada y devuelve cuatro bytestrings:
clave clásica, clave PQ, firma clásica, firma PQ. La implementación de referencia
wallet.unlock utiliza pipe y descifrado GPG. Un tercero puede desarrollar su propia
interfaz o callback, conservando las reglas de consenso. No aceptar una callback
remota de confianza desconocida. Todas las cantidades son enteros Polym (10^8 por EPBTC).
Direcciones de ensayo Bech32m `epbrehearsal`, v2 y programa de 33 bytes.
Los algoritmos disponibles son Ed25519 + ML-DSA-65 (1), SLH-DSA-SHAKE-128f (2)
o ML-DSA-87 (3). La migración de salidas es un envío autorizado a una dirección
de otra suite; no implica modificar firmas o monedas históricas.
Wallet de referencia de nodo local, entradas confirmadas de una identidad,
hasta 16 entradas, hasta 2 salidas, sin RBF, sin cambio HD, comisión explícita,
sin selección avanzada de monedas ni automatización de envío. La política de
la app es más restrictiva que el consenso. El minado directo a una dirección de
prueba no es un minero de producción ni diseño de pool/Stratum.
