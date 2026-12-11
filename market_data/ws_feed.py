import asyncio
import logging
from typing import Any, Awaitable, Callable, Dict, Optional

import ccxt.pro as ccxt

logger = logging.getLogger("DebuggingMarketFeed")

TickerCallback = Callable[[Dict[str, Any]], Awaitable[None]]


class MarketFeedEngine:
    def __init__(
        self,
        symbol: str = "BTC/USDT",
        on_ticker: Optional[TickerCallback] = None,
        reconnect_delay: float = 3.0,
    ):
        self.symbol = symbol.upper().strip()
        self.on_ticker = on_ticker
        self.reconnect_delay = max(0.5, float(reconnect_delay))
        self.exchange = ccxt.binance({
            "enableRateLimit": True,
        })
        self.is_streaming = False
        self._closed = False

    async def connect_and_stream(self) -> None:
        self.is_streaming = True
        self._closed = False
        logger.info(
            f"Nisja e transmetimit të të dhënave live për {self.symbol} nga bursa..."
        )

        try:
            while self.is_streaming:
                try:
                    ticker = await self.exchange.watch_ticker(self.symbol)
                    if not isinstance(ticker, dict):
                        continue

                    price = ticker.get("last")
                    volume = ticker.get("baseVolume")
                    timestamp = ticker.get("timestamp")

                    if price is None:
                        continue

                    logger.info(
                        f"[LIVE MARKET] {self.symbol} | Çmimi: {price} | Vëllimi: {volume} | Koha: {timestamp}"
                    )

                    if self.on_ticker is not None:
                        await self.on_ticker(ticker)

                except asyncio.CancelledError:
                    logger.info(
                        f"Transmetimi live për {self.symbol} u anullua."
                    )
                    self.is_streaming = False
                    break
                except Exception as e:
                    if not self.is_streaming:
                        break
                    logger.error(
                        f"Gabim në transmetimin e të dhënave të tregut për {self.symbol}: {e}. "
                        f"Riprovohet pas {self.reconnect_delay}s..."
                    )
                    await asyncio.sleep(self.reconnect_delay)
        finally:
            await self.close()

    async def stop(self) -> None:
        self.is_streaming = False

    async def close(self) -> None:
        self.is_streaming = False
        if self._closed:
            return
        self._closed = True
        try:
            await self.exchange.close()
            logger.info("Lidhja me tregun u mbyll me sukses.")
        except Exception as e:
            logger.error(f"Gabim gjatë mbylljes së lidhjes me tregun: {e}")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    feed = MarketFeedEngine("BTC/USDT")
    asyncio.run(feed.connect_and_stream())
