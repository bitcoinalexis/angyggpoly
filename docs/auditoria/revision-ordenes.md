# Segunda revisión de ejecución, cuentas y persistencia

Commit `bd76d71d05718b0c0a5571fbfad1178b71276cc851160fcb8ed08d41c03e74fc`. Se recorrieron inicialización, selección de cuenta, autenticación, balance, selección de token, firma, publicación, respuesta y persistencia. La revisión incluye `polybot/trader.py`, `database.py` y sus contratos con `config.py`, `utils.py`, `monitor.py`, los manuales y el SDK instalado `py-clob-client-v2 1.2.2`.

## Resultados nuevos o ampliados

| Ref. | Prioridad | Camino observado | Evidencia y criterio de corrección |
|---|---|---|---|
| O1 | Alta | Una zona local errónea permite repetir compras. `config.py:92`, `utils.py:61–65`, `database.py:93`, `trader.py:244–258,288–291`. El formato de hora local se resuelve después de recibir el ID. La excepción devuelve fallo antes de escribir la orden y antes de marcar el cooldown del trader. | T1 reprodujo dos envíos de la misma cuenta/ronda sin ninguna fila. En el monitor completo, el cooldown de señal aplazaría el segundo intento. Validar ambas zonas al arranque, conservar el acuse con UTC y conciliar cualquier fallo posterior al envío. Variante confirmada del problema A2. |
| O2 | Alta condicional | El control de edad ocurre una sola vez antes de todas las operaciones de balance, inicialización del cliente y publicación de todas las cuentas. `trader.py:234–245,275–286`. Incluso una ronda válida al inicio puede caducar antes de la compra de MAIN o SECONDARY. | T2 presentó edad válida y avanzó el reloj dentro de la lectura de saldo. El cliente simulado recibió una orden a los 901 s de una ronda de 900 s. La aceptación por el exchange queda sin medir. Verificar tiempo y frescura por cuenta justo antes del envío con margen para latencia. Amplía A3. |
| O3 | Alta | Dos instancias que comparten SQLite superan la consulta de duplicado antes de que exista una fila. El bloqueo pertenece a cada instancia y la BD solo define un índice ordinario. `database.py:44–45,53,83–100`, `trader.py:230–251`. | T3 coordinó dos instancias y conexiones independientes sobre un fichero temporal. Ambas pasaron por `execute_signal` y terminaron con dos envíos y dos filas para el mismo signer y slug. Reproduce el intercalado real en un único proceso con dos hilos. La prueba previa de A2 cubría una conexión cerrada. Verificar reserva única antes de enviar y recuperación tras resultado incierto. |
| O4 | Media | SECONDARY intenta firmas 1, 2 y 3, pero consulta el saldo exclusivamente con el tipo inicial. Si ese saldo queda por debajo del importe, retorna antes de probar otros tipos. `trader.py:87–95,114–120,234–240`. En el SDK `client.py:699–705`, la petición de balance lleva el tipo de firma del constructor. | T4 configuró respuestas de saldo diferentes por tipo. La consulta por tipo contó 1, 0 y 0 y se omitió la operación. Depende de que las respuestas del servicio difieran por tipo. Resolver explícitamente el tipo configurado y consultar saldo con el mismo cliente que va a comprar. |
| O5 | Media condicional | En `trader.py:64–66,75–81,101–120`, un funder igual al signer cambia la configuración a EOA. Omitir el funder secundario produce el mismo cambio. Una combinación mal configurada MAIN de tipo 0 y funder distinto conserva ese funder para los mensajes pero pasa `None` al SDK. El builder elige entonces la dirección firmante (`order_builder/builder.py:62`). | El mecanismo está confirmado en código. Según fondos y admisión por el servicio, puede fallar o utilizar la identidad EOA donde el operador esperaba su cuenta proxy. Validar coherencia antes de construir la cuenta, mostrar la identidad efectiva y guardar signer y funder por separado. |
| O6 | Media condicional | `trader.py:189–195` fuerza `neg_risk=False` si Gamma omite ese campo y convierte cualquier cadena no vacía en verdadero, incluida la cadena «false». En el SDK `client.py:832–838`, para las versiones anteriores a v3, una opción explícita sustituye la consulta propia del CLOB. | Una respuesta parcial o con tipo diferente puede seleccionar parámetros de firma equivocados en mercados de riesgo negativo. La presencia de este caso en BTC 15 m queda sin comprobar. Mantener el estado desconocido, validar tipos y resolver desde la ficha del token antes de comprar. |
| O7 | Media condicional | El bot compara el saldo con el importe nominal y entrega `MarketOrderArgs` sin trasladar el saldo (`trader.py:205–208,234–237`). El SDK instalado solo ejecuta el ajuste por comisiones si recibe saldo en ese argumento (`client.py:822–829`, `fees.py:22–42`). | Con saldo justo y comisiones aplicables se omite el ajuste que ofrece el SDK y la solicitud puede exceder el poder de compra. Código revisado, sin liquidación real. Probar mercado con comisión y saldo en el límite. |
| O8 | Baja | `trader.py:129,270–272,288–290` retiene cada ronda comprada en un conjunto durante toda la ejecución aunque el historial ya está en SQLite. | El consumo crece con las rondas ejecutadas. Definir la retención de esta caché tras corregir la barrera durable. No se midió agotamiento de memoria. |

## Contraste con la primera revisión

A1, A2, A3, A5, M1–M4 de la auditoría inicial conservan fundamento. Se confirmó que el SDK copia literalmente la passphrase y que compara FOK/FAK al valorar la liquidez. Para M2, el SDK calcula un precio para firmar. El riesgo es que el bot carece de un tope económico vinculado a su propia señal. Para `tick_size`, el SDK 1.2.2 sigue consultando y verificando el mínimo (`client.py:1187–1195`), por lo que el valor de respaldo del bot no elimina esa comprobación. Las consultas a SQLite usan parámetros. El secreto de firma se pasa a la construcción local del SDK. La inspección de esos caminos no mostró una transferencia explícita de la clave privada en el repositorio.

## Evidencia local reproducible

En Windows con Python 3.14.7, SQLite y los paquetes del entorno de auditoría, se ejecutó el bloque siguiente desde la raíz del clon mediante `python -B -` por entrada estándar. El cliente de órdenes es simulado, el reloj es controlado y los sockets de conexión están bloqueados. Los casos T1, T2, T3 y T4 cumplieron todas sus aserciones. Las funciones del trader y las operaciones SQLite son las del commit auditado.

```python
import os, socket, sqlite3, tempfile, threading
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import Mock, patch
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
os.environ.update(TRADING_ENABLED="false", PYTHON_DOTENV_DISABLED="1")
def offline(*args, **kwargs): raise AssertionError("network")
socket.socket.connect=offline
from polybot import trader as t
from polybot.database import Database
from polybot import config
from polybot.trader import TradingAccount, PolymarketTrader as Trader
from py_clob_client_v2.order_builder.builder import OrderBuilder
clock=[1_800_000_000.]
start=clock[0]
market=dict(slug="demo-1800000000", eventStartTime=datetime.fromtimestamp(start,timezone.utc).isoformat(),clobTokenIds=["u","d"],orderPriceMinTickSize="0.01")
def fake(name="test", signatures=(1,), balance=10):
    client=Mock()
    client.get_price.return_value={"price":"0.5"}
    client.create_and_post_market_order.return_value={"orderID":name,"makingAmount":"5","takingAmount":"10"}
    return NS(name=name,signer="wallet",funder="funder",disabled=False,signature_types=list(signatures),balance=lambda:balance,client=lambda typ:client),client
def runner(db,account):
    tr=Trader(db); tr.accounts=[account]; return tr
def run_cases():
    db=Database(":memory:")
    account,client=fake()
    tr=runner(db,account)
    with patch.object(config,"LOCAL_TIMEZONE","invalid/local-demo"):
        assert not tr.execute_signal("STRONG_UP",market)
        assert not tr.execute_signal("STRONG_UP",market)
    assert client.create_and_post_market_order.call_count==2
    assert db.conn.execute("select count(*) from executed_trades").fetchone()==(0,)
    print("T1-invalid-zone posts=2 rows=0")
    def late():
        clock[0]=start+901
        return 10
    account.balance=late
    assert tr.execute_signal("STRONG_UP",market)
    assert client.create_and_post_market_order.call_count==3
    print("T2-expiry elapsed at POST=901s")
    db.conn.close()
    clock[0]=start
    with tempfile.TemporaryDirectory() as folder:
        path=Path(folder)/"test.db"
        a=Database(path); b=Database(path)
        gate=threading.Barrier(2)
        def bal(): gate.wait(timeout=4); return 10
        x,cx=fake("A"); y,cy=fake("B")
        x.balance=y.balance=bal
        tx=runner(a,x); ty=runner(b,y)
        with ThreadPoolExecutor(2) as pool:
            futures=[pool.submit(worker.execute_signal,"STRONG_UP",market) for worker in (tx,ty)]
            assert [f.result() for f in futures]==[True,True]
        assert a.conn.execute("select count(*) from executed_trades").fetchone()==(2,)
        assert cx.create_and_post_market_order.call_count==cy.create_and_post_market_order.call_count==1
        a.conn.close();b.conn.close()
        print("T3-same wallet/round 2 connections, posts=2 rows=2")
    db=Database(":memory:")
    a=object.__new__(TradingAccount)
    a.name="secondary";a.signer="s";a.funder="f";a.disabled=False;a.signature_types=[1,2,3]
    clients={k:Mock() for k in a.signature_types}
    a.client=clients.__getitem__
    for key,client in clients.items():
        client.get_balance_allowance.return_value={"balance":"0" if key==1 else "10000000"}
    assert not runner(db,a).execute_signal("STRONG_UP",market)
    assert [c.get_balance_allowance.call_count for c in clients.values()]==[1,0,0]
    print("T4-secondary balances queried by type=1,0,0")
    db.conn.close()
with patch.object(config,"TRADING_ENABLED",False),patch.object(config,"BLOCKED_TRADING_WINDOWS",[]),patch.object(config,"MAX_ROUND_AGE_MINUTES",14),patch.object(t.time,"time",lambda:clock[0]):
    run_cases()
```

Los importes y el tiempo de los casos son ficticios. T1 y T2 aíslan el método público del trader. T3 usa dos conexiones de SQLite en un proceso y comprueba el intercalado que permite el duplicado. T4 caracteriza el control del cliente, sin asumir que todos los tipos devuelvan esos saldos en una cuenta real.
