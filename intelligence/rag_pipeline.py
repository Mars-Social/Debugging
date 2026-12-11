import logging
from typing import List, Optional

from intelligence.vector_store import VectorStore

logger = logging.getLogger("DebuggingEngine.RAGPipeline")


class RAGPipeline:
    def __init__(self, vector_store: Optional[VectorStore] = None):
        logger.info("Inicimi i RAG Pipeline dhe lidhja me Vector Store...")
        self.vector_store = vector_store or VectorStore()

    def query(self, query_text: str, top_k: int = 3) -> str:
        if not isinstance(query_text, str) or not query_text.strip():
            return "Pyetja është boshe. Ju lutem shkruani një pyetje të vlefshme."

        clean_query = query_text.strip()
        safe_top_k = max(1, int(top_k))

        try:
            logger.info(f"Duke kërkuar në RAG për: '{clean_query}' (top_k={safe_top_k})...")
            raw_results = self.vector_store.search(clean_query, top_k=safe_top_k)

            if not raw_results:
                return "Nuk u gjet asnjë informacion përkatës në manualet e njohurive."

            clean_results: List[str] = [
                str(item).strip()
                for item in raw_results
                if item is not None and str(item).strip()
            ]

            if not clean_results:
                return "Nuk u gjet asnjë informacion përkatës në manualet e njohurive."

            context = "\n\n=== FRAGMENT NGA MANUALET E DOKUMENTACIONIT ===\n\n".join(
                clean_results
            )
            return context

        except Exception as e:
            logger.error(f"Gabim në RAG Pipeline gjatë ekzekutimit të query: {e}")
            return f"Gabim gjatë përpunimit të pyetjes në RAG Pipeline: {str(e)}"
