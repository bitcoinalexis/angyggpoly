import re
import time
from dataclasses import dataclass
from typing import Dict, Optional, Tuple

from . import config
from .bybit_analyzer import BybitAnalyzer
from .polymarket_api import PolymarketData
from .utils import market_start_timestamp

STRONG_UP = "STRONG_UP"
STRONG_DOWN = "STRONG_DOWN"

SIGNAL_LABELS = {
    STRONG_UP: ("STRONG UP", "BTC 15m Long"),
    STRONG_DOWN: ("STRONG DOWN", "BTC 15m Short"),
}


@dataclass
class Signal:
    kind: str
    label: str
    message: str


def detect_signal(up_pct: float, diff: float) -> Optional[Signal]:
    if up_pct >= config.SIGNAL_UP_MIN_PCT and diff >= config.SIGNAL_UP_MIN_DIFF:
        kind = STRONG_UP
    elif up_pct <= config.SIGNAL_DOWN_MAX_PCT and diff <= config.SIGNAL_DOWN_MAX_DIFF:
        kind = STRONG_DOWN
    else:
        return None
    label, message = SIGNAL_LABELS[kind]
    return Signal(kind, label, message)


def extract_target_price(text: str) -> float:
    if not text:
        return 0.0
    match = re.search(r"Price to Beat[\s:]+\$?([\d,]+\.?\d*)", text, re.IGNORECASE)
    if match:
        try:
            return float(match.group(1).replace(",", ""))
        except ValueError:
            pass
    candidates = []
    for raw in re.findall(r"\$?([\d,]+\.?\d*)", text):
        if not any(c.isdigit() for c in raw):
            continue
        try:
            value = float(raw.replace(",", ""))
        except ValueError:
            continue
        if value > 10000:
            candidates.append(value)
    return candidates[-1] if candidates else 0.0


class PredictionEngine:
    def __init__(self, data: PolymarketData, bybit: Optional[BybitAnalyzer]):
        self.data = data
        self.bybit = bybit
        self._analysis = None
        self._analysis_time = 0.0
        self._strike_cache: Dict[str, float] = {}

    def analysis(self) -> Optional[Dict]:
        if not self.bybit:
            return None
        now = time.time()
        if self._analysis and now - self._analysis_time < config.ANALYSIS_CACHE_SECONDS:
            return self._analysis
        try:
            self._analysis = self.bybit.get_full_analysis()
            self._analysis_time = now
        except Exception:
            pass
        return self._analysis

    def strike_price(self, market: Dict) -> float:
        slug = market.get("slug", "")
        cached = self._strike_cache.get(slug)
        if cached:
            return cached
        text = f"{market.get('description', '')} {market.get('question', '')}"
        strike = extract_target_price(text)
        if strike <= 0 and self.bybit:
            start = market_start_timestamp(market)
            if start and start <= time.time():
                strike = self.bybit.get_price_at(int(start))
        if strike > 0 and slug:
            self._strike_cache = {slug: strike}
        return strike

    def score(self, btc_price: float, strike_price: float, up_token_id: Optional[str]) -> Tuple[float, str]:
        score = 50.0
        reasons = []

        if strike_price > 0:
            score += max(-40.0, min(40.0, (btc_price - strike_price) / 2.0))

        analysis = self.analysis()
        if analysis:
            direction = analysis.get("momentum", {}).get("direction", "NEUTRAL")
            if direction == "BULLISH":
                score += 5
                reasons.append("Bybit Bull")
            elif direction == "BEARISH":
                score -= 5
                reasons.append("Bybit Bear")
            trend = analysis.get("trend", {}).get("trend", "NEUTRAL")
            if "BULLISH" in trend:
                score += 5
            elif "BEARISH" in trend:
                score -= 5

        if up_token_id:
            book = self.data.get_order_book(up_token_id)
            if book:
                bid_vol = sum(float(b["size"]) for b in book.get("bids", [])[:5])
                ask_vol = sum(float(a["size"]) for a in book.get("asks", [])[:5])
                total = bid_vol + ask_vol
                if total > 0:
                    ratio = bid_vol / total
                    if ratio > 0.6:
                        score += 3
                        reasons.append("Poly Buying")
                    elif ratio < 0.4:
                        score -= 3
                        reasons.append("Poly Selling")

        return max(5.0, min(95.0, score)), ",".join(reasons)
