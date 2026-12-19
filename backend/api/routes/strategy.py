import logging
import math
import re
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from backend.ai.analyzer import AITradingAnalyzer
from backend.api.routes.analysis import _normalize_symbol, get_exchange_service
from backend.indicators.smart_money import SmartMoneyAnalyzer

logger = logging.getLogger("DebuggingEngine.StrategyRouter")

router = APIRouter(prefix="/api/analysis", tags=["Strategy Drawing"])

# Duhet të përputhet me BACKEND_CANDLE_COUNT te StrategyOverlay.kt
CANDLE_COUNT = 80
MAX_ZONES_DRAWN = 4
MAX_LEVERAGE = 10  # i njëjti limit si RiskManager

FLAGS = re.IGNORECASE
LONG_RE = re.compile(r"\b(long|buy|bull\w*|blej\w*|rritj\w*)\b", FLAGS)
SHORT_RE = re.compile(r"\b(short|sell|bear\w*|shit\w*|rënie|renie)\b", FLAGS)
FAST_RE = re.compile(r"(shpejt|fast|quick|scalp|menjëherë|menjehere|intraday)", FLAGS)
SWING_RE = re.compile(r"(swing|afatgjat)", FLAGS)
SAFE_RE = re.compile(r"(i sigurt|e sigurt|safe|konservativ|low risk|pa rrezik)", FLAGS)
LEV_RE = re.compile(r"(\d{1,3})\s*x\b|lev\w*\s*(\d{1,3})", FLAGS)


class DrawStrategyRequest(BaseModel):
    symbol: str = "BTC/USDT"
    timeframe: str = "15m"
    prompt: str = ""
    use_rag: bool = True  # nuk përdoret ende


def parse_intent(prompt: str) -> Dict[str, Any]:
    wants_long = bool(LONG_RE.search(prompt))
    wants_short = bool(SHORT_RE.search(prompt))
    direction: Optional[str] = None
    if wants_long != wants_short:
        direction = "LONG" if wants_long else "SHORT"

    leverage = 1
    match = LEV_RE.search(prompt)
    if match:
        leverage = max(1, int(match.group(1) or match.group(2)))

    style = "default"
    if FAST_RE.search(prompt):
        style = "scalp"
    elif SWING_RE.search(prompt):
        style = "swing"

    return {
        "direction": direction,
        "leverage": leverage,
        "style": style,
        "safe": bool(SAFE_RE.search(prompt)),
    }


def _flag_mitigated(zones: List[Dict[str, Any]], ohlcv: List[List[Any]]) -> None:
    """Një zonë është e mitiguar nëse çmimi ka hyrë tashmë brenda saj pas formimit."""
    for z in zones:
        bullish = "BULLISH" in z["type"]
        for c in ohlcv[z["index"] + 2:]:
            if (bullish and float(c[3]) <= z["top"]) or (not bullish and float(c[2]) >= z["bottom"]):
                z["mitigated"] = True
                break


def _fmt(v: float) -> float:
    return round(v, 2 if v >= 1 else 6)


@router.post("/draw-strategy", summary="Vizaton planin nga zonat SMC dhe kërkesa e përdoruesit")
async def draw_strategy(req: DrawStrategyRequest):
    symbol = _normalize_symbol(req.symbol)
    timeframe = req.timeframe.strip()
    intent = parse_intent(req.prompt or "")
    try:
        service = get_exchange_service()
        ticker = await service.fetch_ticker(symbol)
        ohlcv = await service.fetch_ohlcv(symbol, timeframe=timeframe, limit=CANDLE_COUNT)
        price = float(ticker.get("last_price") or 0.0)
        if price <= 0:
            raise HTTPException(status_code=400, detail=f"Nuk u lexua çmimi për {symbol}.")

        smc = SmartMoneyAnalyzer(ohlcv)
        zones = [dict(z, kind="OB") for z in smc.detect_order_blocks()]
        zones += [dict(z, kind="FVG") for z in smc.detect_fair_value_gaps()]
        _flag_mitigated(zones, ohlcv)

        def valid_side(z: Dict[str, Any]) -> bool:
            return z["top"] < price if "BULLISH" in z["type"] else z["bottom"] > price

        active = [z for z in zones if not z["mitigated"] and valid_side(z)]
        if intent["direction"]:
            wanted = "BULLISH" if intent["direction"] == "LONG" else "BEARISH"
            active = [z for z in active if wanted in z["type"]]
        if not active:
            raise HTTPException(status_code=404, detail="Nuk ka zonë të pamitiguar për këtë kërkesë.")
        active.sort(key=lambda z: abs(z["zone_price"] - price))

        analyzer = AITradingAnalyzer(
            price,
            [z for z in active if z["kind"] == "OB"],
            [z for z in active if z["kind"] == "FVG"],
        )
        setup = analyzer.generate_trade_setup()
        bullish = setup["bias"] == "BULLISH"
        sign = 1 if bullish else -1
        direction = "LONG" if bullish else "SHORT"
        entry, sl = setup["entry_price"], setup["stop_loss"]
        risk = abs(entry - sl)

        r1, r2 = {"scalp": (0.75, 1.5), "swing": (1.5, 3.0)}.get(intent["style"], (1.17, 2.33))
        tp1 = _fmt(entry + sign * risk * r1)
        tp2 = _fmt(entry + sign * risk * r2)

        # Leva: e kufizuar nga sistemi, nga "i sigurt" dhe nga distanca e SL
        sl_pct = risk / entry * 100.0
        requested = intent["leverage"]
        applied = min(requested, 2 if intent["safe"] else MAX_LEVERAGE)
        fits = max(1, math.floor(100.0 / (sl_pct * 1.25))) if sl_pct > 0 else 1
        applied = max(1, min(applied, fits))

        notes: List[str] = ["S'ka garanci fitimi."]
        if intent["style"] == "scalp":
            notes.append("'Shpejt' do të thotë objektiva më të afërt (1.5R), jo fitim më të sigurt.")
        if requested > applied:
            notes.append(f"Leva {requested}x u ul në {applied}x (maksimumi {MAX_LEVERAGE}x dhe SL para likuidimit).")
        if applied > 1:
            liq = _fmt(entry * (1 - sign / applied))
            notes.append(
                f"Me {applied}x: SL ≈ -{sl_pct * applied:.0f}% e marzhit, "
                f"TP2 ≈ +{abs(tp2 - entry) / entry * 100 * applied:.0f}%. Likuidimi afër {liq} (përafërt)."
            )
        best = active[0]
        notes.append(f"Zona më e afërt e pamitiguar: {best['kind']} {_fmt(best['bottom'])}-{_fmt(best['top'])}.")

        last = len(ohlcv) - 1
        good, bad = "#22C55E", "#EF4444"
        return {
            "symbol": symbol,
            "timeframe": timeframe,
            "direction": direction,
            "leverage": applied,
            "lines": [
                {"label": "Entry", "price": entry, "color": "#38BDF8", "style": "dashed"},
                {"label": "SL", "price": sl, "color": bad, "style": "solid"},
                {"label": "TP1", "price": tp1, "color": good, "style": "dashed"},
                {"label": "TP2", "price": tp2, "color": good, "style": "solid"},
            ],
            "zones": [
                {
                    "label": f"{'Bullish' if 'BULLISH' in z['type'] else 'Bearish'} {z['kind']}",
                    "type": z["kind"],
                    "top_price": z["top"],
                    "bottom_price": z["bottom"],
                    "start_index": z["index"],
                    "end_index": last,
                    "color": good if "BULLISH" in z["type"] else bad,
                }
                for z in active[:MAX_ZONES_DRAWN]
            ],
            "markers": [
                {
                    "candle_index": best["index"],
                    "text": f"{best['kind']} origin",
                    "position": "below" if bullish else "above",
                    "color": "#FFFFFF",
                }
            ],
            "trade_plan": {
                "title": f"{symbol} {timeframe} • {direction} • {applied}x",
                "entry_zone": f"{_fmt(best['bottom'])} - {_fmt(best['top'])}",
                "stop_loss": sl,
                "target_1": tp1,
                "target_2": tp2,
                "target_3": None,
                "risk_reward": f"1:{r2}",
                "invalidation": f"Mbyllje qiriu përtej {sl}",
                "reasoning": " ".join(notes),
            },
        }
    except HTTPException:
        raise
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except ConnectionError as exc:
        raise HTTPException(status_code=503, detail=str(exc))
    except Exception as exc:
        logger.error(f"Gabim te draw-strategy: {exc}")
        raise HTTPException(status_code=500, detail="Gabim i brendshëm në analizë.")
