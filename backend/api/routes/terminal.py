import asyncio
import logging
from typing import Dict, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from backend.api.routes.analysis import _normalize_symbol, get_exchange_service
from execution.risk_manager import RiskManager
from portfolio.paper_trader import PaperTrader

logger = logging.getLogger("DebuggingEngine.TerminalRouter")

router = APIRouter(prefix="/api/terminal", tags=["Paper Trading Terminal"])

_paper = PaperTrader()
_risk = RiskManager(max_account_risk_pct=2.0, max_leverage=10.0)
_lock = asyncio.Lock()


class OrderRequest(BaseModel):
    symbol: str
    side: str
    order_type: str = "EXECUTION"
    leverage: int = Field(1, ge=1, le=100)
    quantity: float = Field(..., gt=0)
    limit_price: Optional[float] = None  # injorohet: plotësimi bëhet me çmimin live
    stop_loss: Optional[float] = None
    take_profit: Optional[float] = None


def _reply(order_id, status: str, message: str) -> dict:
    return {"order_id": str(order_id), "status": status, "message": message}


async def _live_price(symbol: str) -> float:
    try:
        ticker = await get_exchange_service().fetch_ticker(_normalize_symbol(symbol))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except ConnectionError as exc:
        raise HTTPException(status_code=503, detail=str(exc))
    price = float(ticker.get("last_price") or 0.0)
    if price <= 0:
        raise HTTPException(status_code=400, detail=f"Nuk u lexua çmimi për {symbol}.")
    return price


@router.post("/order", summary="Hap pozicion paper trading (pa para reale)")
async def place_order(order: OrderRequest):
    side = order.side.upper().strip()
    if side not in ("BUY", "SELL"):
        return _reply("", "REJECTED", "Side duhet të jetë BUY ose SELL.")

    symbol = _normalize_symbol(order.symbol)
    price = await _live_price(symbol)
    is_long = side == "BUY"
    sl, tp = order.stop_loss, order.take_profit

    if not sl or sl <= 0:
        return _reply("", "REJECTED", "Stop Loss është i detyrueshëm.")
    if (is_long and sl >= price) or (not is_long and sl <= price):
        return _reply("", "REJECTED", f"Stop Loss është në anën e gabuar të çmimit {price}.")
    if tp and ((is_long and tp <= price) or (not is_long and tp >= price)):
        return _reply("", "REJECTED", f"Take Profit është në anën e gabuar të çmimit {price}.")

    notional = order.quantity * price
    margin = notional / order.leverage

    async with _lock:
        check = _risk.validate_trade(
            balance=_paper.balance,
            entry_price=price,
            stop_loss=sl,
            amount_usd=notional,
            leverage=float(order.leverage),
        )
        if not check["approved"]:
            return _reply("", "REJECTED", check["reason"])

        before = len(_paper.positions)
        message = _paper.open_position(
            symbol,
            "LONG" if is_long else "SHORT",
            price,
            margin,
            sl,
            tp or 0.0,
            leverage=order.leverage,
        )
        if len(_paper.positions) == before:
            return _reply("", "REJECTED", message)
        position = _paper.positions[-1]
        balance = _paper.balance

    return _reply(
        position["id"],
        "FILLED",
        f"PAPER {position['side']} {order.quantity} {symbol} @ {price:,.2f} "
        f"({order.leverage}x). Balanca: ${balance:,.2f}",
    )


async def _sweep_triggers() -> Dict[str, float]:
    """Mbyll pozicionet që kanë prekur SL/TP. Kontrollohet vetëm kur kërkohen pozicionet."""
    prices: Dict[str, float] = {}
    for p in list(_paper.positions):
        symbol = p["symbol"]
        if symbol not in prices:
            try:
                prices[symbol] = await _live_price(symbol)
            except HTTPException:
                continue
        price = prices[symbol]
        sl = float(p.get("stop_loss") or 0.0)
        tp = float(p.get("take_profit") or 0.0)
        hit = None
        if p["side"] == "LONG":
            if sl > 0 and price <= sl:
                hit = sl
            elif tp > 0 and price >= tp:
                hit = tp
        else:
            if sl > 0 and price >= sl:
                hit = sl
            elif tp > 0 and price <= tp:
                hit = tp
        if hit is not None:
            logger.info(f"Pozicioni {p['id']} u mbyll automatikisht @ {hit}")
            _paper.close_position(p["id"], hit)
    return prices


@router.get("/positions", summary="Pozicionet e hapura dhe balanca")
async def list_positions():
    async with _lock:
        prices = await _sweep_triggers()
        items = []
        for p in _paper.positions:
            entry = float(p["entry_price"])
            margin = float(p["amount_usd"])
            lev = float(p.get("leverage", 1.0))
            price = prices.get(p["symbol"])
            pnl_usd = pnl_pct = 0.0
            if price and entry > 0:
                move = (price - entry) / entry * (1 if p["side"] == "LONG" else -1)
                pnl_usd = margin * lev * move
                pnl_pct = move * 100.0 * lev
            items.append(
                {
                    "id": p["id"],
                    "symbol": p["symbol"],
                    "side": p["side"],
                    "entry_price": entry,
                    "margin_usd": margin,
                    "leverage": lev,
                    "stop_loss": p.get("stop_loss"),
                    "take_profit": p.get("take_profit"),
                    "pnl_usd": round(pnl_usd, 2),
                    "pnl_percent": round(pnl_pct, 2),
                }
            )
        return {"status": "success", "balance": round(_paper.balance, 2), "positions": items}


@router.post("/positions/{position_id}/close", summary="Mbyll një pozicion me çmimin live")
async def close_position(position_id: int):
    async with _lock:
        target = next((p for p in _paper.positions if p.get("id") == position_id), None)
        if target is None:
            raise HTTPException(status_code=404, detail="Pozicioni nuk u gjet.")
        price = await _live_price(target["symbol"])
        message = _paper.close_position(position_id, price)
        return {"status": "success", "message": message, "balance": round(_paper.balance, 2)}
