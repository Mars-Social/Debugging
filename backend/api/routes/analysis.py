import logging
from fastapi import APIRouter, HTTPException, Path, Query

from backend.ai.analyzer import AITradingAnalyzer
from backend.indicators.smart_money import SmartMoneyAnalyzer
from backend.services.ccxt_service import CCXTService

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("DebuggingEngine.AnalysisRouter")

router = APIRouter(
    prefix="/api/v1/analysis",
    tags=["Smart Money Analysis & AI Engine"],
    responses={404: {"description": "Nuk u gjet"}},
)

_shared_exchange_service: CCXTService | None = None


def get_exchange_service() -> CCXTService:
    global _shared_exchange_service
    if _shared_exchange_service is None:
        _shared_exchange_service = CCXTService(exchange_id="binance")
    return _shared_exchange_service


def _normalize_symbol(symbol: str) -> str:
    formatted = symbol.upper().strip()
    if "/" not in formatted and len(formatted) > 3:
        for quote in ("USDT", "USDC", "BUSD", "USD"):
            if formatted.endswith(quote) and len(formatted) > len(quote):
                base = formatted[: -len(quote)]
                return f"{base}/{quote}"
    return formatted


@router.get("/ticker/{symbol:path}", summary="Tërheq vetëm çmimin live (Ticker)")
async def get_live_ticker(
    symbol: str = Path(..., description="Çifti i tregtimit, p.sh. BTC/USDT ose BTCUSDT"),
):
    exchange_service = get_exchange_service()
    try:
        formatted_symbol = _normalize_symbol(symbol)
        ticker = await exchange_service.fetch_ticker(formatted_symbol)
        return {
            "status": "success",
            "symbol": formatted_symbol,
            "ticker": ticker,
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Gabim te rruga e ticker-it: {str(e)}")
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/{symbol:path}", summary="Kryen analizën e plotë SMC dhe AI për çdo monedhë")
async def get_market_analysis(
    symbol: str = Path(..., description="Simboli i tregut, p.sh. BTC/USDT ose BTCUSDT"),
    timeframe: str = Query("1h", description="Intervali kohor (p.sh. 1m, 15m, 1h, 4h, 1d)"),
    limit: int = Query(150, ge=10, le=500, description="Numri i qirinjve historikë për analizë"),
):
    exchange_service = get_exchange_service()

    try:
        formatted_symbol = _normalize_symbol(symbol)
        logger.info(f"Duke filluar analizën e plotë për simbolin: {formatted_symbol} ({timeframe})...")

        ticker_data = await exchange_service.fetch_ticker(formatted_symbol)
        ohlcv_data = await exchange_service.fetch_ohlcv(formatted_symbol, timeframe=timeframe, limit=limit)

        current_price = ticker_data.get("last_price") or ticker_data.get("last")
        if not current_price:
            raise HTTPException(
                status_code=400,
                detail=f"Nuk mund të lexohej çmimi aktual për {formatted_symbol}.",
            )

        smc_analyzer = SmartMoneyAnalyzer(ohlcv_data)
        order_blocks = smc_analyzer.detect_order_blocks()
        fair_value_gaps = smc_analyzer.detect_fair_value_gaps()

        ai_analyzer = AITradingAnalyzer(current_price, order_blocks, fair_value_gaps)
        scored_zones = ai_analyzer.evaluate_confluence()
        trade_setup = ai_analyzer.generate_trade_setup()
        market_narrative = ai_analyzer.generate_market_narrative()

        return {
            "status": "success",
            "symbol": formatted_symbol,
            "timeframe": timeframe,
            "current_price": current_price,
            "ticker": ticker_data,
            "market_structure": {
                "order_blocks": order_blocks,
                "fair_value_gaps": fair_value_gaps,
                "total_zones": len(order_blocks) + len(fair_value_gaps),
            },
            "ai_analysis": {
                "narrative": market_narrative,
                "scored_zones": scored_zones,
                "trade_setup": trade_setup,
            },
            "raw_ohlcv": ohlcv_data,
        }

    except HTTPException:
        raise
    except ValueError as ve:
        logger.error(f"Gabim validimi te rruga e analizës: {str(ve)}")
        raise HTTPException(status_code=400, detail=str(ve))
    except ConnectionError as ce:
        logger.error(f"Gabim komunikimi me bursën: {str(ce)}")
        raise HTTPException(
            status_code=503,
            detail=f"Shërbimi i bursës nuk është i disponueshëm: {str(ce)}",
        )
    except Exception as e:
        logger.critical(f"Gabim i papritur në server: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"Gabim i brendshëm në sistemin e Debugging: {str(e)}",
        )
