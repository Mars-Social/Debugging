import logging
from typing import Any, Dict, List

import ccxt.async_support as ccxt

logger = logging.getLogger("DebuggingEngine.CCXTService")


class CCXTService:
    """
    Shërbimi asinkron për lidhjen me bursën (Binance) dhe marrjen e të dhënave OHLCV & Ticker.
    Përdor menaxhimin e ciklit të jetës (Lifespan) për të shmangur thirrjet e përsëritura të load_markets().
    """

    def __init__(self, exchange_id: str = "binance"):
        self.exchange_id = exchange_id.lower().strip()
        if not hasattr(ccxt, self.exchange_id):
            raise ValueError(f"Bursa '{self.exchange_id}' nuk mbështetet nga CCXT.")

        exchange_class = getattr(ccxt, self.exchange_id)
        self.exchange = exchange_class({
            "enableRateLimit": True,
            "options": {"defaultType": "spot"},
        })
        self._markets_loaded = False

    async def initialize(self) -> None:
        """
        Inicion lidhjen dhe ngarkon tregjet e bursës një herë të vetme në startup.
        """
        try:
            if not self._markets_loaded:
                await self.exchange.load_markets()
                self._markets_loaded = True
                logger.info(
                    f"Tregjet e {self.exchange_id} u ngarkuan dhe u memorizuan me sukses në startup."
                )
        except Exception as e:
            logger.error(
                f"Gabim kritik gjatë ngarkimit të tregjeve në CCXTService ({self.exchange_id}): {e}"
            )
            raise

    async def _ensure_symbol_supported(self, symbol: str) -> None:
        if not self._markets_loaded:
            await self.initialize()
        if self.exchange.markets and symbol not in self.exchange.markets:
            raise ValueError(
                f"Simboli '{symbol}' nuk ekziston ose nuk mbështetet në {self.exchange_id}."
            )

    async def fetch_ticker(self, symbol: str) -> Dict[str, Any]:
        """
        Tërheq çmimin aktual, vlerat e larta/të ulëta dhe volumin në kohë reale për një simbol të caktuar.
        """
        formatted_symbol = symbol.upper().strip()
        try:
            await self._ensure_symbol_supported(formatted_symbol)

            ticker = await self.exchange.fetch_ticker(formatted_symbol)
            last_price = ticker.get("last") or ticker.get("close") or 0.0

            return {
                "symbol": formatted_symbol,
                "last_price": float(last_price),
                "high": float(ticker.get("high") or last_price),
                "low": float(ticker.get("low") or last_price),
                "volume": float(ticker.get("baseVolume") or 0.0),
            }
        except ccxt.BadSymbol:
            logger.error(f"Simbol i gabuar i kërkuar: {formatted_symbol}")
            raise ValueError(f"Simboli i tregtimit '{formatted_symbol}' nuk u gjet në {self.exchange_id}.")
        except ccxt.NetworkError as ne:
            logger.error(f"Gabim rrjeti në fetch_ticker për {formatted_symbol}: {ne}")
            raise ConnectionError(f"Problem rrjeti me bursën {self.exchange_id}: {ne}")
        except Exception as e:
            logger.error(f"Gabim në fetch_ticker për {formatted_symbol}: {e}")
            raise

    async def fetch_ohlcv(
        self, symbol: str, timeframe: str = "1h", limit: int = 150
    ) -> List[List[Any]]:
        """
        Tërheq të dhënat historike të qirinjve (OHLCV) të nevojshme për zbulimin e Order Blocks dhe FVG.
        """
        formatted_symbol = symbol.upper().strip()
        try:
            await self._ensure_symbol_supported(formatted_symbol)
            ohlcv = await self.exchange.fetch_ohlcv(
                formatted_symbol, timeframe=timeframe, limit=limit
            )
            return ohlcv
        except ccxt.BadSymbol:
            logger.error(f"Simbol i gabuar i kërkuar për OHLCV: {formatted_symbol}")
            raise ValueError(f"Simboli i tregtimit '{formatted_symbol}' nuk u gjet në {self.exchange_id}.")
        except ccxt.NetworkError as ne:
            logger.error(
                f"Gabim rrjeti në fetch_ohlcv për {formatted_symbol} ({timeframe}): {ne}"
            )
            raise ConnectionError(f"Problem rrjeti me bursën {self.exchange_id}: {ne}")
        except Exception as e:
            logger.error(
                f"Gabim në fetch_ohlcv për {formatted_symbol} në timeframe {timeframe}: {e}"
            )
            raise

    async def close(self) -> None:
        """
        Mbyll në mënyrë të sigurt lidhjen asinkrone me bursën gjatë mbylljes së serverit (Shutdown).
        """
        if self.exchange:
            try:
                await self.exchange.close()
                logger.info(f"Lidhja e CCXTService për {self.exchange_id} u mbyll me sukses.")
            except Exception as e:
                logger.error(f"Gabim gjatë mbylljes së lidhjes së CCXTService: {e}")
