# EPBTC CP35 — incremento 7B
Billetera de referencia y SDK local en ensayo sin valor. Mantiene íntegros el nodo
y explorador CP34 y su identidad de ensayo. No inicia procesos al instalar.
GnuPG local requerido para custodia. Nunca usar sudo ni credenciales definitivas.
```bash
bash EPBTC_PRUEBA_MINT_7B.sh --self-test
# O instalación opcional:
bash EPBTC_PRUEBA_MINT_7B.sh --install
EPB="$HOME/.local/opt/epbtc-rehearsal-7b/epbtc"
N="$HOME/epb7b"
A="$HOME/epb-wallet-test"
"$EPB" init "$N"
"$EPB" wallet create --wallet "$A" --suite 3
"$EPB" wallet address --wallet "$A"
"$EPB" run "$N"
```
En otra terminal, con las mismas variables, consultar saldo, o minar hacia la
dirección de ensayo que mostró la wallet:
```bash
"$EPB" wallet balance --wallet "$A" --node "$N"
"$EPB" wallet mine --node "$N" --to DIRECCION_DE_ENSAYO --count 101
"$EPB" wallet send --wallet "$A" --node "$N" --to OTRA_DIRECCION --amount-polym 100000000 --fee-polym 100000
"$EPB" wallet recover-check --wallet "$A"
"$EPB" explorer sync --node "$N" --db "$HOME/epb7b-index.sqlite"
"$EPB" wallet history --wallet "$A" --db "$HOME/epb7b-index.sqlite"
```
La CLI pide contraseña en terminal, previa confirmación FIRMAR, luego prueba local y
confirmación ENVIAR. Respaldar el directorio de wallet completo, privado y sin
subirlo; no hay frase semilla. El SDK está en wallet/SDK.md. La opción import-role
es exclusivamente para material de ensayo económico de 5A, no autoridad.
El comando anterior `mine` del nodo usa un destino sintético, no la wallet.
No generar génesis definitivo ni usar fondos reales. 7C verifica en red los
envíos entre nodos; 7D evalúa criptografía y migración; 7E se reserva al usuario.
