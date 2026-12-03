"""Reproduce observaciones de la auditoría, sin red ni claves."""
import os
import socket
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root))
os.environ["TRADING_ENABLED"] = "false"
os.environ["PYTHON_DOTENV_DISABLED"] = "1"
def offline(*args, **kwargs):
    raise AssertionError("Conexión inesperada")
socket.socket.connect = offline
from polybot import config, trader
from polybot.database import Database
from polybot.monitor import PolymarketMonitor
from polybot.polymarket_api import PolymarketData
from polybot.strategy import extract_target_price

for source in [root / "main.py", *sorted((root / "polybot").glob("*.py"))]:
    compile(source.read_bytes(), str(source), "exec")
assert trader.TRADING_LIBS_AVAILABLE
db = Database(":memory:")
bot = trader.PolymarketTrader(db)
market = {"slug": "demo-123", "clobTokenIds": ["DOWN_TOKEN", "UP_TOKEN"],
          "outcomes": ["Down", "Up"], "orderPriceMinTickSize": "0.01"}
future = datetime.now(timezone.utc) + timedelta(minutes=10)
assert bot.is_round_new_enough({"eventStartTime": future.isoformat()})
assert bot._token_for_signal(market, "STRONG_UP")[0] == "DOWN_TOKEN"
assert extract_target_price("Reference record 987654") == 987654
api = object.__new__(PolymarketData)
api.get_market_by_slug = Mock(side_effect=[{"closed": True}, None])
assert api.get_live_market()["closed"]

client = Mock()
account = SimpleNamespace(disabled=False, signer="signer", name="demo",
                          balance=lambda: 10, signature_types=[1], client=lambda _: client)
def execute(response):
    client.get_price.return_value = {"price": "0.5"}
    client.create_and_post_market_order.return_value = response
    return bot._execute_account(account, market, "STRONG_UP", "token", "UP", 5)
assert execute({"orderID": "demo1", "status": "delayed"})
assert db.conn.execute("select amount_usd,shares,status from executed_trades").fetchone() == (5,10,"executed")
args = client.create_and_post_market_order.call_args.kwargs
assert args["order_args"].order_type == "FOK" and args["order_type"] == "FAK"
market["slug"] = "demo-456"
assert execute({"orderID":"demo2","makingAmount":"2","takingAmount":"4"})
assert db.conn.execute("select amount_usd,shares,price from executed_trades where order_id='demo2'").fetchone() == (5,4,.5)
db.conn.close()
assert execute({"orderID": "demo3"})
assert execute({"orderID": "demo4"})
with patch.multiple(config,CLOB_API_KEY="demo",CLOB_API_SECRET="demo",CLOB_API_PASSPHRASE="example-pass"):
    assert trader._env_creds().api_passphrase != "example-pass"
with patch.object(config,"DB_PATH",Path(":memory:")), patch("polybot.monitor.Database",side_effect=lambda: Database(":memory:")):
    monitor = PolymarketMonitor(with_trader=False)
    assert not monitor.trading_active
    monitor.data.discover_markets = Mock(return_value=[])
    assert monitor.run_discovery() == []
    monitor.db.conn.close()
print("Comprobaciones locales completadas")
