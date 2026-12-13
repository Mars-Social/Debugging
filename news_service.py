import json
import re
import time
import urllib.request
import xml.etree.ElementTree as ET
from html import unescape
from typing import Any


_NEWS_CACHE: dict[str, tuple[float, list[dict[str, Any]]]] = {}
_CACHE_TTL_SECONDS = 120.0


def _clean_text(raw: str | None) -> str:
    if not raw:
        return ""
    no_tags = re.sub(r"<[^>]+>", " ", raw)
    unescaped = unescape(no_tags)
    return re.sub(r"\s+", " ", unescaped).strip()


def _debugging_articles(symbol: str) -> list[dict[str, Any]]:
    clean_sym = symbol.upper() if symbol else "BTC/USDT"
    return [
        {
            "id": f"dbg-struct-{clean_sym}",
            "title": f"Debugging AI: Likuiditeti dhe struktura e tregut për {clean_sym}",
            "summary": (
                f"Analiza e fundit e Debugging për {clean_sym} tregon fokus te zonat e likuiditetit, "
                "retestet e strukturës dhe konfirmimi i volumit përpara hyrjeve."
            ),
            "source": "Debugging Research",
            "url": "",
            "publishedAt": "Live",
            "timeAgo": "Live • Debugging",
        },
        {
            "id": "dbg-risk-guide",
            "title": "Debugging Desk: Ndikimi i lajmeve makro dhe të gazetave në luhatshmëri",
            "summary": (
                "Udhëzues nga Debugging mbi menaxhimin e levës, spread-it dhe rrezikut kur publikohen "
                "lajme të rëndësishme financiare ose rregullatore."
            ),
            "source": "Debugging Desk",
            "url": "",
            "publishedAt": "Today",
            "timeAgo": "Today • Debugging",
        },
    ]


def _fetch_cryptocompare_news(symbol: str | None, limit: int) -> list[dict[str, Any]]:
    url = "https://min-api.cryptocompare.com/data/v2/news/?lang=EN"
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "DebuggingFintechBackend/1.0",
            "Accept": "application/json",
        },
    )
    with urllib.request.urlopen(req, timeout=6) as resp:
        payload = json.loads(resp.read().decode("utf-8"))

    raw_items = payload.get("Data") or []
    sym_filter = ""
    if symbol:
        sym_filter = symbol.split("/")[0].replace("USDT", "").strip().upper()

    articles: list[dict[str, Any]] = []
    for idx, item in enumerate(raw_items):
        title = _clean_text(item.get("title"))
        body = _clean_text(item.get("body"))
        if not title:
            continue

        categories = str(item.get("categories") or "").upper()
        if sym_filter and sym_filter not in title.upper() and sym_filter not in categories:
            continue

        source_info = item.get("source_info") or {}
        source_name = _clean_text(source_info.get("name") or item.get("source") or "Crypto Press")
        link = str(item.get("url") or "").strip()
        summary = body if len(body) <= 220 else body[:217].rstrip() + "..."

        articles.append(
            {
                "id": str(item.get("id") or f"cc-{idx}"),
                "title": title,
                "summary": summary or "Artikull nga shtypi financiar mbi lëvizjet e tregut kripto.",
                "source": source_name,
                "url": link,
                "publishedAt": "Live Press",
                "timeAgo": "Live Press",
            }
        )
        if len(articles) >= limit:
            break

    return articles


def _fetch_cointelegraph_rss(limit: int) -> list[dict[str, Any]]:
    rss_url = "https://cointelegraph.com/rss"
    req = urllib.request.Request(
        rss_url,
        headers={"User-Agent": "DebuggingFintechBackend/1.0"},
    )
    with urllib.request.urlopen(req, timeout=6) as resp:
        xml_bytes = resp.read()

    root = ET.fromstring(xml_bytes)
    items = root.findall("./channel/item")
    articles: list[dict[str, Any]] = []
    for idx, item in enumerate(items[:limit]):
        title = _clean_text(item.findtext("title"))
        desc = _clean_text(item.findtext("description"))
        link = _clean_text(item.findtext("link"))
        pub_date = _clean_text(item.findtext("pubDate"))
        if not title:
            continue
        summary = desc if len(desc) <= 220 else desc[:217].rstrip() + "..."
        articles.append(
            {
                "id": f"ct-{idx}",
                "title": title,
                "summary": summary or "Lajm nga tregu i kriptovalutave.",
                "source": "Cointelegraph",
                "url": link,
                "publishedAt": pub_date or "Recent",
                "timeAgo": pub_date[:16] if pub_date else "Recent",
            }
        )
    return articles


def get_real_market_news(symbol: str | None = None, limit: int = 15) -> list[dict[str, Any]]:
    safe_limit = max(1, min(limit, 30))
    cache_key = f"{(symbol or 'ALL').upper()}:{safe_limit}"
    now = time.time()

    cached = _NEWS_CACHE.get(cache_key)
    if cached and (now - cached[0]) < _CACHE_TTL_SECONDS:
        return cached[1]

    press_items: list[dict[str, Any]] = []
    try:
        press_items = _fetch_cryptocompare_news(symbol=symbol, limit=safe_limit)
    except Exception:
        press_items = []

    if len(press_items) < 4:
        try:
            general_items = _fetch_cryptocompare_news(symbol=None, limit=safe_limit)
            existing_titles = {a["title"] for a in press_items}
            for item in general_items:
                if item["title"] not in existing_titles:
                    press_items.append(item)
                    existing_titles.add(item["title"])
                if len(press_items) >= safe_limit:
                    break
        except Exception:
            pass

    if not press_items:
        try:
            press_items = _fetch_cointelegraph_rss(limit=safe_limit)
        except Exception:
            press_items = []

    combined = _debugging_articles(symbol or "BTC/USDT") + press_items
    final_items = combined[:safe_limit]

    if final_items:
        _NEWS_CACHE[cache_key] = (now, final_items)

    return final_items
