from __future__ import annotations

import asyncio
import logging
import time
from typing import Any

from fastapi import APIRouter, Query

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/markets", tags=["Markets & Movers"])

DEFAULT_SYMBOLS: list[str] = [
    "BTC/USDT",
    "ETH/USDT",
    "SOL/USDT",
    "BNB/USDT",
    "XRP/USDT",
    "ADA/USDT",
    "DOGE/USDT",
    "AVAX/USDT",
    "LINK/USDT",
    "DOT/USDT",
]

# Vlera rezervë (përdoren vetëm nëse exchange-i nuk kthen të dhëna live)
FALLBACK_MOVERS: list[dict[str, Any]] = [
    {"symbol": "BTC/USDT", "price": 98420.50, "change_24h": 4.35, "volume_24h": 28450000000.0},
    {"symbol": "SOL/USDT", "price": 218.40, "change_24h": 6.80, "volume_24h": 5120000000.0},
    {"symbol": "BNB/USDT", "price": 685.10, "change_24h": 2.15, "volume_24h": 2190000000.0},
    {"symbol": "ETH/USDT", "price": 3590.25, "change_24h": -1.90, "volume_24h": 14200000000.0},
    {"symbol": "XRP/USDT", "price": 2.34, "change_24h": -3.45, "volume_24h": 3890000000.0},
    {"symbol": "DOGE/USDT", "price": 0.412, "change_24h": -5.10, "volume_24h": 2750000000.0},
]

_CACHE_TTL_SECONDS = 30.0
_cache: dict[str, Any] = {
    "expires_at": 0.0,
    "payload": None,
}


def _normalize_symbol(symbol: str) -> str:
    cleaned = symbol.strip().upper().replace("-", "/").replace("_", "/")
    if "/" not in cleaned and cleaned.endswith("USDT") and len(cleaned) > 4:
        cleaned = f"{cleaned[:-4]}/USDT"
    return cleaned


def _safe_float(value: Any, default: float = 0.0) -> float:
    if value is None:
        return default
    try:
        parsed = float(value)
        if parsed != parsed:  # NaN check
            return default
        return parsed
    except (TypeError, ValueError):
        return default


def _extract_ticker_item(symbol: str, ticker: dict[str, Any]) -> dict[str, Any] | None:
    price = _safe_float(ticker.get("last") if ticker.get("last") is not None else ticker.get("close"), -1.0)
    if price <= 0:
        return None

    change_24h = ticker.get("percentage")
    if change_24h is None:
        change_24h = ticker.get("changePercentage")
    if change_24h is None and ticker.get("open"):
        open_price = _safe_float(ticker.get("open"), 0.0)
        if open_price > 0:
            change_24h = ((price - open_price) / open_price) * 100.0

    change_val = round(_safe_float(change_24h, 0.0), 2)
    volume_val = _safe_float(
        ticker.get("quoteVolume") if ticker.get("quoteVolume") is not None else ticker.get("baseVolume"),
        0.0,
    )

    return {
        "symbol": symbol,
        "price": round(price, 6 if price < 1 else 2),
        "change_24h": change_val,
        "direction": "UP" if change_val > 0 else ("DOWN" if change_val < 0 else "FLAT"),
        "volume_24h": round(volume_val, 2),
    }


def _get_existing_exchange() -> Any | None:
    """
    Përpiqet të gjejë një instancë ekzistuese ccxt nga modulet e projektit,
    ose krijon një instancë të lehtë Binance me timeout të shkurtër.
    """
    try:
        from backend import ccxt_service  # type: ignore

        for attr in ("exchange", "client", "binance"):
            obj = getattr(ccxt_service, attr, None)
            if obj is not None and hasattr(obj, "fetch_ticker"):
                return obj
    except Exception:
        pass

    try:
        import ccxt  # type: ignore

        return ccxt.binance(
            {
                "enableRateLimit": True,
                "timeout": 8000,
                "options": {"defaultType": "spot"},
            }
        )
    except Exception as exc:
        logger.warning("Nuk u inicializua ccxt.binance: %s", exc)
        return None


def _fetch_live_movers_sync(symbols: list[str]) -> list[dict[str, Any]] | None:
    exchange = _get_existing_exchange()
    if exchange is None:
        return None

    results: list[dict[str, Any]] = []

    # Provon fetch_tickers nëse mbështetet, përndryshe merr ticker për secilin simbol
    try:
        if hasattr(exchange, "fetch_tickers"):
            tickers = exchange.fetch_tickers(symbols)
            if isinstance(tickers, dict):
                for sym in symbols:
                    raw = tickers.get(sym)
                    if isinstance(raw, dict):
                        item = _extract_ticker_item(sym, raw)
                        if item:
                            results.append(item)
                if results:
                    return results
    except Exception as exc:
        logger.info("fetch_tickers dështoi, kaloj te fetch_ticker individual: %s", exc)

    for sym in symbols:
        try:
            raw = exchange.fetch_ticker(sym)
            if isinstance(raw, dict):
                item = _extract_ticker_item(sym, raw)
                if item:
                    results.append(item)
        except Exception:
            continue

    return results if results else None


def _build_movers_response(items: list[dict[str, Any]], source: str, limit: int) -> dict[str, Any]:
    normalized: list[dict[str, Any]] = []
    for row in items:
        change_val = round(_safe_float(row.get("change_24h"), 0.0), 2)
        price_val = _safe_float(row.get("price"), 0.0)
        normalized.append(
            {
                "symbol": _normalize_symbol(str(row.get("symbol", ""))),
                "price": round(price_val, 6 if 0 < price_val < 1 else 2),
                "change_24h": change_val,
                "direction": row.get("direction")
                or ("UP" if change_val > 0 else ("DOWN" if change_val < 0 else "FLAT")),
                "volume_24h": round(_safe_float(row.get("volume_24h"), 0.0), 2),
            }
        )

    gainers = sorted(
        [m for m in normalized if m["change_24h"] > 0],
        key=lambda x: x["change_24h"],
        reverse=True,
    )[:limit]

    losers = sorted(
        [m for m in normalized if m["change_24h"] < 0],
        key=lambda x: x["change_24h"],
    )[:limit]

    return {
        "status": "success",
        "source": source,
        "gainers_count": len(gainers),
        "losers_count": len(losers),
        "gainers": gainers,
        "losers": losers,
        "all": normalized,
    }


@router.get("/movers")
async def get_market_movers(
    limit: int = Query(default=5, ge=1, le=25),
    symbols: str | None = Query(
        default=None,
        description="Lista e simboleve e ndarë me presje, p.sh. BTC/USDT,ETH/USDT,SOL/USDT",
    ),
) -> dict[str, Any]:
    now = time.monotonic()
    if _cache["payload"] is not None and now < _cache["expires_at"] and not symbols:
        cached = dict(_cache["payload"])
        cached["gainers"] = cached["gainers"][:limit]
        cached["losers"] = cached["losers"][:limit]
        cached["gainers_count"] = len(cached["gainers"])
        cached["losers_count"] = len(cached["losers"])
        return cached

    target_symbols = (
        [_normalize_symbol(s) for s in symbols.split(",") if s.strip()]
        if symbols
        else DEFAULT_SYMBOLS
    )

    try:
        live_items = await asyncio.wait_for(
            asyncio.to_thread(_fetch_live_movers_sync, target_symbols),
            timeout=10.0,
        )
    except Exception as exc:
        logger.warning("Gabim gjatë marrjes së movers live: %s", exc)
        live_items = None

    if live_items:
        payload = _build_movers_response(live_items, source="live_ccxt", limit=limit)
        if not symbols:
            _cache["payload"] = payload
            _cache["expires_at"] = now + _CACHE_TTL_SECONDS
        return payload

    return _build_movers_response(FALLBACK_MOVERS, source="fallback", limit=limit)
