import logging

logger = logging.getLogger("DebuggingEngine.AIAnalyzer")


class AITradingAnalyzer:
    def __init__(self, current_price: float, order_blocks: list, fair_value_gaps: list):
        self.current_price = float(current_price) if current_price and current_price > 0 else 1.0
        self.order_blocks = order_blocks or []
        self.fair_value_gaps = fair_value_gaps or []

    def _is_zone_mitigated(self, zone: dict, bias: str, top: float, bottom: float) -> bool:
        if bool(zone.get("mitigated", False)):
            return True
        if "BULLISH" in bias and self.current_price < bottom:
            return True
        if "BEARISH" in bias and self.current_price > top:
            return True
        return False

    def evaluate_confluence(self) -> list:
        scored_zones = []

        try:
            for ob in self.order_blocks:
                top = float(ob.get("top", self.current_price))
                bottom = float(ob.get("bottom", self.current_price))
                zone_price = float(ob.get("zone_price", (top + bottom) / 2.0))
                bias = str(ob.get("type", "BULLISH")).upper()

                if self._is_zone_mitigated(ob, bias, top, bottom):
                    continue

                distance_pct = round(abs(zone_price - self.current_price) / self.current_price * 100.0, 2)
                base_score = max(50.0, 100.0 - (distance_pct * 3.5))
                confidence = min(96.0, round(base_score, 1))

                scored_zones.append({
                    "zone_type": "ORDER_BLOCK",
                    "bias": bias,
                    "price_level": round(zone_price, 4),
                    "top": top,
                    "bottom": bottom,
                    "distance_to_price_pct": distance_pct,
                    "ai_confidence_score": confidence,
                })

            for fvg in self.fair_value_gaps:
                top = float(fvg.get("top", self.current_price))
                bottom = float(fvg.get("bottom", self.current_price))
                zone_price = float(fvg.get("zone_price", (top + bottom) / 2.0))
                bias = str(fvg.get("type", "BULLISH")).upper()

                if self._is_zone_mitigated(fvg, bias, top, bottom):
                    continue

                distance_pct = round(abs(zone_price - self.current_price) / self.current_price * 100.0, 2)
                base_score = max(45.0, 95.0 - (distance_pct * 3.0))
                confidence = min(94.0, round(base_score, 1))

                scored_zones.append({
                    "zone_type": "FAIR_VALUE_GAP",
                    "bias": bias,
                    "price_level": round(zone_price, 4),
                    "top": top,
                    "bottom": bottom,
                    "distance_to_price_pct": distance_pct,
                    "ai_confidence_score": confidence,
                })

            scored_zones.sort(key=lambda x: x["distance_to_price_pct"])

        except Exception as e:
            logger.error(f"Gabim gjatë llogaritjes së konfluencës SMC: {e}")

        return scored_zones

    def generate_trade_setup(self) -> dict:
        scored_zones = self.evaluate_confluence()

        if not scored_zones:
            return {
                "bias": "NEUTRAL",
                "entry_price": round(self.current_price, 2),
                "stop_loss": round(self.current_price * 0.99, 2),
                "take_profit": round(self.current_price * 1.02, 2),
                "risk_reward_ratio": "1:2.0",
                "confidence_score": 50.0,
            }

        best_zone = scored_zones[0]
        bias = best_zone["bias"].upper()
        top = best_zone["top"]
        bottom = best_zone["bottom"]
        entry = best_zone["price_level"]

        if "BULLISH" in bias:
            stop_loss = round(bottom * 0.997, 2)
            risk = entry - stop_loss
            if risk <= 0:
                risk = max(entry * 0.01, 0.01)
            reward = risk * 2.33
            take_profit = round(entry + reward, 2)
            trade_bias = "BULLISH"
        else:
            stop_loss = round(top * 1.003, 2)
            risk = stop_loss - entry
            if risk <= 0:
                risk = max(entry * 0.01, 0.01)
            reward = risk * 2.33
            take_profit = round(max(0.01, entry - reward), 2)
            trade_bias = "BEARISH"

        actual_risk = abs(entry - stop_loss)
        actual_reward = abs(take_profit - entry)
        rr_ratio = round(actual_reward / actual_risk, 2) if actual_risk > 0 else 2.0

        return {
            "bias": trade_bias,
            "entry_price": entry,
            "stop_loss": stop_loss,
            "take_profit": take_profit,
            "risk_reward_ratio": f"1:{rr_ratio}",
            "confidence_score": best_zone["ai_confidence_score"],
        }

    def generate_market_narrative(self) -> str:
        active_obs = [ob for ob in self.order_blocks if not ob.get("mitigated", False)]
        active_fvgs = [fvg for fvg in self.fair_value_gaps if not fvg.get("mitigated", False)]

        if not active_obs and not active_fvgs:
            return (
                f"Tregu ndodhet në fazë konsolidimi pranë ${self.current_price:,.2f}. "
                f"Nuk u gjetën zona aktive të pamitiguara në këtë strukturë."
            )

        return (
            f"Analiza SMC identifikoi {len(active_obs)} Order Blocks aktive dhe {len(active_fvgs)} FVG të pamitiguara. "
            f"Çmimi aktual (${self.current_price:,.2f}) po vlerësohet në raport me këto zona likuiditeti për ekzekutim të saktë."
        )
