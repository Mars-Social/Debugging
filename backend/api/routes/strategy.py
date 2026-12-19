import logging
from typing import Any, Dict, List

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


class DrawStrategyRequest(BaseModel):
    symbol: str = "BTC/USDT"
    timeframe: str = "15m"
    prompt: str = ""  # nuk përdoret: drejtimi del nga struktura e tregut
    use_rag: bool = True  # nuk përdoret ende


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


@router.post("/draw-strategy", summary="Vizaton planin nga zonat e pamitiguara SMC")
async def draw_strategy(req: DrawStrategyRequest):
    symbol = _normalize_symbol(req.symbol)
    timeframe = req.timeframe.strip()
    try:
        service = get_exchange_service()
        ticker = await service.fetch_ticker(symbol)
        ohlcv = await service.fetch_ohlcv(symbol, timeframe=timeframe, limit=CANDLE_COUNT)
        price = float(ticker.get("last_price") or 0.0)
        if price <= 0:
            raise HTTPException(status_code=400, detail=f"Nuk u lexua çmimi për {symbol}.")

        smc = SmartMoneyAnalyzer(ohlcv)
        obs = [dict(z, kind="OB") for z in smc.detect_order_blocks()]
        fvgs = [dict(z, kind="FVG") for z in smc.detect_fair_value_gaps()]
        zones = obs + fvgs
        _flag_mitigated(zones, ohlcv)

        def valid_side(z: Dict[str, Any]) -> bool:
            # zonë blerëse poshtë çmimit, zonë shitëse sipër çmimit
            return z["top"] < price if "BULLISH" in z["type"] else z["bottom"] > price

        active = [z for z in zones if not z["mitigated"] and valid_side(z)]
        if not active:
            raise HTTPException(status_code=404, detail="Nuk ka zonë të pamitiguar. Nuk ka plan.")
        active.sort(key=lambda z: abs(z["zone_price"] - price))

        analyzer = AITradingAnalyzer(
            price,
            [z for z in active if z["kind"] == "OB"],
            [z for z in active if z["kind"] == "FVG"],
        )
        setup = analyzer.generate_trade_setup()
        bullish = setup["bias"] == "BULLISH"
        direction = "LONG" if bullish else "SHORT"
        entry, sl, tp2 = setup["entry_price"], setup["stop_loss"], setup["take_profit"]
        tp1 = _fmt(entry + (tp2 - entry) * 0.5)
        best = active[0]
        last = len(ohlcv) - 1
        good, bad = "#22C55E", "#EF4444"

        return {
            "symbol": symbol,
            "timeframe": timeframe,
            "direction": direction,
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
                "title": f"{symbol} {timeframe} • {direction}",
                "entry_zone": f"{_fmt(best['bottom'])} - {_fmt(best['top'])}",
                "stop_loss": sl,
                "target_1": tp1,
                "target_2": tp2,
                "target_3": None,
                "risk_reward": setup["risk_reward_ratio"],
                "invalidation": f"Mbyllje qiriu përtej {sl}",
                "reasoning": (
                    f"Zona e pamitiguar më e afërt: {best['kind']} "
                    f"{_fmt(best['bottom'])}-{_fmt(best['top'])}. Hyrja në mesin e zonës, "
                    "SL pas saj. Plan mekanik nga struktura, jo parashikim dhe jo i testuar historikisht."
                ),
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
