import asyncio
import logging
import sys
from typing import Any, Optional

import ccxt.async_support as ccxt

from bridge.websocket_server import UIBridgeServer
from intelligence.indicators import fetch_multi_timeframe_indicators
from intelligence.rag_pipeline import RAGPipeline
from intelligence.reasoning_engine import ReasoningEngine
from news_service import get_real_market_news
from portfolio.paper_trader import PaperTrader
from backend.api.routes.strategy import router as strategy_router
app.include_router(strategy_router)
from backend.api.routes.terminal import router as terminal_router
app.include_router(terminal_router)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger("DebuggingCore")


class DebuggingTerminal:
    def __init__(self):
        self.is_running = False
        self.exchange: Optional[ccxt.Exchange] = None
        self.rag: Optional[RAGPipeline] = None
        self.reasoning: Optional[ReasoningEngine] = None
        self.paper_trader: Optional[PaperTrader] = None
        self.ui_bridge: Optional[UIBridgeServer] = None
        self._bridge_task: Optional[asyncio.Task[Any]] = None
        logger.info("Initializing Debugging Terminal Architecture...")

    async def initialize_subsystems(self) -> None:
        logger.info("Loading local encryption vault and environment configurations...")

        logger.info("Verifying local vector database and knowledge base manuals...")
        try:
            self.rag = RAGPipeline()
            self.reasoning = ReasoningEngine(self.rag)
            self.paper_trader = PaperTrader()
            logger.info("Moduli RAG, Reasoning Engine dhe Paper Trader u ngarkuan me sukses.")
        except Exception as e:
            logger.error(f"Gabim gjatë ngarkimit të moduleve: {e}")

        logger.info("Connecting to real-time market data streams and broker gateways...")
        try:
            self.exchange = ccxt.binance({
                "enableRateLimit": True,
                "options": {"defaultType": "spot"},
            })
            await self.exchange.load_markets()
            logger.info("Lidhja me CCXT Gateway (Binance) u vendos me sukses.")
        except Exception as e:
            logger.error(f"Dështoi lidhja me bursën: {e}")
            self.exchange = None

        try:
            self.ui_bridge = UIBridgeServer()
            self._bridge_task = asyncio.create_task(self.ui_bridge.start())
            logger.info("UI Bridge Server u inicua me sukses në sfond.")
        except Exception as e:
            logger.error(f"Dështoi nisja e UI Bridge Server: {e}")
            self.ui_bridge = None

    async def fetch_price(self, symbol: str) -> Optional[float]:
        if not self.exchange:
            print("Bursa nuk është e inicializuar.")
            return None

        clean_symbol = symbol.upper().strip()
        try:
            ticker = await self.exchange.fetch_ticker(clean_symbol)
            last_price = ticker.get("last") if isinstance(ticker, dict) else None
            return float(last_price) if last_price is not None else None
        except Exception as e:
            print(f"Gabim në marrjen e çmimit për {clean_symbol}: {e}")
            return None

    async def fetch_market_news(self, symbol: Optional[str] = None, limit: int = 8) -> None:
        clean_symbol = symbol.upper().strip() if symbol else "BTC/USDT"
        print(f"Duke tërhequr lajmet reale të tregut për {clean_symbol}...")
        try:
            loop = asyncio.get_running_loop()
            articles = await loop.run_in_executor(
                None,
                lambda: get_real_market_news(symbol=clean_symbol, limit=limit),
            )
            if not articles:
                print("Nuk u gjetën lajme për momentin.")
                return

            print(f"--- LAJMET E TREGUT ({clean_symbol}) ---")
            for idx, item in enumerate(articles, start=1):
                title = item.get("title", "Pa titull")
                source = item.get("source", "Burim")
                time_ago = item.get("timeAgo", "")
                summary = item.get("summary", "")
                url = item.get("url", "")
                print(f"{idx}. [{source}] {title} ({time_ago})")
                if summary:
                    print(f"   {summary}")
                if url:
                    print(f"   Link: {url}")
            print("--------------------------------------")

            if self.ui_bridge:
                await self.ui_bridge.broadcast({
                    "type": "news",
                    "symbol": clean_symbol,
                    "data": articles,
                })
        except Exception as e:
            print(f"Gabim gjatë marrjes së lajmeve: {e}")

    async def query_knowledge_base(self, query_text: str) -> None:
        if not self.rag:
            print("Sistemi RAG nuk është i gatshëm.")
            return

        print(f"Duke analizuar dokumentet për: '{query_text}'...")
        try:
            loop = asyncio.get_running_loop()
            response = await loop.run_in_executor(None, self.rag.query, query_text)
            print("--- REZULTATI I ANALIZËS SË RAG ---")
            print(response)
            print("-----------------------------------")
        except Exception as e:
            print(f"Gabim gjatë pyetjes së RAG: {e}")

    async def analyze_market_setup(self, args_text: str) -> None:
        if not self.reasoning:
            print("Reasoning Engine nuk është i gatshëm.")
            return
        if not self.exchange:
            print("Bursa nuk është e inicializuar.")
            return

        parts = args_text.strip().split(maxsplit=1)
        if len(parts) < 2:
            print("Përdorimi: analyze [simbol] [strategjia] (p.sh. analyze BTC/USDT SFP)")
            return

        symbol = parts[0].upper().strip()
        strategy = parts[1].strip()

        print(f"Duke mbledhur të dhënat e tregut (Multi-Timeframe) dhe rregullat për {symbol}...")

        price = await self.fetch_price(symbol)
        if price is None:
            print(f"Nuk u arrit të merrej çmimi për {symbol}.")
            return

        indicators = await fetch_multi_timeframe_indicators(symbol, self.exchange)

        try:
            analysis_result = self.reasoning.evaluate_setup(symbol, strategy, price, indicators)
            print(analysis_result)

            if self.ui_bridge:
                await self.ui_bridge.broadcast({
                    "type": "analysis",
                    "symbol": symbol,
                    "data": analysis_result,
                })
        except Exception as e:
            print(f"Gabim gjatë analizës së setup-it: {e}")

    async def handle_trade_command(self, args_text: str) -> None:
        if not self.paper_trader:
            print("Paper Trader nuk është i gatshëm.")
            return

        parts = args_text.strip().split()
        if len(parts) < 3:
            print("Përdorimi: trade [simbol] [LONG/SHORT] [vlera_usd] [sl (opsionale)] [tp (opsionale)]")
            return

        symbol = parts[0].upper().strip()
        side = parts[1].upper().strip()
        if side not in ("LONG", "SHORT"):
            print("Drejtimi duhet të jetë LONG ose SHORT.")
            return

        try:
            amount_usd = float(parts[2])
            if amount_usd <= 0:
                print("Vlera USD duhet të jetë numër pozitiv.")
                return
        except ValueError:
            print("Vlera USD duhet të jetë numër.")
            return

        entry_price = await self.fetch_price(symbol)
        if not entry_price:
            print(f"Nuk u arrit të merrej çmimi për {symbol}.")
            return

        try:
            sl = (
                float(parts[3])
                if len(parts) > 3
                else (entry_price * 0.985 if side == "LONG" else entry_price * 1.015)
            )
            tp = (
                float(parts[4])
                if len(parts) > 4
                else (entry_price * 1.030 if side == "LONG" else entry_price * 0.970)
            )
        except ValueError:
            print("Vlerat e SL dhe TP duhet të jenë numra.")
            return

        try:
            result_msg = self.paper_trader.open_position(
                symbol, side, entry_price, amount_usd, sl, tp
            )
            print(result_msg)
        except Exception as e:
            print(f"Gabim gjatë hapjes së pozicionit: {e}")

    async def handle_close_command(self, args_text: str) -> None:
        if not self.paper_trader:
            print("Paper Trader nuk është i gatshëm.")
            return

        try:
            position_id = int(args_text.strip())
        except ValueError:
            print("Përdorimi: close [id_e_pozicionit] (p.sh. close 1)")
            return

        positions = getattr(self.paper_trader, "positions", [])
        target_pos = None
        if isinstance(positions, list):
            for p in positions:
                if isinstance(p, dict) and p.get("id") == position_id:
                    target_pos = p
                    break
        elif isinstance(positions, dict):
            target_pos = positions.get(position_id)

        if not target_pos or not isinstance(target_pos, dict) or not target_pos.get("symbol"):
            print(f"Pozicioni me ID {position_id} nuk u gjet.")
            return

        pos_symbol = str(target_pos["symbol"]).upper().strip()
        exit_price = await self.fetch_price(pos_symbol)
        if not exit_price:
            print(f"Nuk u arrit të merrej çmimi i daljes për {pos_symbol}.")
            return

        try:
            result_msg = self.paper_trader.close_position(position_id, exit_price)
            print(result_msg)
        except Exception as e:
            print(f"Gabim gjatë mbylljes së pozicionit: {e}")

    async def start_server(self) -> None:
        self.is_running = True
        logger.info("Debugging Enterprise Server running successfully.")
        logger.info("Waiting for incoming client connections from UI bridge...")
        print("\n--- DEBUGGING ENTERPRISE TERMINAL ---")
        print("Komandat e disponueshme:")
        print("  status                       - Shfaq gjendjen e sistemit")
        print("  price [simbol]               - Shfaq çmimin real")
        print("  news [simbol]                - Shfaq lajme reale nga gazetat dhe Debugging")
        print("  ask [pyetja]                 - Pyet dokumentet PDF në Knowledge Base")
        print("  analyze [simb] [strat]       - Analizë e kombinuar Multi-Timeframe & RAG")
        print("  trade [simb] [L/S] [usd]     - Hap pozicion Paper Trading")
        print("  portfolio                    - Shfaq balancën dhe pozicionet e hapura")
        print("  close [id]                   - Mbyll një pozicion të hapur")
        print("  help                         - Shfaq ndihmën")
        print("  exit                         - Mbyll sistemin\n")

        try:
            loop = asyncio.get_running_loop()
            while self.is_running:
                command = await loop.run_in_executor(None, input, "Debugging> ")

                parts = command.strip().split(maxsplit=1)
                if not parts:
                    continue

                cmd = parts[0].lower()
                arg = parts[1] if len(parts) > 1 else ""

                if cmd == "exit":
                    logger.info("Komanda exit u ekzekutua.")
                    break
                elif cmd == "help":
                    print("Komandat: status, price, news, ask, analyze, trade, portfolio, close, help, exit")
                elif cmd == "status":
                    bursa_status = "Lidhur" if self.exchange else "Pa lidhje"
                    rag_status = "Aktiv" if self.rag else "Jo aktiv"
                    portfolio_status = "Aktiv" if self.paper_trader else "Jo aktiv"
                    bridge_status = (
                        "Aktiv"
                        if (self.ui_bridge and self._bridge_task and not self._bridge_task.done())
                        else "Jo aktiv"
                    )
                    print(
                        f"Sistemi: Aktiv | Bursa: {bursa_status} | RAG: {rag_status} | "
                        f"Portfolio: {portfolio_status} | UI Bridge: {bridge_status}"
                    )
                elif cmd == "price":
                    if arg:
                        clean_arg = arg.upper().strip()
                        p = await self.fetch_price(clean_arg)
                        if p is not None:
                            print(f"Çmimi Aktual për {clean_arg}: ${p:,.2f}")
                    else:
                        print("Përdorimi: price BTC/USDT")
                elif cmd == "news":
                    await self.fetch_market_news(symbol=arg if arg else "BTC/USDT", limit=8)
                elif cmd == "ask":
                    if arg:
                        await self.query_knowledge_base(arg)
                    else:
                        print("Përdorimi: ask What is SFP?")
                elif cmd == "analyze":
                    if arg:
                        await self.analyze_market_setup(arg)
                    else:
                        print("Përdorimi: analyze BTC/USDT SFP")
                elif cmd == "trade":
                    if arg:
                        await self.handle_trade_command(arg)
                    else:
                        print("Përdorimi: trade BTC/USDT LONG 500")
                elif cmd == "portfolio":
                    if self.paper_trader:
                        print(self.paper_trader.get_portfolio_status())
                    else:
                        print("Paper Trader nuk është i gatshëm.")
                elif cmd == "close":
                    if arg:
                        await self.handle_close_command(arg)
                    else:
                        print("Përdorimi: close 1")
                else:
                    print(f"Komandë e panjohur: '{command}'. Shkruaj 'help'.")

        except (asyncio.CancelledError, EOFError):
            logger.info("Shutdown signal received. Stopping services gracefully...")
        finally:
            await self.stop()

    async def stop(self) -> None:
        self.is_running = False

        if self._bridge_task and not self._bridge_task.done():
            self._bridge_task.cancel()
            try:
                await self._bridge_task
            except asyncio.CancelledError:
                pass

        if self.ui_bridge and hasattr(self.ui_bridge, "stop"):
            try:
                await self.ui_bridge.stop()
            except Exception as e:
                logger.error(f"Gabim gjatë ndalimit të UI Bridge Server: {e}")

        if self.exchange:
            try:
                await self.exchange.close()
                logger.info("Lidhja me CCXT u mbyll me sukses.")
            except Exception as e:
                logger.error(f"Gabim gjatë mbylljes së bursës: {e}")

        logger.info("Debugging Terminal shut down completely.")


async def main() -> None:
    terminal = DebuggingTerminal()
    await terminal.initialize_subsystems()
    await terminal.start_server()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Terminal interrupted by user.")
