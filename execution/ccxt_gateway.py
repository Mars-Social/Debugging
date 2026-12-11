import logging
from typing import Any, Dict, Optional

import ccxt.async_support as ccxt

logger = logging.getLogger("DebuggingEngine.CCXTGateway")


class CCXTGateway:
    def __init__(
        self,
        exchange_id: str = "binance",
        api_key: Optional[str] = None,
        secret: Optional[str] = None,
        sandbox: bool = True,
    ):
        self.exchange_id = exchange_id.lower().strip()
        if not hasattr(ccxt, self.exchange_id):
            raise ValueError(f"Bursa '{self.exchange_id}' nuk mbështetet nga CCXT.")

        exchange_class = getattr(ccxt, self.exchange_id)
        config: Dict[str, Any] = {
            "enableRateLimit": True,
        }
        if api_key and secret:
            config["apiKey"] = api_key
            config["secret"] = secret

        self.exchange = exchange_class(config)
        self._markets_loaded = False

        if sandbox and self.exchange.has.get("sandbox"):
            self.exchange.set_sandbox_mode(True)
            logger.info(f"Bursa {self.exchange_id} u vu në modalitetin Sandbox / Testnet.")

    async def initialize(self) -> None:
        if not self._markets_loaded:
            await self.exchange.load_markets()
            self._markets_loaded = True
            logger.info(f"Tregjet për {self.exchange_id} u ngarkuan me sukses në CCXTGateway.")

    async def fetch_current_price(self, symbol: str) -> float:
        formatted_symbol = symbol.upper().strip()
        try:
            if not self._markets_loaded:
                await self.initialize()

            ticker = await self.exchange.fetch_ticker(formatted_symbol)
            raw_price = ticker.get("last") if ticker.get("last") is not None else ticker.get("close")
            if raw_price is None:
                raise ValueError(f"Çmimi aktual nuk është i disponueshëm për {formatted_symbol}.")

            return float(raw_price)
        except Exception as e:
            logger.error(f"Gabim në marrjen e çmimit nga CCXTGateway për {formatted_symbol}: {e}")
            raise

    async def place_order(
        self,
        symbol: str,
        side: str,
        order_type: str,
        amount: float,
        price: Optional[float] = None,
    ) -> Dict[str, Any]:
        formatted_symbol = symbol.upper().strip()
        normalized_side = side.lower().strip()
        normalized_type = order_type.lower().strip()

        if normalized_side not in ("buy", "sell"):
            raise ValueError(f"Kahu i porosisë i pavlefshëm: '{side}'.")
        if normalized_type not in ("market", "limit"):
            raise ValueError(f"Lloji i porosisë i pavlefshëm: '{order_type}'.")
        if amount <= 0:
            raise ValueError(f"Sasia duhet të jetë më e madhe se 0: {amount}.")
        if normalized_type == "limit" and (price is None or price <= 0):
            raise ValueError("Për porositë LIMIT kërkohet një çmim pozitiv.")

        if not self._markets_loaded:
            await self.initialize()

        if not self.exchange.apiKey or not self.exchange.secret:
            raise PermissionError("Mungojnë çelësat API (apiKey/secret) për ekzekutimin e porosisë në bursë.")

        return await self.exchange.create_order(
            symbol=formatted_symbol,
            type=normalized_type,
            side=normalized_side,
            amount=float(amount),
            price=float(price) if normalized_type == "limit" and price is not None else None,
        )

    async def close(self) -> None:
        if self.exchange:
            try:
                await self.exchange.close()
                logger.info("Lidhja e CCXTGateway u mbyll.")
            except Exception as e:
                logger.error(f"Gabim gjatë mbylljes së lidhjes së CCXTGateway: {e}")
