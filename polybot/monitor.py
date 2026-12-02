import time
from datetime import datetime
from typing import Dict, List

from . import config
from .bybit_analyzer import BybitAnalyzer
from .database import Database
from .polymarket_api import PolymarketData
from .strategy import PredictionEngine, Signal, detect_signal
from .trader import PolymarketTrader
from .utils import market_id_from_slug, parse_json_list, safe_print


def trend_tag(up_pct: float) -> str:
    if up_pct > 55:
        return "[UP+++]"
    if up_pct > 50:
        return "[UP+]"
    if up_pct < 45:
        return "[DN+++]"
    if up_pct < 50:
        return "[DN+]"
    return "[----]"


class PolymarketMonitor:
    def __init__(self, with_trader: bool = True):
        self.data = PolymarketData()
        self.db = Database()
        try:
            self.bybit = BybitAnalyzer()
        except Exception as exc:
            self.bybit = None
            safe_print(f"[WARN] BybitAnalyzer no disponible: {exc}")
        self.engine = PredictionEngine(self.data, self.bybit)
        self.trader = PolymarketTrader(self.db) if with_trader and config.TRADING_ENABLED else None
        self.last_signal_time: Dict[str, float] = {}
        self.current_slug = ""

    @property
    def trading_active(self) -> bool:
        return bool(self.trader and self.trader.enabled)

    def _on_new_round(self, market: Dict) -> None:
        if self.current_slug:
            self.db.log_round_closed(self.current_slug)
        self.current_slug = market.get("slug", "")
        safe_print("\n" + "=" * 60)
        safe_print(f"[NEW ROUND] {market.get('question', 'N/A')}")
        safe_print(f"[INFO] Slug: {self.current_slug}")
        safe_print("=" * 60)

    def _on_signal(self, signal: Signal, market: Dict) -> None:
        now = time.time()
        if now - self.last_signal_time.get(signal.kind, 0) < config.SIGNAL_COOLDOWN_SECONDS:
            return
        self.last_signal_time[signal.kind] = now
        safe_print(f"\n[SIGNAL] {signal.message} | {market.get('slug', '')}")
        if self.trading_active:
            self.trader.execute_signal(signal.kind, market, config.TRADE_AMOUNT_USD)

    def _tick(self) -> None:
        market = self.data.get_live_market()
        timestamp = datetime.now().strftime("%H:%M:%S")
        if not market:
            safe_print(f"\r[{timestamp}] [WAIT] Esperando nueva ronda...", end="")
            return

        if market.get("slug", "") != self.current_slug:
            self._on_new_round(market)

        tokens = parse_json_list(market.get("clobTokenIds"))
        if len(tokens) < 2:
            return
        up_token = tokens[0]
        mid = self.data.get_midpoint(up_token)
        if mid is None:
            safe_print(f"\r[{timestamp}] [WAIT] Sin precio CLOB...", end="")
            return

        up_pct = mid * 100
        btc_price = self.bybit.get_current_price() if self.bybit else 0.0
        strike = self.engine.strike_price(market) if self.bybit else 0.0
        has_prices = btc_price > 0 and strike > 0
        diff = btc_price - strike if has_prices else 0.0
        my_pred = self.engine.score(btc_price, strike, up_token)[0] if has_prices else 50.0

        signal = detect_signal(up_pct, diff) if has_prices else None
        if signal:
            self._on_signal(signal, market)

        line = f"[{timestamp}] UP: {up_pct:.1f}% {'^' if up_pct >= 50 else 'v'}"
        if has_prices:
            line += f" | Diff: {diff:+.1f} | Pred: {my_pred:.0f}%"
        else:
            line += " | [Calc...]"
        if signal:
            line += f" | {signal.label}"
        safe_print(f"\r{line:<80}", end="")

        if btc_price > 0:
            self.db.log_prediction(
                market_id_from_slug(market), market.get("slug", ""), market.get("question", ""),
                up_pct, btc_price, strike, diff, my_pred, signal.label if signal else "",
            )

    def run_live(self, interval: float = 0.3) -> None:
        safe_print("=" * 60)
        safe_print("[LIVE] Monitor ronda activa BTC Up/Down")
        safe_print("=" * 60)
        safe_print(f"[CONFIG] Intervalo: {interval}s")
        mode = f"TRADING AUTOMATICO (${config.TRADE_AMOUNT_USD:.2f})" if self.trading_active else "SOLO SENALES"
        safe_print(f"[MODO] {mode}")
        try:
            while True:
                try:
                    self._tick()
                except Exception as exc:
                    safe_print(f"\n[ERROR] {exc}")
                time.sleep(interval)
        except KeyboardInterrupt:
            safe_print("\n[STOP] Monitor detenido")

    def run_discovery(self) -> List[Dict]:
        safe_print("[DISCOVER] Buscando mercados BTC Up/Down...")
        markets = self.data.discover_markets()
        for i, market in enumerate(markets, 1):
            prices = parse_json_list(market.get("outcomePrices"))
            up = float(prices[0]) * 100 if prices else 0.0
            down = float(prices[1]) * 100 if len(prices) > 1 else 0.0
            safe_print(f"[{i}] {trend_tag(up)} {market.get('question', 'N/A')}")
            safe_print(f"    UP: {up:.1f}% | DOWN: {down:.1f}% | Cierre: {market.get('endDate', 'N/A')}")
            safe_print(f"    Volumen: ${float(market.get('volume') or 0):,.0f} | Slug: {market.get('slug')}")
        if not markets:
            safe_print("[DISCOVER] Sin mercados")
        return markets

    def run_overview(self, interval: float = 10) -> None:
        markets: List[Dict] = []
        iteration = 0
        try:
            while True:
                iteration += 1
                if iteration % 10 == 1:
                    markets = self.data.get_active_btc_markets()
                ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                safe_print(f"\n[{ts}] Actualizacion #{iteration} ({len(markets)} mercados)")
                for market in markets[:5]:
                    prices = parse_json_list(market.get("outcomePrices"))
                    if len(prices) < 2:
                        continue
                    up, down = float(prices[0]) * 100, float(prices[1]) * 100
                    safe_print(f"  {trend_tag(up)} {market.get('question', '')[:40]}... | UP:{up:.1f}% DN:{down:.1f}%")
                time.sleep(interval)
        except KeyboardInterrupt:
            safe_print(f"\n[STOP] Iteraciones: {iteration}")
