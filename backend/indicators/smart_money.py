import logging
from typing import Any, Dict, List

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("DebuggingEngine.SmartMoneyAnalyzer")


class SmartMoneyAnalyzer:
    def __init__(self, ohlcv_data: List[List[Any]]):
        self.ohlcv = ohlcv_data
        self._validate_data()

    def _validate_data(self) -> None:
        if not self.ohlcv or len(self.ohlcv) < 5:
            raise ValueError(
                "Të dhëna të pamjaftueshme OHLCV për të kryer analizën SMC (Kërkohen të paktën 5 qirinj)."
            )
        for candle in self.ohlcv:
            if not isinstance(candle, (list, tuple)) or len(candle) < 6:
                raise ValueError("Çdo qiri OHLCV duhet të ketë të paktën 6 vlera: [ts, open, high, low, close, volume].")

    def detect_fair_value_gaps(self) -> List[Dict[str, Any]]:
        """
        Zbulon Fair Value Gaps (FVG) - Imbalancat e çmimit në treg.
        """
        fvgs: List[Dict[str, Any]] = []

        for i in range(2, len(self.ohlcv)):
            c0 = self.ohlcv[i - 2]
            c1 = self.ohlcv[i - 1]
            c2 = self.ohlcv[i]

            h_0 = float(c0[2])
            l_0 = float(c0[3])
            h_2 = float(c2[2])
            l_2 = float(c2[3])

            if l_2 > h_0:
                fvgs.append({
                    "type": "BULLISH_FVG",
                    "timestamp": c1[0],
                    "top": l_2,
                    "bottom": h_0,
                    "zone_price": (l_2 + h_0) / 2.0,
                    "mitigated": False,
                    "index": i - 1,
                })
            elif h_2 < l_0:
                fvgs.append({
                    "type": "BEARISH_FVG",
                    "timestamp": c1[0],
                    "top": l_0,
                    "bottom": h_2,
                    "zone_price": (l_0 + h_2) / 2.0,
                    "mitigated": False,
                    "index": i - 1,
                })

        logger.info(f"U zbuluan {len(fvgs)} Fair Value Gaps (FVG).")
        return fvgs

    def detect_order_blocks(self, volume_threshold_multiplier: float = 1.5) -> List[Dict[str, Any]]:
        """
        Zbulon Order Blocks (OB) të shoqëruar me lëvizje impulsive dhe vëllim mbi mesataren.
        """
        order_blocks: List[Dict[str, Any]] = []

        volumes = [float(candle[5]) for candle in self.ohlcv]
        avg_volume = sum(volumes) / len(volumes) if volumes else 0.0
        if avg_volume <= 0:
            return order_blocks

        for i in range(1, len(self.ohlcv)):
            prev_candle = self.ohlcv[i - 1]
            curr_candle = self.ohlcv[i]

            ts_p, o_p, h_p, l_p, c_p, _ = (
                prev_candle[0],
                float(prev_candle[1]),
                float(prev_candle[2]),
                float(prev_candle[3]),
                float(prev_candle[4]),
                float(prev_candle[5]),
            )
            _, o_c, _, _, c_c, v_c = (
                curr_candle[0],
                float(curr_candle[1]),
                float(curr_candle[2]),
                float(curr_candle[3]),
                float(curr_candle[4]),
                float(curr_candle[5]),
            )

            body_p = abs(c_p - o_p)
            body_c = abs(c_c - o_c)

            is_strong_displacement = (body_c > (body_p * 1.2)) and (v_c > (avg_volume * volume_threshold_multiplier))

            if is_strong_displacement:
                if c_p < o_p and c_c > o_c:
                    order_blocks.append({
                        "type": "BULLISH_OB",
                        "timestamp": ts_p,
                        "top": h_p,
                        "bottom": l_p,
                        "zone_price": (h_p + l_p) / 2.0,
                        "mitigated": False,
                        "index": i - 1,
                    })
                elif c_p > o_p and c_c < o_c:
                    order_blocks.append({
                        "type": "BEARISH_OB",
                        "timestamp": ts_p,
                        "top": h_p,
                        "bottom": l_p,
                        "zone_price": (h_p + l_p) / 2.0,
                        "mitigated": False,
                        "index": i - 1,
                    })

        logger.info(f"U zbuluan {len(order_blocks)} Order Blocks (OB).")
        return order_blocks

    def run_full_analysis(self) -> Dict[str, Any]:
        try:
            ob_zones = self.detect_order_blocks()
            fvg_zones = self.detect_fair_value_gaps()

            return {
                "status": "success",
                "order_blocks": ob_zones,
                "fair_value_gaps": fvg_zones,
                "total_zones": len(ob_zones) + len(fvg_zones),
            }
        except Exception as e:
            logger.error(f"Gabim gjatë ekzekutimit të analizës SMC: {str(e)}")
            return {
                "status": "error",
                "message": str(e),
            }


if __name__ == "__main__":
    dummy_ohlcv = [
        [1700000000, 100, 105, 95, 98, 1000],
        [1700003600, 98, 101, 97, 99, 900],
        [1700007200, 99, 115, 98, 112, 3500],
        [1700010800, 112, 118, 110, 116, 2000],
        [1700014400, 116, 120, 113, 114, 1500],
    ]

    analyzer = SmartMoneyAnalyzer(dummy_ohlcv)
    results = analyzer.run_full_analysis()
    print("SMC Analysis Test Results:", results)
