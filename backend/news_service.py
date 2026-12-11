from __future__ import annotations

import asyncio
import logging
import time
from datetime import datetime, timezone
from typing import Any

import requests
from fastapi import APIRouter, Query

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/news", tags=["Market News"])

CRYPTOCOMPARE_NEWS_URL = "https://min-api.cryptocompare.com/data/v2/news/?lang=EN"

_CACHE_TTL_SECONDS = 60.0
_cache: dict[str, Any] = {
    "expires_at": 0.0,
    "items": None,
}

BULLISH_KEYWORDS = {
    "surge",
    "rally",
    "bull",
    "bullish",
    "breakout",
    "gain",
    "gains",
    "soar",
    "record",
    "high",
    "adoption",
    "etf",
    "inflow",
    "inflows",
    "approval",
    "upgrade",
    "growth",
    "buy",
}

BEARISH_KEYWORDS = {
    "drop",
    "fall",
    "bear",
    "bearish",
    "crash",
    "plunge",
    "selloff",
    "sell-off",
    "hack",
    "lawsuit",
    "sec",
    "ban",
    "outflow",
    "outflows",
    "liquidation",
    "liquidations",
    "loss",
    "losses",
    "fear",
    "warning",
}

FALLBACK_NEWS: list[dict[str, Any]] = [
    {
        "id": "fallback-1",
        "title": "Flukset institucionale dhe vëllimi në spot mbajnë fokusin te Bitcoin (BTC/USDT)",
        "summary": "Tregtarët po monitorojnë zonat kryesore të likuiditetit në grafikët 4H dhe 1D për konfirmim të strukturës.",
        "source": "Debugging Market Desk",
        "symbol": "BTC/USDT",
        "sentiment": "BULLISH",
        "time_ago": "20m ago",
        "published_at": "2026-12-11T20:30:00Z",
        "url": "https://www.coindesk.com/",
    },
    {
        "id": "fallback-2",
        "title": "Ethereum dhe altcoin-et kryesore testojnë zonat e rezistencës afatshkurtër",
        "summary": "Pas lëvizjeve të shpejta, tregu po kalon në konsolidim me vëmendje te nivelet e Fair Value Gap.",
        "source": "Debugging Market Desk",
        "symbol": "ETH/USDT",
        "sentiment": "NEUTRAL",
        "time_ago": "55m ago",
        "published_at": "2026-12-11T19:55:00Z",
        "url": "https://cointelegraph.com/",
    },
    {
        "id": "fallback-3",
        "title": "Luhatshmëri e lartë në derivatet e Solana-s pas rritjes së Open Interest",
        "summary": "Menaxhimi i rrezikut dhe vendosja e Stop Loss mbeten vendimtare gjatë sesioneve me likuidime të larta.",
        "source": "Debugging Market Desk",
        "symbol": "SOL/USDT",
        "sentiment": "BEARISH",
        "time_ago": "2h ago",
        "published_at": "2026-12-11T18:45:00Z",
        "url": "https://www.theblock.co/",
    },
]


def _normalize_symbol(symbol: str | None) -> str:
    if not symbol:
        return "BTC/USDT"
    cleaned = symbol.strip().upper().replace("-", "/").replace("_", "/")
    if "/" not in cleaned:
        if cleaned.endswith("USDT") and len(cleaned) > 4:
            return f"{cleaned[:-4]}/USDT"
        return f"{cleaned}/USDT"
    return cleaned


def _detect_sentiment(text: str) -> str:
    words = {w.strip(".,!?:;\"'()[]{}") for w in text.lower().split()}
    bull_score = len(words & BULLISH_KEYWORDS)
    bear_score = len(words & BEARISH_KEYWORDS)
    if bull_score > bear_score:
        return "BULLISH"
    if bear_score > bull_score:
        return "BEARISH"
    return "NEUTRAL"


def _extract_symbol(categories: str, title: str) -> str:
    combined = f"{categories} {title}".upper()
    for coin in ("BTC", "ETH", "SOL", "BNB", "XRP", "ADA", "DOGE", "AVAX", "LINK", "DOT"):
        if coin in combined:
            return f"{coin}/USDT"
    return "BTC/USDT"


def _format_time_ago(published_ts: int) -> tuple[str, str]:
    if published_ts <= 0:
        now = datetime.now(timezone.utc)
        return "Just now", now.strftime("%Y-%m-%dT%H:%M:%SZ")

    pub_dt = datetime.fromtimestamp(published_ts, tz=timezone.utc)
    now = datetime.now(timezone.utc)
    diff_seconds = max(0, int((now - pub_dt).total_seconds()))

    if diff_seconds < 60:
        time_ago = "Just now"
    elif diff_seconds < 3600:
        time_ago = f"{diff_seconds // 60}m ago"
    elif diff_seconds < 86400:
        time_ago = f"{diff_seconds // 3600}h ago"
    else:
        time_ago = f"{diff_seconds // 86400}d ago"

    return time_ago, pub_dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def _fetch_live_news_sync(limit: int = 20) -> list[dict[str, Any]] | None:
    try:
        response = requests.get(
            CRYPTOCOMPARE_NEWS_URL,
            timeout=8,
            headers={"Accept": "application/json", "User-Agent": "DebuggingFintech/2.0"},
        )
        response.raise_for_status()
        payload = response.json()
        raw_articles = payload.get("Data", [])
        if not isinstance(raw_articles, list) or not raw_articles:
            return None

        parsed: list[dict[str, Any]] = []
        for idx, item in enumerate(raw_articles[:limit]):
            if not isinstance(item, dict):
                continue
            title = str(item.get("title", "")).strip()
            if not title:
                continue

            body = str(item.get("body", "")).strip()
            summary = (body[:177] + "...") if len(body) > 180 else body

            source_info = item.get("source_info") or {}
            source_name = (
                source_info.get("name")
                if isinstance(source_info, dict) and source_info.get("name")
                else str(item.get("source", "Market News"))
            )

            categories = str(item.get("categories", ""))
            symbol = _extract_symbol(categories, title)
            sentiment = _detect_sentiment(f"{title} {summary}")

            published_on = int(item.get("published_on") or 0)
            time_ago, published_at = _format_time_ago(published_on)

            parsed.append(
                {
                    "id": str(item.get("id") or f"news-{idx + 1}"),
                    "title": title,
                    "summary": summary,
                    "source": source_name,
                    "symbol": symbol,
                    "sentiment": sentiment,
                    "time_ago": time_ago,
                    "published_at": published_at,
                    "url": str(item.get("url") or item.get("guid") or ""),
                }
            )

        return parsed if parsed else None
    except Exception as exc:
        logger.warning("Gabim gjatë marrjes së lajmeve live: %s", exc)
        return None


@router.get("")
async def get_market_news(
    symbol: str | None = Query(
        default=None,
        description="Filtro lajmet sipas simbolit, p.sh. BTC/USDT ose BTC",
    ),
    limit: int = Query(default=10, ge=1, le=30),
) -> dict[str, Any]:
    now = time.monotonic()
    source_type = "live"

    if _cache["items"] is not None and now < _cache["expires_at"]:
        articles = list(_cache["items"])
        source_type = "live_cached"
    else:
        live_articles = await asyncio.to_thread(_fetch_live_news_sync, 25)
        if live_articles:
            _cache["items"] = live_articles
            _cache["expires_at"] = now + _CACHE_TTL_SECONDS
            articles = list(live_articles)
            source_type = "live"
        else:
            articles = list(FALLBACK_NEWS)
            source_type = "fallback"

    if symbol:
        normalized = _normalize_symbol(symbol)
        base_coin = normalized.split("/")[0]
        articles = [
            a
            for a in articles
            if a["symbol"].upper() == normalized or base_coin in a["title"].upper()
        ]

    sliced = articles[:limit]
    return {
        "status": "success",
        "source_type": source_type,
        "count": len(sliced),
        "news": sliced,
    }
