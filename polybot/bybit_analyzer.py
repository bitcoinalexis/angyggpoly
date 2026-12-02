from datetime import datetime
from typing import Dict, List

import numpy as np
from pybit.unified_trading import HTTP

from . import config
from .utils import safe_print


class BybitAnalyzer:
    def __init__(self, symbol: str = config.BTC_SYMBOL):
        kwargs = {"testnet": False, "timeout": 30}
        if config.BYBIT_API_KEY and config.BYBIT_API_SECRET:
            kwargs["api_key"] = config.BYBIT_API_KEY
            kwargs["api_secret"] = config.BYBIT_API_SECRET
        self.client = HTTP(**kwargs)
        self.symbol = symbol

    def get_current_price(self) -> float:
        try:
            ticker = self.client.get_tickers(category="linear", symbol=self.symbol)
            items = ticker.get("result", {}).get("list", [])
            return float(items[0]["lastPrice"]) if items else 0.0
        except Exception as exc:
            safe_print(f"[WARN] Bybit precio: {exc}")
            return 0.0

    def get_price_at(self, timestamp: int) -> float:
        try:
            klines = self.client.get_kline(
                category="linear",
                symbol=self.symbol,
                interval="1",
                start=timestamp * 1000,
                limit=1,
            )
            items = klines.get("result", {}).get("list", [])
            return float(items[0][1]) if items else 0.0
        except Exception:
            return 0.0

    def get_klines(self, interval: str = "1", limit: int = 15) -> List:
        try:
            klines = self.client.get_kline(
                category="linear", symbol=self.symbol, interval=interval, limit=limit
            )
            return klines.get("result", {}).get("list", [])
        except Exception as exc:
            safe_print(f"[WARN] Bybit klines: {exc}")
            return []

    def get_order_book(self, limit: int = 50) -> Dict:
        try:
            book = self.client.get_orderbook(category="linear", symbol=self.symbol, limit=limit)
            return book.get("result", {})
        except Exception as exc:
            safe_print(f"[WARN] Bybit order book: {exc}")
            return {}

    @staticmethod
    def analyze_momentum(klines: List) -> Dict:
        neutral = {"direction": "NEUTRAL", "strength": 0.5, "score": 50}
        if not klines or len(klines) < 5:
            return neutral
        try:
            closes = [float(k[4]) for k in klines]
            opens = [float(k[1]) for k in klines]
            volumes = [float(k[5]) for k in klines]
            green = sum(1 for o, c in zip(opens, closes) if c > o)
            red = len(closes) - green
            price_change = (closes[0] - closes[-1]) / closes[-1] * 100
            volatility = float(np.std(closes) / np.mean(closes) * 100)
            avg_volume = float(np.mean(volumes))
            volume_ratio = volumes[0] / avg_volume if avg_volume > 0 else 1.0

            if green > red + 2:
                direction, score = "BULLISH", 60 + (green - red) * 5
            elif red > green + 2:
                direction, score = "BEARISH", 40 - (red - green) * 5
            else:
                direction, score = "NEUTRAL", 50

            if price_change > 0.5:
                score += 10
            elif price_change < -0.5:
                score -= 10

            if volume_ratio > 1.5:
                if direction == "BULLISH":
                    score += 5
                elif direction == "BEARISH":
                    score -= 5

            score = max(0, min(100, score))
            return {
                "direction": direction,
                "strength": abs(score - 50) / 50,
                "score": score,
                "green_candles": green,
                "red_candles": red,
                "price_change": price_change,
                "volatility": volatility,
                "volume_ratio": volume_ratio,
            }
        except Exception as exc:
            safe_print(f"[WARN] Momentum: {exc}")
            return neutral

    @staticmethod
    def analyze_order_book(order_book: Dict) -> Dict:
        neutral = {"pressure": "NEUTRAL", "score": 50, "bid_volume": 0, "ask_volume": 0}
        if not order_book:
            return neutral
        try:
            bid_volume = sum(float(b[0]) * float(b[1]) for b in order_book.get("b", []))
            ask_volume = sum(float(a[0]) * float(a[1]) for a in order_book.get("a", []))
            total = bid_volume + ask_volume
            if total == 0:
                return neutral
            ratio = bid_volume / total
            if ratio > 0.55:
                pressure, score = "BUY", 50 + (ratio - 0.5) * 100
            elif ratio < 0.45:
                pressure, score = "SELL", 50 - (0.5 - ratio) * 100
            else:
                pressure, score = "NEUTRAL", 50
            return {
                "pressure": pressure,
                "score": max(0, min(100, score)),
                "bid_volume": bid_volume,
                "ask_volume": ask_volume,
                "bid_ratio": ratio,
            }
        except Exception as exc:
            safe_print(f"[WARN] Order book: {exc}")
            return neutral

    @staticmethod
    def analyze_liquidation_zones(current_price: float, klines: List) -> Dict:
        if not klines or len(klines) < 10 or current_price <= 0:
            return {"risk": "NEUTRAL", "score": 50}
        try:
            highs = [float(k[2]) for k in klines[:10]]
            lows = [float(k[3]) for k in klines[:10]]
            support, resistance = min(lows), max(highs)
            to_support = (current_price - support) / current_price * 100
            to_resistance = (resistance - current_price) / current_price * 100

            if to_support < 0.5:
                risk, score = "LONG_RISK", 40
            elif to_resistance < 0.5:
                risk, score = "SHORT_RISK", 60
            elif to_support < to_resistance:
                risk, score = "SLIGHTLY_BULLISH", 55
            elif to_resistance < to_support:
                risk, score = "SLIGHTLY_BEARISH", 45
            else:
                risk, score = "NEUTRAL", 50

            return {
                "risk": risk,
                "score": score,
                "support": support,
                "resistance": resistance,
                "distance_to_support": to_support,
                "distance_to_resistance": to_resistance,
            }
        except Exception as exc:
            safe_print(f"[WARN] Liquidaciones: {exc}")
            return {"risk": "NEUTRAL", "score": 50}

    @staticmethod
    def analyze_trend(klines: List) -> Dict:
        if not klines or len(klines) < 10:
            return {"trend": "NEUTRAL", "score": 50}
        try:
            closes = [float(k[4]) for k in klines]
            fast = float(np.mean(closes[:5]))
            slow = float(np.mean(closes[:10]))
            price = closes[0]

            if price > fast > slow:
                trend, score = "STRONG_BULLISH", 70
            elif price > fast:
                trend, score = "BULLISH", 60
            elif price < fast < slow:
                trend, score = "STRONG_BEARISH", 30
            elif price < fast:
                trend, score = "BEARISH", 40
            else:
                trend, score = "NEUTRAL", 50

            return {
                "trend": trend,
                "score": score,
                "ema_fast": fast,
                "ema_slow": slow,
                "price_vs_ema": (price - fast) / fast * 100,
            }
        except Exception as exc:
            safe_print(f"[WARN] Tendencia: {exc}")
            return {"trend": "NEUTRAL", "score": 50}

    def get_full_analysis(self) -> Dict:
        try:
            price = self.get_current_price()
            klines_1m = self.get_klines(interval="1", limit=15)
            klines_5m = self.get_klines(interval="5", limit=12)
            return {
                "current_price": price,
                "momentum": self.analyze_momentum(klines_1m),
                "order_book": self.analyze_order_book(self.get_order_book()),
                "liquidations": self.analyze_liquidation_zones(price, klines_5m),
                "trend": self.analyze_trend(klines_5m),
                "timestamp": datetime.now().isoformat(),
            }
        except Exception as exc:
            safe_print(f"[ERROR] Analisis Bybit: {exc}")
            return {}
