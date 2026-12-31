# Evidencia de actualización EPBTC Wallet (CP51 wallet2)
- 11/11 pruebas de regresión satisfechas.
- 6/6 pruebas nuevas satisfechas (TXT automático, recuperación ES/EN, rechazo de secretos incorrectos, claves de las tres suites verificadas con el firmador nativo, migración segura y persistencia de idioma).
- 3/3 pruebas de interfaz Tk satisfechas (navegación y cambio de idioma, importación TXT y visualización autorizada de claves).
- Se ejecutaron las pruebas sobre el contenido extraído del DEB final. Solo identidades sintéticas, sin transacciones reales.
- La captura del resumen sintético fue inspeccionada visualmente; no se muestran candidato ni altura.
- La prueba gráfica se ejecutó con Xorg aislado y autenticado; no es una instalación en el Linux Mint del usuario.
- El script verifica el DEB incrustado y su versión; prueba --verificar satisfactoria.
- El nodo, los binarios CP51, los datos de cadena y las billeteras del usuario no se modificaron.
- SHA-256 de los binarios originales usados en la prueba:
  - wallet/bin/epb-wallet-rehearsal: f449ceb78f834e7bedfb15aab7988cff73ab4053cbc73d2c05da9ea1f3887371
  - node/bin/epb-policy-verify-lab: 595e282883664d02877359ef53c817d5ccf22aa55fb262cbf23803f6ef67db5c
  - node/bin/epb-tunnel-lab: 4e2bfb74f8349922da9bb095c571faa8178c014841ae23653b398ecc4fc2fbe9

## SHA-256 de instaladores

```
865c01587551a96cf757ba3d7d0f31450a28c653f5705c3f35a05a4e93748837  EPBTC_WALLET_LINUX_FINAL.deb
8a8da836f3361754b8870e22752154d717a0d76c9a6ca2a955a59b6f3b76da08  INSTALAR_EPBTC_WALLET_FINAL.sh
```
