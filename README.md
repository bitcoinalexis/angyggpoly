

Firma: @angylabs @bitcoinalexis https://x.com/AngyLabs

Hola espero disfrutes este bot, este proyecto inicio en 25 de enero del 2026, 16:54 PM fue un año difícil en mi vida personal, para distraerme un poco, le ayudaba a mi mente hacer este bot fue mi refugio le dedique muchas horas y madrugadas, algunas lagrimas, y perder algo de dinero jaja, hacerlo distraía mi mente ...

Actualmente gano $20 USD al día de estos bots, hoy te lo comparto, por qué si estas a qui, es por que te interesa el tema, a veces nos sentimos estancados, que no estamos avanzando en nuestras creaciones es difícil, pero si alguien nos da un empujón una herramienta nos invita a seguir adelante... yo lo encontré algunas respuestas en libros de estadística y algunos de física.

Me gusta mucho la historia de Prometeo: Prometeo es el titán que creó o moldeó a la humanidad y le robó el fuego a los dioses para impulsarla al progreso, enfrentando un severo castigo de Zeus.

En el judaísmo hay un término que me enamoró: Tikkun olam (en hebreo: תיקון עולם) es un concepto del judaísmo que se traduce generalmente como «reparar el mundo» o «perfeccionar el mundo».

Cuentas que puedes auditar y revisar en Polymarket: za12, palantir1, angytest, odinangy - todas las cuentas de Polymarket en la bio traen "angylabs".

Lo que tendrás que hacer en un futuro es ir actualizando el SDK si Polymarket lo actualiza. https://docs.polymarket.com/

> Este bot no es un instrumento de inversión, Polymarket no es un sitio para invertir la hipoteca de tu casa, debes recordar que Polymarket es una plataforma de predicciones (apuestas), solo opera con dinero que no vas a necesitar y estas dispuesto a perder.

¿Tienes dudas o te gustaría ser colaborador del repositorio? Te puedes unir a la comunidad de Telegram: https://t.me/+if5QgjMlfFtkNjkx

1, Diciembre, 2025, 23:39 PM Alexis Aguirre Te quiere

Si deseas hacer una pequeña donación para seguir apoyando el proyecto 
bc1qx7nwzs4q8uvmrckqqzj4tevpjhala9mjlgxvhz
---

## Resultados

![Resultado 1](imagenes/resultado-1.png)

![Resultado 2](imagenes/resultado-2.png)

![Resultado 3](imagenes/resultado-3.png)

---

# PolyBot - Guía de instalación completa

Bot que monitorea en tiempo real los mercados "Bitcoin Up or Down" de 15 minutos en Polymarket,
cruza el precio de BTC en Bybit contra el precio de apertura de la ronda (strike) y, cuando se
cumplen las condiciones de señal, ejecuta órdenes de mercado (FAK) en el CLOB V2 de Polymarket.

> AVISO: este software opera con dinero real. Úsalo bajo tu propio riesgo. Prueba primero con
> `TRADING_ENABLED=false` (modo solo señales) y con montos pequeños.

---

## ACTUALIZACIÓN 04-DICIEMBRE-2026
Usuarios reportan la siguiente falla: firma FOK
¿Por qué falla?

Tu bot está usando órdenes FOK (Fill-Or-Kill) que exigen ejecución instantánea y completa. Si no hay vendedores dispuestos a vender exactamente a ese precio en este momento, la orden se cancela.

En este mercado específico:

"No" tiene 98.4% de probabilidad → casi certeza
El precio es $0.9840 → muy cerca de $1.00
Ganancia potencial: solo $0.08 por cada $5 (1.6%)
Hay poca liquidez en ese lado porque casi nadie quiere vender algo casi seguro
Soluciones
1️⃣ Cambiar el tipo de orden (Recomendado)

Modifica tu código para usar GTC (Good-Till-Cancelled) en lugar de FOK:

## Índice

1. Requisitos
2. Crear la cuenta en Polymarket
3. Tipos de billetera y tipos de firma (SIGNATURE_TYPE)
4. Opción A: Billetera Magic (correo electrónico)
5. Opción B: Billetera externa (ejemplo Phantom Wallet)
6. Diferencias entre Magic y Phantom
7. Fondear la cuenta (pUSD) y aprobaciones
8. Instalar Python y dependencias
9. SQLite (base de datos)
10. Credenciales CLOB (API Key, Secret, Passphrase)
11. Configurar el archivo .env
12. Ejecutar el bot
13. Seguridad
14. Solución de problemas

---

## 1. Requisitos

- Windows, macOS o Linux.
- Python 3.10 o superior.
- Una cuenta en https://polymarket.com con fondos.
- Conexión estable a internet (el bot consulta precios cada 0.3 segundos por defecto).
- Opcional: cuenta de Bybit. Los datos que usa el bot son públicos, las API keys de Bybit
  no son obligatorias.

---

## 2. Crear la cuenta en Polymarket

1. Entra a https://polymarket.com y pulsa **Sign Up / Log In**.
2. Elige el método de acceso:
   - **Correo electrónico o Google** -> se crea una billetera administrada por Magic (ver sección 4).
   - **Billetera externa** (Phantom, MetaMask, Rabby, etc.) -> ver sección 5.
3. Completa el registro (nombre de usuario, términos y condiciones).
4. Abre el **menú de perfil**: ahí aparece la **dirección de tu cuenta en Polymarket**
   (formato `0x...`, 42 caracteres). Esa dirección es el **FUNDER**: donde realmente
   están tus fondos. Cópiala, la necesitarás en el `.env`.

Importante: el FUNDER (la billetera de Polymarket) casi nunca es la misma dirección que tu
llave privada (el SIGNER). El signer solo firma; el funder guarda el dinero.

---

## 3. Tipos de billetera y tipos de firma (SIGNATURE_TYPE)

Polymarket identifica cada cuenta con un tipo de billetera. El bot necesita saberlo para firmar
correctamente las órdenes:

| SIGNATURE_TYPE | Nombre          | Cuándo se usa                                                                 |
|----------------|-----------------|-------------------------------------------------------------------------------|
| 0              | EOA             | Billetera normal usada directamente, sin billetera inteligente de Polymarket. Solo funciona si la dirección está en la lista permitida (allowlist) de Polymarket. Requiere POL para gas. |
| 1              | POLY_PROXY      | Cuentas creadas con **correo electrónico (Magic) o Google** (tipo legado).     |
| 2              | GNOSIS_SAFE     | Cuentas creadas conectando una **billetera externa** (MetaMask, Rabby, Phantom...) (tipo legado). |
| 3              | DEPOSIT_WALLET  | Billetera inteligente **por defecto para cuentas creadas a partir del 4 de mayo de 2026**. |

Reglas prácticas:

- Cuenta creada con correo antes del 4 de mayo de 2026 -> `SIGNATURE_TYPE=1`.
- Cuenta creada con Phantom/MetaMask antes del 4 de mayo de 2026 -> `SIGNATURE_TYPE=2`.
- Cuenta creada desde el 4 de mayo de 2026 (cualquier método) -> `SIGNATURE_TYPE=3`.
- Si no estás seguro: prueba 1, luego 2, luego 3. Un error `invalid signature` indica
  tipo incorrecto o FUNDER incorrecto.
- La cuenta secundaria (`POLYMARKET_PRIVATE_KEY_2`) prueba automáticamente los tipos 1, 2 y 3.

---

## 4. Opción A: Billetera Magic (correo electrónico)

### Qué es

Cuando te registras con correo, Polymarket usa **Magic** para generar una llave privada
asociada a tu email. Tú no instalas ninguna extensión: inicias sesión con un código o enlace
que llega a tu correo. Sobre esa llave Polymarket despliega una billetera inteligente
(la dirección que ves en tu perfil), que es la que guarda los fondos.

- SIGNER = dirección derivada de la llave Magic (no la ves normalmente).
- FUNDER = dirección mostrada en el perfil de Polymarket.

### Paso a paso

1. En polymarket.com elige **Continue with Email**, escribe tu correo y confirma el código
   o enlace que te llega.
2. Copia la dirección del perfil -> será `POLYMARKET_FUNDER_ADDRESS`.
3. Exporta la llave privada:
   - Ve a **Settings** (Configuración) -> **Export Private Key**.
   - Se abrirá una página segura de Magic (reveal.magic.link). Confirma con tu correo.
   - Copia la llave (formato `0x` + 64 caracteres hexadecimales) -> será
     `POLYMARKET_PRIVATE_KEY`.
   - Si la opción no aparece en tu cuenta, consulta el soporte de Polymarket; sin la llave
     privada el bot no puede firmar.
4. Define el tipo de firma:
   - Cuenta anterior al 4 de mayo de 2026 -> `SIGNATURE_TYPE=1`.
   - Cuenta nueva -> `SIGNATURE_TYPE=3`.

Ejemplo `.env`:

```
POLYMARKET_PRIVATE_KEY=0xLLAVE_EXPORTADA_DE_MAGIC
POLYMARKET_FUNDER_ADDRESS=0xDIRECCION_DEL_PERFIL_POLYMARKET
SIGNATURE_TYPE=1
```

---

## 5. Opción B: Billetera externa (ejemplo Phantom Wallet)

Phantom es multicadena (Solana, Ethereum, Polygon, Base...). Polymarket funciona en
**Polygon**, por lo tanto solo sirve la **cuenta EVM** de Phantom (dirección `0x...`).
La llave de Solana (formato base58, sin `0x`) **NO sirve**.

### Caso B1: Phantom conectado a Polymarket (recomendado)

1. Instala Phantom (extensión o app) y crea/importa una cuenta.
2. En polymarket.com elige **Connect Wallet** -> **Phantom** y firma el mensaje de acceso.
3. Polymarket crea una billetera inteligente vinculada a tu Phantom:
   - Cuenta anterior al 4 de mayo de 2026: Safe (`SIGNATURE_TYPE=2`).
   - Cuenta nueva: Deposit Wallet (`SIGNATURE_TYPE=3`).
4. Copia la dirección del perfil de Polymarket -> `POLYMARKET_FUNDER_ADDRESS`.
   No es la dirección de Phantom.
5. Exporta la llave privada EVM desde Phantom:
   - Phantom -> **Settings** -> **Manage Accounts** -> selecciona la cuenta ->
     **Show Private Key** -> elige la red **Ethereum/Polygon (EVM)**.
   - Introduce tu contraseña y copia la llave. Si no empieza con `0x`, agrégalo al inicio.
   - Esa llave -> `POLYMARKET_PRIVATE_KEY`.

Ejemplo `.env`:

```
POLYMARKET_PRIVATE_KEY=0xLLAVE_EVM_DE_PHANTOM
POLYMARKET_FUNDER_ADDRESS=0xDIRECCION_DEL_PERFIL_POLYMARKET
SIGNATURE_TYPE=2
```

### Caso B2: Phantom como EOA directa (SIGNATURE_TYPE=0)

Aquí no se usa billetera inteligente: la dirección de Phantom firma y además guarda los fondos.

- Solo funciona si Polymarket tiene esa dirección en su **lista permitida (allowlist)**.
- Necesitas **POL** en esa dirección para pagar gas de cada operación en cadena
  (aprobaciones, transferencias, reclamos).
- Debes hacer tú mismo las aprobaciones de pUSD y Conditional Tokens.
- `POLYMARKET_FUNDER_ADDRESS` se deja vacío o igual a la dirección de Phantom.

```
POLYMARKET_PRIVATE_KEY=0xLLAVE_EVM_DE_PHANTOM
POLYMARKET_FUNDER_ADDRESS=
SIGNATURE_TYPE=0
```

---

## 6. Diferencias entre Magic y Phantom

| Concepto                  | Magic (correo)                                   | Phantom conectado (B1)                         | Phantom EOA directa (B2)           |
|---------------------------|--------------------------------------------------|------------------------------------------------|------------------------------------|
| Quién custodia la llave   | Magic, la recuperas exportándola desde Polymarket| Tú, en tu app/extensión Phantom                | Tú, en Phantom                     |
| Inicio de sesión          | Código/enlace al correo                          | Firma con Phantom                              | Firma con Phantom                  |
| Dónde están los fondos    | Billetera de Polymarket (perfil)                 | Billetera de Polymarket (perfil)               | En la misma dirección de Phantom   |
| SIGNER vs FUNDER          | Distintos                                        | Distintos                                      | Iguales                            |
| SIGNATURE_TYPE            | 1 (legado) o 3 (nueva)                           | 2 (legado) o 3 (nueva)                         | 0                                  |
| Gas (POL)                 | No, Polymarket lo cubre                          | No, Polymarket lo cubre                        | Sí, necesitas POL                  |
| Aprobaciones              | Automáticas desde la web                         | Automáticas desde la web                       | Manuales                           |
| Requisito especial        | Exportar la llave                                | Exportar la llave EVM (no la de Solana)        | Estar en la allowlist              |

Error más común: poner como FUNDER la dirección de Phantom cuando la cuenta usa billetera
inteligente. El FUNDER siempre es la dirección que muestra el perfil de Polymarket (excepto en EOA).

---

## 7. Fondear la cuenta (pUSD) y aprobaciones

- El colateral del CLOB V2 es **pUSD** (6 decimales), un token que representa USDC.
  Dirección pUSD en Polygon: `0xC011a7E12a19f7B1f670d46F03B03f3342E82DFB`.
- Deposita desde polymarket.com -> **Deposit**. La web convierte tu USDC a pUSD.
- Las compras requieren aprobación de pUSD para el exchange. **Recomendado:** haz una compra
  manual pequeña en polymarket.com antes de usar el bot; así quedan creadas las aprobaciones.
- El bot consulta el balance con `get_balance_allowance` (pUSD) antes de cada orden.

---

## 8. Instalar Python y dependencias

1. Instala Python 3.10+ desde https://www.python.org/downloads/
   (en Windows marca la casilla **Add Python to PATH**).
2. Abre una terminal en la carpeta del proyecto:

```
cd AngyggpolyGIthub
python -m venv .venv
```

3. Activa el entorno virtual:

```
Windows:      .venv\Scripts\activate
macOS/Linux:  source .venv/bin/activate
```

4. Instala dependencias:

```
pip install -r requirements.txt
```

Paquetes principales: `py-clob-client-v2` (CLOB V2 de Polymarket), `eth-account` (firmas),
`pybit` (precios de Bybit), `numpy`, `requests`, `python-dateutil`, `pytz`, `python-dotenv`.

---

## 9. SQLite (base de datos)

- **No requiere instalación**: `sqlite3` viene incluido con Python.
- El bot crea automáticamente `data/polybot.db` con las tablas:
  - `predictions`: cada lectura (UP %, precio BTC, strike, diferencia, predicción, señal).
  - `executed_trades`: cada orden ejecutada (cuenta, wallet, mercado, dirección, monto,
    shares, precio, order_id).
- La ruta se cambia con `DATA_DIR` o `DB_PATH` en el `.env`.
- Para ver los datos con interfaz gráfica: **DB Browser for SQLite** https://sqlitebrowser.org/
  (Windows: instalador .msi; macOS: `brew install --cask db-browser-for-sqlite`;
  Linux: `sudo apt install sqlitebrowser`).
- Opcional, consola: descarga `sqlite-tools` desde https://sqlite.org/download.html y ejecuta:

```
sqlite3 data/polybot.db "SELECT * FROM executed_trades ORDER BY id DESC LIMIT 10;"
```

---

## 10. Credenciales CLOB (API Key, Secret, Passphrase)

El CLOB usa dos niveles de autenticación:

- **L1**: tu llave privada firma un mensaje EIP-712 ("This message attests that I control the
  given wallet") que demuestra que controlas la billetera.
- **L2**: con esa firma el servidor entrega `apiKey`, `secret` y `passphrase`, que se usan para
  enviar órdenes.
  - Crear: `POST https://clob.polymarket.com/auth/api-key`
  - Derivar (recuperar las existentes): `GET https://clob.polymarket.com/auth/derive-api-key`

### Opción 1: automática (por defecto)

Si dejas vacíos `CLOB_API_KEY`, `CLOB_API_SECRET` y `CLOB_API_PASSPHRASE`, el bot llama a
`create_or_derive_api_key()` al arrancar y las obtiene solo. No necesitas hacer nada más.

### Opción 2: generarlas manualmente

Con el `.env` ya configurado (sección 11), crea un archivo temporal `crear_creds.py` en la
carpeta del proyecto:

```python
from polybot import config
from py_clob_client_v2 import ClobClient

client = ClobClient(
    host=config.CLOB_API_URL,
    chain_id=config.CHAIN_ID,
    key=config.POLYMARKET_PRIVATE_KEY,
    signature_type=config.SIGNATURE_TYPE,
    funder=config.POLYMARKET_FUNDER_ADDRESS or None,
)
creds = client.create_or_derive_api_key()
print("CLOB_API_KEY=" + creds.api_key)
print("CLOB_API_SECRET=" + creds.api_secret)
print("CLOB_API_PASSPHRASE=" + creds.api_passphrase)
```

Ejecuta `python crear_creds.py`, copia las tres líneas al `.env` y **borra el archivo**.

### Opción 3: pedírselo a tu agente de IA (Claude Code, Cursor, Copilot, etc.)

Regla de oro: **nunca pegues tu llave privada en el chat**. El agente debe trabajar con el
`.env` local sin leerlo ni mostrarlo. Prompt sugerido:

```
En este proyecto existe un archivo .env con POLYMARKET_PRIVATE_KEY,
POLYMARKET_FUNDER_ADDRESS y SIGNATURE_TYPE. No leas ni muestres el .env.
Crea un script temporal que use polybot.config y py_clob_client_v2.ClobClient
para llamar a create_or_derive_api_key(), y que escriba CLOB_API_KEY,
CLOB_API_SECRET y CLOB_API_PASSPHRASE directamente dentro del .env
sin imprimirlos en pantalla. Ejecútalo y luego elimina el script.
```

---

## 11. Configurar el archivo .env

1. Copia la plantilla:

```
Windows:      copy .env.example .env
macOS/Linux:  cp .env.example .env
```

2. Completa como mínimo:

```
POLYMARKET_PRIVATE_KEY=0x...
POLYMARKET_FUNDER_ADDRESS=0x...
SIGNATURE_TYPE=1
TRADING_ENABLED=false
TRADE_AMOUNT_USD=5
```

Variables relevantes:

| Variable                       | Descripción                                                     |
|--------------------------------|-----------------------------------------------------------------|
| POLYMARKET_PRIVATE_KEY         | Llave del signer (0x + 64 hex)                                  |
| POLYMARKET_FUNDER_ADDRESS      | Dirección del perfil de Polymarket                              |
| SIGNATURE_TYPE                 | 0, 1, 2 o 3 (sección 3)                                         |
| POLYMARKET_PRIVATE_KEY_2       | Cuenta secundaria opcional                                      |
| POLYMARKET_FUNDER_ADDRESS_2    | Funder de la cuenta secundaria                                  |
| CLOB_API_KEY / SECRET / PASSPHRASE | Opcionales, se derivan solas (sección 10)                   |
| TRADING_ENABLED                | false = solo señales, true = opera                              |
| TRADE_AMOUNT_USD               | Monto por señal en pUSD                                         |
| MAX_ROUND_AGE_MINUTES          | Solo opera si la ronda tiene menos de N minutos                 |
| BLOCKED_TRADING_WINDOWS        | Horarios ET en los que no opera (HH:MM-HH:MM separados por coma)|
| SIGNAL_UP_MIN_PCT / SIGNAL_UP_MIN_DIFF     | Señal UP: probabilidad UP >= X y BTC - strike >= Y |
| SIGNAL_DOWN_MAX_PCT / SIGNAL_DOWN_MAX_DIFF | Señal DOWN: probabilidad UP <= X y BTC - strike <= Y |

El archivo `.env` está en `.gitignore`: **nunca lo subas al repositorio**.

---

## 12. Ejecutar el bot

```
python main.py --mode discover     Lista las rondas BTC 15m cercanas (prueba de conexión)
python main.py                     Monitor en vivo de la ronda activa (y trading si está habilitado)
python main.py --interval 1        Monitor en vivo con lectura cada 1 segundo
python main.py --mode monitor      Vista general de mercados BTC activos
```

Flujo recomendado:

1. `--mode discover` para comprobar conexión.
2. `python main.py` con `TRADING_ENABLED=false` para observar señales.
3. Cambia a `TRADING_ENABLED=true` con un monto pequeño.

Detén el bot con `Ctrl + C`.

---

## 13. Seguridad

- Usa una billetera dedicada solo al bot, con el saldo que estés dispuesto a arriesgar.
- Nunca compartas tu llave privada ni la subas a GitHub, Discord o chats de IA.
- Si una llave se expone, mueve los fondos a una billetera nueva de inmediato.
- Revisa `git status` antes de cada commit y confirma que `.env` y `data/*.db` no aparecen.

---

## 14. Solución de problemas

| Mensaje                                   | Causa probable / solución                                             |
|-------------------------------------------|-----------------------------------------------------------------------|
| `invalid signature`                       | SIGNATURE_TYPE o FUNDER incorrectos. Revisa secciones 3 a 6.          |
| `POLYMARKET_PRIVATE_KEY vacia o invalida` | La llave debe ser `0x` + 64 hex. En Phantom usa la llave EVM.         |
| `Balance pUSD insuficiente`               | Deposita en la dirección del perfil (FUNDER).                         |
| `Falta aprobar colateral`                 | Haz una compra manual pequeña en polymarket.com.                      |
| `Sin liquidez para la orden FAK`          | El libro no tenía liquidez suficiente; la orden se canceló sin llenar.|
| `Horario bloqueado`                       | La ronda cae dentro de BLOCKED_TRADING_WINDOWS.                       |
| `Ronda avanzada`                          | Superó MAX_ROUND_AGE_MINUTES.                                         |
| `[Calc...]` permanente                    | No se obtuvo precio de Bybit o la ronda aún no inicia.                |

Documentación oficial: https://docs.polymarket.com/


Si deseas hacer una pequeña donación para seguir apoyando el proyecto 
bc1qx7nwzs4q8uvmrckqqzj4tevpjhala9mjlgxvhz
