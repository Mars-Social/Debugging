import json
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np

logger = logging.getLogger("DebuggingEngine.VectorStore")

try:
    from sentence_transformers import SentenceTransformer

    HAS_TRANSFORMERS = True
except ImportError:
    HAS_TRANSFORMERS = False

try:
    import pypdf

    HAS_PYPDF = True
except ImportError:
    HAS_PYPDF = False


class VectorStore:
    def __init__(
        self,
        docs_dir: str = "knowledge_base/raw_documents",
        persist_dir: str = "knowledge_base/processed_chunks",
        model_name: str = "all-MiniLM-L6-v2",
    ):
        self.docs_dir = Path(docs_dir)
        self.persist_dir = Path(persist_dir)
        self.persist_dir.mkdir(parents=True, exist_ok=True)
        self.model_name = model_name

        self.index_file = self.persist_dir / "vector_index.npy"
        self.meta_file = self.persist_dir / "metadata.json"

        self.model: Optional[Any] = None
        self.embeddings: Optional[np.ndarray] = None
        self.metadata: List[Dict[str, Any]] = []

        if HAS_TRANSFORMERS:
            logger.info(f"Duke ngarkuar modelin e embeddings ({self.model_name})...")
            try:
                self.model = SentenceTransformer(self.model_name)
            except Exception as e:
                logger.error(f"Dështoi ngarkimi i modelit SentenceTransformer: {e}")
                self.model = None
        else:
            logger.warning(
                "Moduli 'sentence-transformers' nuk u gjet. Sigurohu ta instalosh (pip install sentence-transformers pypdf numpy)."
            )

        self.load_or_build_index()

    def extract_text_from_pdf(self, pdf_path: Path) -> str:
        text_parts: List[str] = []
        if not HAS_PYPDF:
            logger.error(
                "Libraria 'pypdf' nuk është e instaluar. Nuk mund të lexohen skedarët PDF."
            )
            return ""
        try:
            reader = pypdf.PdfReader(str(pdf_path))
            for page in reader.pages:
                extracted = page.extract_text()
                if extracted and extracted.strip():
                    text_parts.append(extracted.strip())
        except Exception as e:
            logger.error(f"Gabim gjatë leximit të PDF {pdf_path.name}: {e}")
        return "\n".join(text_parts)

    def chunk_text(
        self, text: str, chunk_size: int = 600, overlap: int = 100
    ) -> List[str]:
        if not isinstance(text, str) or not text.strip():
            return []

        safe_chunk_size = max(50, int(chunk_size))
        safe_overlap = max(0, min(int(overlap), safe_chunk_size - 1))
        step = max(1, safe_chunk_size - safe_overlap)

        chunks: List[str] = []
        start = 0
        text_len = len(text)

        while start < text_len:
            end = min(start + safe_chunk_size, text_len)
            segment = text[start:end].strip()
            if segment:
                chunks.append(segment)
            if end >= text_len:
                break
            start += step

        return chunks

    def load_or_build_index(self) -> None:
        if self.index_file.exists() and self.meta_file.exists():
            try:
                loaded_embeddings = np.load(str(self.index_file), allow_pickle=False)
                with open(self.meta_file, "r", encoding="utf-8") as f:
                    loaded_metadata = json.load(f)

                if (
                    isinstance(loaded_metadata, list)
                    and isinstance(loaded_embeddings, np.ndarray)
                    and loaded_embeddings.ndim == 2
                    and len(loaded_metadata) == loaded_embeddings.shape[0]
                ):
                    self.embeddings = loaded_embeddings.astype(np.float32)
                    self.metadata = loaded_metadata
                    logger.info(
                        f"U ngarkuan me sukses {len(self.metadata)} fragmente vektoriale nga memoria lokale."
                    )
                    return

                logger.warning(
                    "Indeksi ekzistues nuk përputhet me metadata-n; po rindërtohet..."
                )
            except Exception as e:
                logger.error(f"Gabim gjatë ngarkimit të indeksit ekzistues: {e}")

        self.build_index()

    def build_index(self) -> None:
        logger.info("Duke nisur ndërtimin e indeksit vektorial nga dokumentet raw...")
        all_chunks: List[Dict[str, Any]] = []

        if self.docs_dir.exists():
            pdf_files = sorted(self.docs_dir.glob("*.pdf"))
            for pdf in pdf_files:
                logger.info(f"Duke procesuar dokumentin: {pdf.name}")
                pdf_text = self.extract_text_from_pdf(pdf)
                if pdf_text.strip():
                    chunks = self.chunk_text(pdf_text)
                    for idx, c in enumerate(chunks):
                        all_chunks.append(
                            {
                                "id": f"{pdf.name}::chunk_{idx}",
                                "text": c,
                                "source": pdf.name,
                            }
                        )

        if not all_chunks:
            logger.warning(
                "Nuk u gjet asnjë dokument PDF ose tekst për t'u indeksuar në knowledge_base."
            )
            self.metadata = []
            self.embeddings = np.empty((0, 384), dtype=np.float32)
            return

        self.metadata = all_chunks
        texts = [item["text"] for item in all_chunks]

        if self.model is not None and HAS_TRANSFORMERS:
            logger.info(f"Duke krijuar embeddings për {len(texts)} fragmente teksti...")
            encoded = self.model.encode(texts, show_progress_bar=False)
            self.embeddings = np.asarray(encoded, dtype=np.float32)
        else:
            logger.warning(
                "Duke përdorur matrica zero pasi mungon modeli i embeddings."
            )
            self.embeddings = np.zeros((len(texts), 384), dtype=np.float32)

        try:
            np.save(str(self.index_file), self.embeddings)
            with open(self.meta_file, "w", encoding="utf-8") as f:
                json.dump(self.metadata, f, ensure_ascii=False, indent=2)
            logger.info("Indeksi vektorial dhe metadatas u ruajtën me sukses në disk.")
        except Exception as e:
            logger.error(f"Gabim gjatë ruajtjes së indeksit në disk: {e}")

    def search(self, query_text: str, top_k: int = 3) -> List[str]:
        if not isinstance(query_text, str) or not query_text.strip():
            return []

        if (
            not self.metadata
            or self.embeddings is None
            or self.embeddings.size == 0
            or len(self.metadata) != self.embeddings.shape[0]
        ):
            return ["[VectorStore] Nuk ka dokumente të indeksuara në bazën e njohurive."]

        safe_top_k = max(1, min(int(top_k), len(self.metadata)))

        if self.model is not None and HAS_TRANSFORMERS:
            try:
                query_emb = np.asarray(
                    self.model.encode([query_text.strip()], show_progress_bar=False)[0],
                    dtype=np.float32,
                )

                if query_emb.shape[0] != self.embeddings.shape[1]:
                    raise ValueError(
                        f"Dimension i papërputhshëm i vektorit: query={query_emb.shape[0]}, index={self.embeddings.shape[1]}"
                    )

                norms_embeddings = np.linalg.norm(self.embeddings, axis=1)
                norm_query = float(np.linalg.norm(query_emb))

                if norm_query == 0.0:
                    return [item["text"] for item in self.metadata[:safe_top_k]]

                denominator = norms_embeddings * norm_query
                valid_mask = denominator > 1e-12
                similarities = np.zeros(len(self.metadata), dtype=np.float32)
                similarities[valid_mask] = (
                    np.dot(self.embeddings[valid_mask], query_emb)
                    / denominator[valid_mask]
                )

                top_indices = np.argsort(similarities)[::-1][:safe_top_k]

                results: List[str] = []
                for idx in top_indices:
                    item = self.metadata[int(idx)]
                    score = float(similarities[int(idx)])
                    results.append(
                        f"[Burimi: {item.get('source', 'unknown')} | Ngjashmëria: {score:.2f}]\n{item.get('text', '')}"
                    )
                return results
            except Exception as e:
                logger.error(f"Gabim gjatë kërkimit semantik: {e}")
                return [f"Gabim në kërkimin vektorial: {str(e)}"]

        return [item.get("text", "") for item in self.metadata[:safe_top_k]]
