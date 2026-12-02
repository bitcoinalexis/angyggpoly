import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

try:
    from dotenv import load_dotenv

    load_dotenv(BASE_DIR / ".env")
except ImportError:
    pass


def _str(name: str, default: str = "") -> str:
    value = (os.getenv(name) or "").strip()
    return value or default


def _bool(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in ("1", "true", "yes", "on")


def _int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, default))
    except (TypeError, ValueError):
        return default


def _float(name: str, default: float) -> float:
    try:
        return float(os.getenv(name, default))
    except (TypeError, ValueError):
        return default


def _windows(name: str, default: str) -> list:
    raw = _str(name, default)
    result = []
    for chunk in raw.split(","):
        chunk = chunk.strip()
        if "-" in chunk:
            start, end = chunk.split("-", 1)
            result.append((start.strip(), end.strip()))
    return result


GAMMA_API_URL = _str("GAMMA_API_URL", "https://gamma-api.polymarket.com")
CLOB_API_URL = _str("CLOB_API_URL", "https://clob.polymarket.com")
CHAIN_ID = _int("CHAIN_ID", 137)

POLYMARKET_PRIVATE_KEY = _str("POLYMARKET_PRIVATE_KEY")
POLYMARKET_FUNDER_ADDRESS = _str("POLYMARKET_FUNDER_ADDRESS")
SIGNATURE_TYPE = _int("SIGNATURE_TYPE", 1)

POLYMARKET_PRIVATE_KEY_2 = _str("POLYMARKET_PRIVATE_KEY_2") # POR SI DESEAS OPERAR CON 2 CUENTAS  , CONFIGURA A QUI
POLYMARKET_FUNDER_ADDRESS_2 = _str("POLYMARKET_FUNDER_ADDRESS_2") # CONFIGURAR LA 2° CUENTA AQUÍ

CLOB_API_KEY = _str("CLOB_API_KEY") # COLOCA TUS CREDENCIALES DE CLOB API AQUÍ
CLOB_API_SECRET = _str("CLOB_API_SECRET") # COLOCA TUS CREDENCIALES DE CLOB API AQUÍ
CLOB_API_PASSPHRASE = _str("CLOB_API_PASSPHRASE") # COLOCA TUS CREDENCIALES DE CLOB API AQUÍ

BYBIT_API_KEY = _str("BYBIT_API_KEY") # ESTO ES OPCIONAL
BYBIT_API_SECRET = _str("BYBIT_API_SECRET")
BTC_SYMBOL = _str("BTC_SYMBOL", "BTCUSDT")

TRADING_ENABLED = _bool("TRADING_ENABLED", False)
TRADE_AMOUNT_USD = _float("TRADE_AMOUNT_USD", 5.0)
TRADE_COOLDOWN_SECONDS = _int("TRADE_COOLDOWN_SECONDS", 60)
MAX_ROUND_AGE_MINUTES = _float("MAX_ROUND_AGE_MINUTES", 14)
SIGNAL_COOLDOWN_SECONDS = _int("SIGNAL_COOLDOWN_SECONDS", 60)
BLOCKED_TRADING_WINDOWS = _windows(
    "BLOCKED_TRADING_WINDOWS",
    "09:30-09:45,10:00-10:15,13:00-13:15,15:45-16:00,20:15-20:30,00:00-00:15",
)

SIGNAL_UP_MIN_PCT = _float("SIGNAL_UP_MIN_PCT", 96)
SIGNAL_UP_MIN_DIFF = _float("SIGNAL_UP_MIN_DIFF", 470)
SIGNAL_DOWN_MAX_PCT = _float("SIGNAL_DOWN_MAX_PCT", 6)
SIGNAL_DOWN_MAX_DIFF = _float("SIGNAL_DOWN_MAX_DIFF", -370)

ROUND_SECONDS = _int("ROUND_SECONDS", 900)
MARKET_SLUG_PREFIX = _str("MARKET_SLUG_PREFIX", "btc-updown-15m")
ANALYSIS_CACHE_SECONDS = _int("ANALYSIS_CACHE_SECONDS", 15)

DATA_DIR = Path(_str("DATA_DIR", str(BASE_DIR / "data")))
DB_PATH = Path(_str("DB_PATH", str(DATA_DIR / "polybot.db")))

LOCAL_TIMEZONE = _str("LOCAL_TIMEZONE", "America/Mexico_City")
MARKET_TIMEZONE = _str("MARKET_TIMEZONE", "America/New_York")
