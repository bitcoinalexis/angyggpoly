import time
from datetime import datetime
from typing import Dict, List, Optional, Tuple

import pytz

from . import config
from .database import Database
from .strategy import STRONG_DOWN, STRONG_UP
from .utils import (
    is_valid_address,
    is_valid_private_key,
    market_id_from_slug,
    market_start_timestamp,
    parse_json_list,
    safe_print,
    short_address,
)

try:
    from eth_account import Account
    from eth_utils import to_checksum_address
    from py_clob_client_v2 import (
        ApiCreds,
        AssetType,
        BalanceAllowanceParams,
        ClobClient,
        MarketOrderArgs,
        OrderType,
        PartialCreateOrderOptions,
        Side,
    )

    TRADING_LIBS_AVAILABLE = True
except ImportError:
    TRADING_LIBS_AVAILABLE = False

COLLATERAL_DECIMALS = 6
EOA, POLY_PROXY, GNOSIS_SAFE, DEPOSIT_WALLET = 0, 1, 2, 3


def _pad_b64(value: str) -> str:
    value = value.replace("-", "+").replace("_", "/")
    missing = len(value) % 4
    return value + "=" * (4 - missing) if missing else value


def _env_creds() -> Optional["ApiCreds"]:
    if config.CLOB_API_KEY and config.CLOB_API_SECRET and config.CLOB_API_PASSPHRASE:
        return ApiCreds(
            api_key=config.CLOB_API_KEY,
            api_secret=_pad_b64(config.CLOB_API_SECRET),
            api_passphrase=_pad_b64(config.CLOB_API_PASSPHRASE),
        )
    return None


class TradingAccount:
    def __init__(self, name: str, private_key: str, funder: Optional[str],
                 signature_types: List[int], use_env_creds: bool = False):
        self.name = name
        self.private_key = private_key
        self.signer = to_checksum_address(Account.from_key(private_key).address)
        self.funder = to_checksum_address(funder) if funder else self.signer
        if self.funder.lower() == self.signer.lower():
            signature_types = [EOA]
        self.signature_types = signature_types
        self.use_env_creds = use_env_creds
        self.disabled = False
        self._clients: Dict[int, "ClobClient"] = {}

    def client(self, signature_type: int) -> "ClobClient":
        if signature_type in self._clients:
            return self._clients[signature_type]
        client = ClobClient(
            host=config.CLOB_API_URL,
            chain_id=config.CHAIN_ID,
            key=self.private_key,
            signature_type=signature_type,
            funder=self.funder if signature_type != EOA else None,
        )
        creds = _env_creds() if self.use_env_creds else None
        client.set_api_creds(creds or client.create_or_derive_api_key())
        self._clients[signature_type] = client
        return client

    def balance(self) -> Optional[float]:
        try:
            data = self.client(self.signature_types[0]).get_balance_allowance(
                BalanceAllowanceParams(asset_type=AssetType.COLLATERAL)
            )
            if isinstance(data, dict) and "balance" in data:
                return float(data["balance"]) / (10 ** COLLATERAL_DECIMALS)
        except Exception as exc:
            safe_print(f"[{self.name}] No se pudo leer balance: {exc}")
        return None


def _build_accounts() -> List[TradingAccount]:
    accounts = []
    if not is_valid_private_key(config.POLYMARKET_PRIVATE_KEY):
        safe_print("[TRADER] POLYMARKET_PRIVATE_KEY vacia o invalida (0x + 64 hex)")
        return accounts
    if config.SIGNATURE_TYPE != EOA and not is_valid_address(config.POLYMARKET_FUNDER_ADDRESS):
        safe_print("[TRADER] POLYMARKET_FUNDER_ADDRESS requerido cuando SIGNATURE_TYPE es distinto de 0")
        return accounts
    accounts.append(TradingAccount(
        "MAIN",
        config.POLYMARKET_PRIVATE_KEY,
        config.POLYMARKET_FUNDER_ADDRESS or None,
        [config.SIGNATURE_TYPE],
        use_env_creds=True,
    ))
    if is_valid_private_key(config.POLYMARKET_PRIVATE_KEY_2):
        accounts.append(TradingAccount(
            "SECONDARY",
            config.POLYMARKET_PRIVATE_KEY_2,
            config.POLYMARKET_FUNDER_ADDRESS_2 or None,
            [POLY_PROXY, GNOSIS_SAFE, DEPOSIT_WALLET],
        ))
    return accounts


class PolymarketTrader:
    def __init__(self, db: Database):
        self.db = db
        self.accounts: List[TradingAccount] = []
        self.last_trade_time: Dict[str, float] = {}
        self.traded_rounds = set()

        if not TRADING_LIBS_AVAILABLE:
            safe_print("[TRADER] Faltan dependencias: pip install -r requirements.txt")
            return
        if not config.TRADING_ENABLED:
            safe_print("[TRADER] TRADING_ENABLED=false, modo solo senales")
            return
        try:
            self.accounts = _build_accounts()
        except Exception as exc:
            safe_print(f"[TRADER] Error configurando cuentas: {exc}")
            self.accounts = []
        for account in self.accounts:
            safe_print(f"[{account.name}] Signer {short_address(account.signer)} | Funder {short_address(account.funder)}")
            bal = account.balance()
            if bal is not None:
                safe_print(f"[{account.name}] Balance pUSD: ${bal:.2f}")

    @property
    def enabled(self) -> bool:
        return bool(self.accounts)

    @staticmethod
    def is_in_blocked_window(market: Dict) -> bool:
        start = market_start_timestamp(market)
        if start is None:
            return False
        hhmm = datetime.fromtimestamp(start, pytz.timezone(config.MARKET_TIMEZONE)).strftime("%H:%M")
        for begin, end in config.BLOCKED_TRADING_WINDOWS:
            if begin <= hhmm < end:
                safe_print(f"\n[TRADER] Horario bloqueado {begin}-{end} ET")
                return True
        return False

    @staticmethod
    def is_round_new_enough(market: Dict) -> bool:
        start = market_start_timestamp(market)
        if start is None:
            safe_print("\n[TRADER] Ronda sin hora de inicio")
            return False
        age = (time.time() - start) / 60.0
        if age > config.MAX_ROUND_AGE_MINUTES:
            safe_print(f"\n[TRADER] Ronda avanzada: {age:.1f} min (max {config.MAX_ROUND_AGE_MINUTES})")
            return False
        return True

    @staticmethod
    def _token_for_signal(market: Dict, signal_type: str) -> Tuple[Optional[str], str]:
        tokens = parse_json_list(market.get("clobTokenIds"))
        if len(tokens) < 2:
            return None, ""
        if signal_type == STRONG_UP:
            return tokens[0], "UP"
        if signal_type == STRONG_DOWN:
            return tokens[1], "DOWN"
        return None, ""

    @staticmethod
    def _order_options(client: "ClobClient", market: Dict, token_id: str) -> "PartialCreateOrderOptions":
        tick_size = str(market.get("orderPriceMinTickSize") or market.get("minimumTickSize") or "")
        if not tick_size:
            try:
                tick_size = str(client.get_tick_size(token_id))
            except Exception:
                tick_size = "0.01"
        return PartialCreateOrderOptions(tick_size=tick_size, neg_risk=bool(market.get("negRisk") or False))

    def _place_market_buy(self, client: "ClobClient", market: Dict, token_id: str,
                          amount_usd: float) -> Tuple[Optional[str], float, float]:
        try:
            price_resp = client.get_price(token_id, "BUY")
            ref_price = float(price_resp["price"]) if price_resp and "price" in price_resp else 0.0
        except Exception:
            ref_price = 0.0

        result = client.create_and_post_market_order(
            order_args=MarketOrderArgs(token_id=token_id, amount=float(amount_usd), side=Side.BUY),
            options=self._order_options(client, market, token_id),
            order_type=OrderType.FAK,
        )
        if not isinstance(result, dict):
            raise RuntimeError(f"Respuesta inesperada: {result}")
        if result.get("success") is False or result.get("errorMsg"):
            raise RuntimeError(result.get("errorMsg") or str(result))

        order_id = result.get("orderID") or result.get("order_id")
        try:
            shares = float(result.get("takingAmount") or 0)
            spent = float(result.get("makingAmount") or 0)
        except (TypeError, ValueError):
            shares, spent = 0.0, 0.0
        price = spent / shares if shares > 0 and spent > 0 else ref_price
        if shares <= 0 and price > 0:
            shares = round(amount_usd / price, 2)
        return order_id, shares, price

    def _execute_account(self, account: TradingAccount, market: Dict, signal_type: str,
                         token_id: str, direction: str, amount: float) -> bool:
        if account.disabled:
            return False
        slug = market.get("slug", "")
        if self.db.wallet_traded_slug(account.signer, slug):
            return False

        bal = account.balance()
        if bal is not None and bal < amount:
            safe_print(f"[{account.name}] Balance pUSD insuficiente: ${bal:.2f} < ${amount:.2f} ({account.funder})")
            return False

        last_error = ""
        for sig_type in account.signature_types:
            try:
                client = account.client(sig_type)
                safe_print(f"[{account.name}] Orden FAK BUY ${amount:.2f} {direction} (type={sig_type})")
                order_id, shares, price = self._place_market_buy(client, market, token_id, amount)
                if not order_id:
                    last_error = "sin order ID"
                    continue
                account.signature_types = [sig_type]
                safe_print(f"[{account.name}] Ejecutada {order_id} | {shares:.2f} shares @ {price:.4f}")
                self.db.save_trade(account.name, account.signer, market, market_id_from_slug(market),
                                   signal_type, direction, amount, shares, price, order_id, token_id)
                return True
            except Exception as exc:
                last_error = str(exc)
                if "invalid signature" in last_error.lower():
                    continue
                self._explain_error(account.name, exc)
                return False

        if "invalid signature" in last_error.lower():
            account.disabled = True
            safe_print(f"[{account.name}] Firma invalida con todos los tipos. Cuenta desactivada; revisa el funder.")
        else:
            safe_print(f"[{account.name}] Fallo: {last_error}")
        return False

    def execute_signal(self, signal_type: str, market: Dict, amount_usd: Optional[float] = None) -> bool:
        if not self.enabled:
            return False
        market_id = market_id_from_slug(market)
        if market_id in self.traded_rounds:
            return False
        if time.time() - self.last_trade_time.get(signal_type, 0) < config.TRADE_COOLDOWN_SECONDS:
            return False
        if self.is_in_blocked_window(market) or not self.is_round_new_enough(market):
            return False

        token_id, direction = self._token_for_signal(market, signal_type)
        if not token_id:
            safe_print("\n[TRADER] Mercado sin token IDs")
            return False

        amount = float(amount_usd or config.TRADE_AMOUNT_USD)
        safe_print(f"\n[TRADER] Senal {signal_type} en {market.get('slug', '')}")
        results = [self._execute_account(acc, market, signal_type, token_id, direction, amount)
                   for acc in self.accounts]

        if results and results[0]:
            self.last_trade_time[signal_type] = time.time()
            self.traded_rounds.add(market_id)
        return any(results)

    @staticmethod
    def _explain_error(name: str, exc: Exception) -> None:
        text = str(exc).lower()
        if "balance" in text or "insufficient" in text:
            safe_print(f"[{name}] Balance pUSD insuficiente: {exc}")
        elif "allowance" in text:
            safe_print(f"[{name}] Falta aprobar colateral en polymarket.com: {exc}")
        elif "rate limit" in text or "429" in text:
            safe_print(f"[{name}] Rate limit: {exc}")
        elif "no orders found to match" in text or "fak" in text:
            safe_print(f"[{name}] Sin liquidez para la orden FAK: {exc}")
        else:
            safe_print(f"[{name}] Error: {exc}")
