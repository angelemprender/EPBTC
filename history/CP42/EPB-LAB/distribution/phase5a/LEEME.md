# EPBTC — incremento 5A

Herramienta local y sin red, para preparar credenciales de una futura identidad de génesis; no es wallet de producción. No enviar fondos. Roles 01 y 02 son los destinatarios económicos; rol 03 es la autoridad de designación, no recibe recompensa. La suite 3 (Ed25519 + ML-DSA-87) conserva el esquema candidato CP22. Ninguno de los scripts se debe emplear en Bitcoin o en la cadena regtest de CP23. Las pruebas de posesión de 5A comprometen rol, identificador de ceremonia, perfil económico ratificado, ambas claves y script de recompensa; **no sustituyen la prueba de posesión que habrá que firmar sobre el perfil y estado exactos del futuro génesis**.

- Prueba desechable, sin contraseñas manuales: python3 ceremony.py test
- Generación local explícita (solo cuando se decida comenzar una ceremonia): python3 ceremony.py create --out /ruta/local/nueva
- Comprobación de recuperación: python3 ceremony.py recover-check --out /ruta/local/ceremonia

Requiere Linux x86_64, Python 3 y GnuPG (gpg, gpgconf). Sin Docker, KVM o conexión externa. Las bóvedas GnuPG AES256 se crean en archivos separados, modo 0600, dentro de directorio de usuario 0700. La contraseña se solicita localmente, no se pasa por argumentos ni se registra. El sobre binario de claves privadas va por pipe directo a GnuPG; no se guarda en disco sin cifrar. La copia de seguridad de cada bóveda y su contraseña se prepara por separado en un entorno de confianza. Las contraseñas entran en la memoria del wrapper Python: no se garantiza borrado de todas las copias en memoria, ni seguridad de un host comprometido, ni protección de un dispositivo sin respaldo. No usar herramientas de desarrollo para custodiar fondos. No enviar bóvedas, contraseñas, semillas ni archivos de recuperación. El único archivo de exportación de credenciales es EPBTC_CREDENCIALES_PUBLICAS.json y es material público, no un génesis final.

El modo test genera y descarta credenciales aleatorias sin valor; el ZIP de resultados no contiene claves ni contraseñas. No reutilizar material de test. Crear una ceremonia real requiere decisión deliberada y ejecutar localmente el comando create; el desarrollo no crea secretos de producción.

Fuentes y parches correspondientes incluidos en CP26; licencia GPL-3.0-only del sidecar, fuentes BPQA fijadas, conservar avisos. Véase el checkpoint completo para reconstrucción.
