import logging
from typing import Any, Dict, Optional

logger = logging.getLogger("DebuggingCore")


class ReasoningEngine:
    def __init__(self, rag_pipeline: Any):
        if rag_pipeline is None:
            raise ValueError("rag_pipeline nuk mund të jetë None.")
        self.rag = rag_pipeline
        logger.info("Reasoning Engine u inicializua me sukses.")

    def _safe_rag_query(self, query: str) -> str:
        try:
            result = self.rag.query(query)
            return result if isinstance(result, str) and result.strip() else ""
        except Exception as e:
            logger.error(f"Gabim gjatë thirrjes së RAG për '{query}': {e}")
            return f"Gabim gjatë rikuperimit të rregullave nga RAG: {e}"

    def evaluate_setup(
        self,
        symbol: str,
        strategy: str,
        price: float,
        indicators: Optional[Dict[str, Any]] = None,
    ) -> str:
        clean_symbol = str(symbol or "").strip().upper()
        if not clean_symbol:
            raise ValueError("Simboli nuk mund të jetë bosh.")

        clean_strategy = str(strategy or "SMC").strip()
        strat_upper = clean_strategy.upper() if clean_strategy else "SMC"

        numeric_price = float(price)
        if numeric_price <= 0:
            raise ValueError(f"Çmimi aktual duhet të jetë më i madh se 0: {price}")

        safe_indicators = indicators if isinstance(indicators, dict) else {}
        htf = safe_indicators.get("htf_4h") if isinstance(safe_indicators.get("htf_4h"), dict) else {}
        ltf = safe_indicators.get("ltf_15m") if isinstance(safe_indicators.get("ltf_15m"), dict) else {}

        rsi_4h = htf.get("rsi", "N/A")
        trend_4h = htf.get("trend", "N/A")

        rsi_15m = ltf.get("rsi", "N/A")
        trend_15m = ltf.get("trend", "N/A")

        sl_long = numeric_price * 0.985
        tp_long = numeric_price * 1.030
        sl_short = numeric_price * 1.015
        tp_short = numeric_price * 0.970

        if strat_upper == "SFP":
            rag_query = "SFP Swing Failure Pattern rregullat hyrja stop loss target"
        else:
            rag_query = f"{clean_strategy} strategy rules entry stop loss targets"

        rag_results = self._safe_rag_query(rag_query)
        if not rag_results or "Nuk u gjet" in rag_results:
            fallback_results = self._safe_rag_query(strat_upper)
            if fallback_results:
                rag_results = fallback_results

        if not rag_results:
            rag_results = "Nuk u gjet asnjë informacion përkatës në manualet e njohurive."

        report = (
            "\n=== ANALIZA E INTELIGJENCËS SË TREGUT ===\n"
            f"Simboli: {clean_symbol}\n"
            f"Çmimi Aktual: ${numeric_price:,.2f}\n"
            "Treguesit Teknikë (Multi-Timeframe):\n"
            f"  - Afati i Lartë (4H): Trend = {trend_4h} | RSI = {rsi_4h}\n"
            f"  - Afati i Ulët (15M): Trend = {trend_15m} | RSI = {rsi_15m}\n"
            f"Strategjia e Kërkuar: '{strat_upper}'\n\n"
            "--- LLOGARITJA AUTOMATIKE E RISKUT ---\n"
            f"- Stop Loss i sugjeruar (Long): ${sl_long:,.2f} (-1.5%)\n"
            f"- Target 1 (2:1 R:R Long): ${tp_long:,.2f} (+3.0%)\n"
            f"- Stop Loss i sugjeruar (Short): ${sl_short:,.2f} (+1.5%)\n"
            f"- Target 1 (2:1 R:R Short): ${tp_short:,.2f} (-3.0%)\n\n"
            "--- RREGULLAT E GJETURA NGA MANUALET (PDF) ---\n"
            f"{rag_results}\n"
            "-----------------------------------------------\n"
        )

        return report
