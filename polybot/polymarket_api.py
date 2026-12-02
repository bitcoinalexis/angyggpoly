import time
from typing import Dict, List, Optional

import requests

from . import config
from .utils import safe_print

try:
    from py_clob_client_v2 import ClobClient

    CLOB_AVAILABLE = True
except ImportError:
    ClobClient = None
    CLOB_AVAILABLE = False


class PolymarketData:
    def __init__(self):
        self.gamma_api = config.GAMMA_API_URL
        self.clob_api = config.CLOB_API_URL
        self.session = requests.Session()
        self.clob_client = None
        if CLOB_AVAILABLE:
            try:
                self.clob_client = ClobClient(host=self.clob_api, chain_id=config.CHAIN_ID)
            except Exception as exc:
                safe_print(f"[WARN] ClobClient lectura no disponible: {exc}")
        else:
            safe_print("[WARN] py-clob-client-v2 no instalado, se usara REST.")

    def _get(self, url: str, params: Optional[Dict] = None, timeout: int = 15):
        try:
            response = self.session.get(url, params=params, timeout=timeout)
            if response.status_code == 200:
                return response.json()
        except (requests.RequestException, ValueError):
            pass
        return None

    def slug_for_offset(self, offset: int = 0, now: Optional[int] = None) -> str:
        now = int(now or time.time())
        period = ((now // config.ROUND_SECONDS) + offset) * config.ROUND_SECONDS
        return f"{config.MARKET_SLUG_PREFIX}-{period}"

    def get_market_by_slug(self, slug: str) -> Optional[Dict]:
        return self._get(f"{self.gamma_api}/markets/slug/{slug}")

    def get_live_market(self) -> Optional[Dict]:
        now = int(time.time())
        period_start = (now // config.ROUND_SECONDS) * config.ROUND_SECONDS
        current = self.get_market_by_slug(self.slug_for_offset(0, now))
        seconds_left = period_start + config.ROUND_SECONDS - now
        if current and not current.get("closed", False) and seconds_left > 10:
            return current
        upcoming = self.get_market_by_slug(self.slug_for_offset(1, now))
        return upcoming or current

    def discover_markets(self, back: int = 5, forward: int = 2) -> List[Dict]:
        now = int(time.time())
        markets = []
        for offset in range(-back, forward + 1):
            market = self.get_market_by_slug(self.slug_for_offset(offset, now))
            if market:
                markets.append(market)
        return markets

    def get_active_btc_markets(self, limit: int = 200) -> List[Dict]:
        data = self._get(
            f"{self.gamma_api}/markets",
            params={"active": "true", "closed": "false", "limit": limit},
            timeout=30,
        )
        if not isinstance(data, list):
            return []
        result = []
        for market in data:
            question = (market.get("question") or "").lower()
            slug = (market.get("slug") or "").lower()
            if (
                ("bitcoin" in question and ("up" in question or "down" in question or "beat" in question))
                or ("btc" in question and ("higher" in question or "lower" in question))
                or "updown" in slug
                or "up-down" in slug
            ):
                result.append(market)
        return result

    def get_price(self, token_id: str, side: str = "BUY") -> Optional[float]:
        try:
            if self.clob_client:
                data = self.clob_client.get_price(token_id, side)
            else:
                data = self._get(f"{self.clob_api}/price", {"token_id": token_id, "side": side})
            return float(data["price"]) if data and "price" in data else None
        except Exception:
            return None

    def get_midpoint(self, token_id: str) -> Optional[float]:
        try:
            if self.clob_client:
                data = self.clob_client.get_midpoint(token_id)
            else:
                data = self._get(f"{self.clob_api}/midpoint", {"token_id": token_id})
            return float(data["mid"]) if data and "mid" in data else None
        except Exception:
            return None

    def get_order_book(self, token_id: str) -> Optional[Dict]:
        try:
            if self.clob_client:
                book = self.clob_client.get_order_book(token_id)
            else:
                book = self._get(f"{self.clob_api}/book", {"token_id": token_id})
            if book is None:
                return None
            if not isinstance(book, dict):
                book = {
                    "bids": [vars(b) if not isinstance(b, dict) else b for b in getattr(book, "bids", []) or []],
                    "asks": [vars(a) if not isinstance(a, dict) else a for a in getattr(book, "asks", []) or []],
                }
            return book
        except Exception:
            return None
