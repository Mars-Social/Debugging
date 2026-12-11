import pytest
from intelligence.rag_pipeline import RAGPipeline

def test_rag_retrieval():
    rag = RAGPipeline(knowledge_dir="knowledge_base/raw_documents")
    results = rag.query("menaxhimi i rrezikut")

    assert isinstance(results, list)
