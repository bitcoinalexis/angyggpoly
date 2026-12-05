"""Ensayos de auditoría con dos instancias del trader y SQLite real, sin red."""
import os
import socket
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from datetime import datetime, timezone
from pathlib import Path
from threading import Barrier
from types import SimpleNamespace
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
os.environ["PYTHON_DOTENV_DISABLED"] = "1"
os.environ["TRADING_ENABLED"] = "false"

from polybot import config
from main import main
from polybot.database import Database
from polybot.monitor import PolymarketMonitor
from polybot.polymarket_api import PolymarketData
from polybot.trader import PolymarketTrader
from requests.exceptions import Timeout


class Integracion(unittest.TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.stack.enter_context(patch.object(socket.socket, "connect", side_effect=AssertionError("red")))
        self.stack.enter_context(patch.multiple(
            config, TRADING_ENABLED=False, BLOCKED_TRADING_WINDOWS=[], LOCAL_TIMEZONE="UTC",
            MARKET_TIMEZONE="UTC", TRADE_COOLDOWN_SECONDS=60, MAX_ROUND_AGE_MINUTES=14,
        ))
        directory = self.stack.enter_context(tempfile.TemporaryDirectory())
        self.path = Path(directory) / "ensayo.db"
        self.market = {
            "slug": "btc-demo-900", "clobTokenIds": ["uno", "dos"],
            "eventStartTime": datetime.now(timezone.utc).isoformat(),
            "orderPriceMinTickSize": "0.01",
        }

    def instancia(self, identificador, barrera=None):
        db = Database(self.path)
        self.stack.callback(db.conn.close)
        trader = PolymarketTrader(db)
        cliente = Mock()
        cliente.get_price.return_value = {"price": "0.50"}

        def enviar(**kwargs):
            if barrera:
                barrera.wait(timeout=5)
            return {"orderID": identificador, "makingAmount": "5", "takingAmount": "10"}

        cliente.create_and_post_market_order.side_effect = enviar
        trader.accounts = [SimpleNamespace(
            signer="cuenta-ficticia", funder="funder-ficticio", name="demo", disabled=False,
            balance=lambda: 20, signature_types=[1], client=lambda _: cliente,
        )]
        return trader, cliente

    def test_reinicio_despues_de_confirmacion_durable(self):
        primero, _ = self.instancia("orden-a")
        self.assertTrue(primero.execute_signal("STRONG_UP", self.market, 5))
        segundo, cliente = self.instancia("orden-b")
        self.assertFalse(segundo.execute_signal("STRONG_UP", self.market, 5))
        cliente.create_and_post_market_order.assert_not_called()

    def test_dos_instancias_guardan_dos_ordenes_para_la_misma_cuenta_y_ronda(self):
        encuentro = Barrier(2)
        instancias = [self.instancia(nombre, encuentro)[0] for nombre in ["a", "b"]]
        with ThreadPoolExecutor(max_workers=2) as executor:
            resultados = [executor.submit(t.execute_signal, "STRONG_UP", self.market, 5)
                          for t in instancias]
            self.assertEqual([r.result(timeout=10) for r in resultados], [True, True])
        filas = instancias[0].db.conn.execute(
            "SELECT COUNT(*), COUNT(DISTINCT wallet), COUNT(DISTINCT market_slug), SUM(amount_usd)"
            " FROM executed_trades"
        ).fetchone()
        self.assertEqual(filas, (2, 1, 1, 10))

    def test_zona_local_invalida_falla_despues_de_dos_envios(self):
        trader, cliente = self.instancia("aceptada")
        with patch.object(config, "LOCAL_TIMEZONE", "Zona/Inexistente"):
            for _ in range(2):
                self.assertFalse(trader.execute_signal("STRONG_UP", self.market, 5))
        self.assertEqual(cliente.create_and_post_market_order.call_count, 2)
        self.assertEqual(trader.db.conn.execute("SELECT COUNT(*) FROM executed_trades").fetchone()[0], 0)

    def test_tick_sin_midpoint_no_intenta_comprar(self):
        monitor = object.__new__(PolymarketMonitor)
        monitor.current_slug = self.market["slug"]
        monitor.data = Mock()
        monitor.trader = Mock()
        monitor.data.get_live_market.return_value = self.market
        monitor.data.get_midpoint.return_value = None
        monitor._tick()
        monitor.trader.execute_signal.assert_not_called()

    def test_discover_con_ocho_timeouts_termina_normalmente(self):
        datos = PolymarketData()
        datos.session.get = Mock(side_effect=Timeout("ensayo local"))
        self.stack.enter_context(patch("polybot.monitor.PolymarketData", return_value=datos))
        self.stack.enter_context(patch("polybot.monitor.BybitAnalyzer"))
        db = Database(self.path)
        self.stack.callback(db.conn.close)
        self.stack.enter_context(patch("polybot.monitor.Database", return_value=db))
        self.stack.enter_context(patch.object(sys, "argv", ["main.py", "--mode", "discover"]))
        self.assertIsNone(main())
        self.assertEqual(datos.session.get.call_count, 8)


if __name__ == "__main__":
    unittest.main(verbosity=2)
