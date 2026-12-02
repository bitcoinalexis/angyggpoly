import json
import re
from datetime import datetime
from typing import Any, Dict, List, Optional

import pytz
from dateutil import parser as date_parser

from . import config


def safe_print(text: str, end: str = "\n") -> None:
    try:
        print(text, end=end, flush=True)
    except UnicodeEncodeError:
        print(text.encode("ascii", "replace").decode("ascii"), end=end, flush=True)
    except Exception:
        pass


def parse_json_list(value: Any) -> List:
    if isinstance(value, list):
        return value
    if isinstance(value, str) and value:
        try:
            parsed = json.loads(value)
            return parsed if isinstance(parsed, list) else []
        except json.JSONDecodeError:
            return []
    return []


def market_id_from_slug(market: Dict) -> str:
    slug = market.get("slug", "") or ""
    match = re.search(r"-(\d+)$", slug)
    if match:
        return match.group(1)
    return str(market.get("id", "unknown"))


def market_start_iso(market: Dict) -> Optional[str]:
    start = market.get("eventStartTime") or market.get("startTime")
    if start:
        return start
    events = market.get("events") or []
    if events:
        return events[0].get("startTime")
    return None


def market_start_timestamp(market: Dict) -> Optional[float]:
    iso = market_start_iso(market)
    if not iso:
        return None
    try:
        return date_parser.parse(iso).timestamp()
    except (ValueError, TypeError):
        return None


def timestamps_utc_local() -> tuple:
    utc_now = datetime.now(pytz.UTC)
    local_now = utc_now.astimezone(pytz.timezone(config.LOCAL_TIMEZONE))
    fmt = "%Y-%m-%d %H:%M:%S"
    return utc_now.strftime(fmt), local_now.strftime(fmt)


def local_today() -> str:
    return datetime.now(pytz.timezone(config.LOCAL_TIMEZONE)).strftime("%Y-%m-%d")


def is_valid_private_key(key: Optional[str]) -> bool:
    if not key:
        return False
    key = key.strip()
    if not key.startswith("0x") or len(key) != 66:
        return False
    try:
        int(key[2:], 16)
    except ValueError:
        return False
    return not key.startswith("0x0000")


def is_valid_address(address: Optional[str]) -> bool:
    return bool(address) and address.startswith("0x") and len(address) == 42


def short_address(address: str) -> str:
    if not address or len(address) < 18:
        return address or ""
    return f"{address[:10]}...{address[-8:]}"
