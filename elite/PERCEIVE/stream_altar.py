"""Transport-neutral RSX adapter plus an explicit public market-data fetcher.

Only public spot candles are read; this module has no order/trading API.
"""
from __future__ import annotations

import json
import math
import os
import re
import time
from collections.abc import Callable
from datetime import UTC, datetime
from itertools import pairwise
from typing import Any
from urllib.parse import urlencode
from urllib.request import Request

from .data_feeder import write_observation
from .http_transport import open_no_redirect_request as urlopen
from .radar_watcher import detectar_movimiento

# La Gárgola permite cambiar de proveedor sin tocar el código
MARKET_API_URL = os.environ.get("CATEDRALX_MARKET_API_URL", "https://data-api.binance.vision/api/v3/klines")
MARKET_PROVIDER = os.environ.get("CATEDRALX_MARKET_PROVIDER", "binance_spot_public")
DEFAULT_SYMBOL = "BTCUSDT"
DEFAULT_LIMIT = 60
MIN_CLOSED_CANDLES = 30
CANDLE_INTERVAL_MS = 60_000
CANDLE_CLOSE_OFFSET_MS = CANDLE_INTERVAL_MS - 1
MAX_PROVIDER_RESPONSE_BYTES = 2_000_000


def accept_observation(payload: dict[str, Any], *, writer: Callable = write_observation):
    """Validate and persist one caller-supplied observation."""
    return writer(payload)


def run_once(fetcher: Callable[[], dict[str, Any]], *, writer: Callable = write_observation):
    """Fetch exactly one observation from an explicitly configured provider."""
    payload = fetcher()
    if not isinstance(payload, dict):
        raise TypeError("provider must return a dictionary")
    return writer(payload)


def build_observation_from_klines(
    rows: Any, *, now_ms: int | None = None, symbol: str = DEFAULT_SYMBOL,
) -> dict[str, Any]:
    """Build an observation only from valid, closed, contiguous 1-minute candles."""
    if not isinstance(rows, list):
        raise TypeError("provider response must be a list of klines")
    if not isinstance(symbol, str) or not re.fullmatch(r"[A-Z0-9]{5,20}", symbol):
        raise ValueError("symbol must contain 5-20 uppercase letters/digits")
    if isinstance(now_ms, bool):
        raise ValueError("now_ms must be an integer timestamp")
    try:
        current_ms = int(time.time() * 1000) if now_ms is None else int(now_ms)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError("now_ms must be an integer timestamp") from exc

    closed: list[tuple[int, float, float, int]] = []
    for index, row in enumerate(rows):
        if not isinstance(row, (list, tuple)) or len(row) < 7:
            raise ValueError(f"kline[{index}] has an invalid shape")
        if any(isinstance(row[position], bool) for position in (0, 1, 4, 6)):
            raise ValueError(f"kline[{index}] contains boolean values")
        try:
            open_time = int(row[0])
            open_price = float(row[1])
            close_price = float(row[4])
            close_time = int(row[6])
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError(f"kline[{index}] contains invalid values") from exc
        if not math.isfinite(open_price) or open_price <= 0 or not math.isfinite(close_price) or close_price <= 0:
            raise ValueError(f"kline[{index}] prices must be positive and finite")
        if close_time != open_time + CANDLE_CLOSE_OFFSET_MS:
            raise ValueError(f"kline[{index}] is not a canonical 1-minute candle")
        if close_time <= current_ms:
            closed.append((open_time, open_price, close_price, close_time))

    if len(closed) < MIN_CLOSED_CANDLES:
        raise ValueError(f"need at least {MIN_CLOSED_CANDLES} closed observed candles; got {len(closed)}")
    open_times = [item[0] for item in closed]
    if open_times != sorted(set(open_times)):
        raise ValueError("provider candles must have unique, ascending open times")
    for previous, current in pairwise(open_times):
        if current - previous != CANDLE_INTERVAL_MS:
            raise ValueError("provider candles must be contiguous 1-minute intervals")

    last_close_time = closed[-1][3]
    age_ms = current_ms - last_close_time
    if age_ms < 0 or age_ms > 120_000:
        raise ValueError(f"latest closed candle is stale ({age_ms} ms old)")
    prices = [item[2] for item in closed]
    previous_close, latest_open, latest_close = prices[-2], closed[-1][1], prices[-1]
    observed_at = datetime.fromtimestamp(last_close_time / 1000, tz=UTC).isoformat()
    
    # --- CENTINELA SENSORIAL (Radar Watcher) ---
    # Evaluación determinista antes de empaquetar el SensoryInput
    alerta_radar = detectar_movimiento(prices, threshold=0.015) # 1.5% de fluctuación violenta
    
    return {
        "historial_precios": prices, "precio": latest_close,
        "gap": latest_open / previous_close - 1.0,
        "inercia": latest_close / previous_close - 1.0,
        "radar_alerta": alerta_radar, # Inyectamos el veredicto del centinela
        "source": f"{MARKET_PROVIDER}:{symbol}:1m",
        "observed_at": observed_at,
    }


def fetch_binance_spot_observation(
    symbol: str | None = None, *, limit: int = DEFAULT_LIMIT,
    timeout: float = 5.0, now_ms: int | None = None,
) -> dict[str, Any]:
    """Fetch public spot 1-minute candles; this function cannot place orders."""
    chosen_symbol = (symbol or os.getenv("CATEDRALX_MARKET_SYMBOL") or DEFAULT_SYMBOL).upper()
    if not re.fullmatch(r"[A-Z0-9]{5,20}", chosen_symbol):
        raise ValueError("market symbol must contain only 5-20 uppercase letters/digits")
    if isinstance(limit, bool) or not isinstance(limit, int) or not 30 <= limit <= 1000:
        raise ValueError("limit must be an integer from 30 to 1000")
    if isinstance(timeout, bool):
        raise ValueError("timeout must be greater than 0 and at most 20 seconds")
    try:
        timeout_value = float(timeout)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError("timeout must be greater than 0 and at most 20 seconds") from exc
    if not math.isfinite(timeout_value) or not 0 < timeout_value <= 20:
        raise ValueError("timeout must be greater than 0 and at most 20 seconds")

    query = urlencode({"symbol": chosen_symbol, "interval": "1m", "limit": limit})
    request = Request(
        f"{MARKET_API_URL}?{query}",
        headers={"Accept": "application/json", "User-Agent": "CatedralX-RSX/1.0"},
        method="GET",
    )
    with urlopen(request, timeout=timeout_value) as response:
        if getattr(response, "status", 200) != 200:
            raise RuntimeError(f"market provider returned HTTP {response.status}")
        # Defense in depth: reject non-JSON responses before parsing.
        content_type = (response.headers.get("Content-Type") or "").lower().strip()
        if not content_type.startswith("application/json"):
            raise ValueError(
                f"market provider returned unexpected Content-Type: {content_type!r} "
                f"(expected application/json)"
            )
        raw = response.read(MAX_PROVIDER_RESPONSE_BYTES + 1)
        if len(raw) > MAX_PROVIDER_RESPONSE_BYTES:
            raise ValueError("market provider response exceeds 2 MB")
    try:
        rows = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError("market provider returned invalid JSON") from exc
    return build_observation_from_klines(rows, now_ms=now_ms, symbol=chosen_symbol)
