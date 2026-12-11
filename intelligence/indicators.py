import asyncio
import logging
from typing import Any, Dict, List

import ccxt.async_support as ccxt
import pandas as pd

logger = logging.getLogger("DebuggingEngine.Indicators")


def calculate_rsi_sma(ohlcv: List[List[Any]]) -> Dict[str, Any]:
    if not ohlcv or len(ohlcv) < 20:
        raise ValueError(
            f"Të dhënat OHLCV janë të pamjaftueshme për llogaritjen e RSI/SMA (u morën {len(ohlcv) if ohlcv else 0} qirinj, duhen të paktën 20)."
        )

    df = pd.DataFrame(
        ohlcv, columns=["timestamp", "open", "high", "low", "close", "volume"]
    )
    df["close"] = pd.to_numeric(df["close"], errors="coerce")
    df = df.dropna(subset=["close"]).reset_index(drop=True)

    if len(df) < 20:
        raise ValueError("Të dhënat e mbylljes (close) të vlefshme janë më pak se 20.")

    delta = df["close"].diff()
    gain = delta.clip(lower=0.0).rolling(window=14).mean()
    loss = (-delta.clip(upper=0.0)).rolling(window=14).mean()

    # Llogaritja e sigurt e RSI pa division-by-zero ose NaN në rreshtin e fundit
    rsi_series = pd.Series(index=df.index, dtype="float64")
    both_zero = (gain == 0) & (loss == 0)
    loss_zero = (loss == 0) & (~both_zero)
    normal_mask = (~both_zero) & (~loss_zero)

    rsi_series[both_zero] = 50.0
    rsi_series[loss_zero] = 100.0
    rs = gain[normal_mask] / loss[normal_mask]
    rsi_series[normal_mask] = 100.0 - (100.0 / (1.0 + rs))

    sma_20_series = df["close"].rolling(window=20).mean()

    current_rsi = float(rsi_series.iloc[-1])
    sma_20 = float(sma_20_series.iloc[-1])
    current_price = float(df["close"].iloc[-1])

    trend = "BULLISH" if current_price > sma_20 else "BEARISH"

    return {
        "rsi": round(current_rsi, 2),
        "sma_20": round(sma_20, 2),
        "trend": trend,
    }


async def fetch_indicators(symbol: str, exchange: ccxt.Exchange) -> Dict[str, Any]:
    formatted_symbol = symbol.upper().strip()
    try:
        ohlcv = await exchange.fetch_ohlcv(formatted_symbol, timeframe="1h", limit=50)
        return calculate_rsi_sma(ohlcv)
    except Exception as e:
        logger.error(f"Gabim në fetch_indicators për {formatted_symbol}: {e}")
        return {"error": str(e)}


async def fetch_multi_timeframe_indicators(
    symbol: str, exchange: ccxt.Exchange
) -> Dict[str, Any]:
    formatted_symbol = symbol.upper().strip()
    try:
        ohlcv_htf, ohlcv_ltf = await asyncio.gather(
            exchange.fetch_ohlcv(formatted_symbol, timeframe="4h", limit=50),
            exchange.fetch_ohlcv(formatted_symbol, timeframe="15m", limit=50),
        )

        htf_data = calculate_rsi_sma(ohlcv_htf)
        ltf_data = calculate_rsi_sma(ohlcv_ltf)

        return {
            "htf_4h": htf_data,
            "ltf_15m": ltf_data,
        }
    except Exception as e:
        logger.error(
            f"Gabim në fetch_multi_timeframe_indicators për {formatted_symbol}: {e}"
        )
        return {"error": str(e)}
