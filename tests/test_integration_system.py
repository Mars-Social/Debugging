import pytest
import asyncio
from core.engine import Engine
from core.event_bus import EventBus
from intelligence.rag_pipeline import RAGPipeline
from intelligence.local_llm_runtime import LocalLLMRuntime

@pytest.mark.asyncio
async def test_full_system_integration():
    event_bus = EventBus()
    engine = Engine(event_bus=event_bus)
    
    assert engine is not None, "Motorri kryesor nuk u inicializua."

    rag = RAGPipeline(manuals_dir="knowledge_base/raw_documents")
    context = rag.load_manuals()

    assert isinstance(context, list)

    event_triggered = []

    async def mock_handler(data):
        event_triggered.append(data)

    event_bus.subscribe("SYSTEM_START", mock_handler)
    await event_bus.publish("SYSTEM_START", {"status": "running"})
    
    assert len(event_triggered) == 1
    assert event_triggered[0]["status"] == "running"
