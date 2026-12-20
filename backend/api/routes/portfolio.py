from typing import Dict

from fastapi import APIRouter

from backend.api.routes.terminal import _lock, _paper, _sweep_triggers

router = APIRouter(prefix="/api/portfolio", tags=["Paper Portfolio"])


@router.get("/analytics", summary="Vlera reale e portofolit paper trading")
async def portfolio_analytics():
    async with _lock:
        prices = await _sweep_triggers()
        net_worth = float(_paper.balance)
        by_asset: Dict[str, float] = {"USDT": net_worth}

        for p in _paper.positions:
            entry = float(p["entry_price"])
            margin = float(p["amount_usd"])
            leverage = float(p.get("leverage", 1.0))
            price = prices.get(p["symbol"], entry)
            direction = 1 if p["side"] == "LONG" else -1
            move = (price - entry) / entry * direction if entry > 0 else 0.0
            value = max(0.0, margin + margin * leverage * move)
            asset = p["symbol"].split("/")[0]
            by_asset[asset] = by_asset.get(asset, 0.0) + value
            net_worth += value

        allocation = {
            name: round(value / net_worth * 100.0, 1)
            for name, value in by_asset.items()
            if net_worth > 0 and value > 0
        }
        return {
            "net_worth": round(net_worth, 2),
            "win_rate": 0.0,  # nuk ruhet historiku i tregtive të mbyllura
            "total_profit": round(net_worth - float(_paper.initial_balance), 2),
            "equity_curve": [],
            "allocation": allocation,
        }
