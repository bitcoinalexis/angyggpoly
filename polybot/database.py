
# yo personalmente trabajo con DB locales , utilizo https://sqlitebrowser.org/
import sqlite3
import threading
from datetime import datetime
from pathlib import Path
from typing import Dict, Optional

from . import config
from .utils import safe_print, timestamps_utc_local

SCHEMA = """
CREATE TABLE IF NOT EXISTS predictions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp TEXT,
    market_id TEXT,
    market_slug TEXT,
    question TEXT,
    up_chance REAL,
    btc_price REAL,
    strike_price REAL,
    price_diff REAL,
    my_pred REAL,
    signal TEXT
);
CREATE TABLE IF NOT EXISTS executed_trades (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp_utc TEXT NOT NULL,
    timestamp_local TEXT NOT NULL,
    account TEXT NOT NULL,
    wallet TEXT NOT NULL,
    market_id TEXT NOT NULL,
    market_slug TEXT,
    market_question TEXT,
    signal_type TEXT NOT NULL,
    direction TEXT NOT NULL,
    amount_usd REAL NOT NULL,
    shares REAL,
    price REAL,
    order_id TEXT,
    token_id TEXT,
    status TEXT DEFAULT 'executed'
);
CREATE INDEX IF NOT EXISTS idx_pred_slug ON predictions(market_slug);
CREATE INDEX IF NOT EXISTS idx_trades_wallet_slug ON executed_trades(wallet, market_slug);
"""


class Database:
    def __init__(self, path: Path = config.DB_PATH):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self.conn = sqlite3.connect(str(self.path), check_same_thread=False)
        self.conn.executescript(SCHEMA)
        self.conn.commit()

    def _execute(self, sql: str, params: tuple = ()) -> Optional[sqlite3.Cursor]:
        try:
            with self._lock:
                cursor = self.conn.execute(sql, params)
                self.conn.commit()
                return cursor
        except sqlite3.Error as exc:
            safe_print(f"[DB] Error: {exc}")
            return None

    def log_prediction(self, market_id, market_slug, question, up_pct, btc_price,
                       strike_price, diff, my_pred, signal) -> None:
        self._execute(
            "INSERT INTO predictions (timestamp, market_id, market_slug, question, up_chance, "
            "btc_price, strike_price, price_diff, my_pred, signal) VALUES (?,?,?,?,?,?,?,?,?,?)",
            (datetime.now().isoformat(), market_id, market_slug, question, up_pct,
             btc_price, strike_price, diff, my_pred, signal),
        )

    def log_round_closed(self, slug: str) -> None:
        self._execute(
            "INSERT INTO predictions (timestamp, market_slug, signal) VALUES (?,?,?)",
            (datetime.now().isoformat(), slug, "ROUND CLOSED"),
        )

    def wallet_traded_slug(self, wallet: str, slug: str) -> bool:
        cursor = self._execute(
            "SELECT 1 FROM executed_trades WHERE wallet = ? AND market_slug = ? LIMIT 1",
            (wallet.lower(), slug),
        )
        return bool(cursor and cursor.fetchone())

    def save_trade(self, account: str, wallet: str, market: Dict, market_id: str, signal_type: str,
                   direction: str, amount_usd: float, shares: float, price: float,
                   order_id: str, token_id: str) -> None:
        ts_utc, ts_local = timestamps_utc_local()
        self._execute(
            "INSERT INTO executed_trades (timestamp_utc, timestamp_local, account, wallet, market_id, "
            "market_slug, market_question, signal_type, direction, amount_usd, shares, price, "
            "order_id, token_id, status) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (ts_utc, ts_local, account, wallet.lower(), market_id, market.get("slug", ""),
             market.get("question", ""), signal_type, direction, amount_usd, shares, price,
             order_id, token_id, "executed"),
        )
