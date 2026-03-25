"""
Tests for RAG pipeline service (TDD — Phase 6 Task 6).
"""

from unittest.mock import MagicMock

import pytest

from api.models.ai import RAGQueryResponse
from api.services.ai.rag import TradingKnowledgeBase, ingest_documents, query_rag

# ================================================================
# Helpers
# ================================================================


def _mock_kb(answer: str = "Test answer.", sources=None) -> TradingKnowledgeBase:
    """Create a TradingKnowledgeBase with mocked internals."""
    kb = object.__new__(TradingKnowledgeBase)
    kb.persist_dir = "/tmp/test_chromadb"
    kb.collection_name = "test_collection"
    kb.lmstudio_base_url = "http://127.0.0.1:1234/v1"
    kb.lmstudio_model = "qwen3-8b"
    kb._index = MagicMock()
    kb._chroma_client = MagicMock()
    kb._initialized = True

    mock_query_engine = MagicMock()
    mock_response = MagicMock()
    mock_response.__str__ = lambda self: answer
    mock_response.source_nodes = []
    if sources:
        for s in sources:
            node = MagicMock()
            node.text = s.get("text", "")
            node.metadata = s.get("metadata", {})
            node.score = s.get("score", 0.5)
            mock_response.source_nodes.append(node)

    mock_query_engine.query.return_value = mock_response
    kb._index.as_query_engine.return_value = mock_query_engine

    return kb


# ================================================================
# TradingKnowledgeBase unit tests
# ================================================================


def test_rag_init_lazy():
    """Index not created until first query/ingest."""
    kb = TradingKnowledgeBase(persist_dir="/tmp/test_rag", lmstudio_base_url="http://test")
    assert not kb._initialized
    assert kb._index is None


def test_ingest_directory_not_found():
    kb = _mock_kb()
    kb._initialized = True

    # Override ingest_directory to call real logic on non-existent path
    real_kb = object.__new__(TradingKnowledgeBase)
    real_kb.persist_dir = "/tmp/test_chromadb"
    real_kb.collection_name = "test"
    real_kb.lmstudio_base_url = "http://test"
    real_kb.lmstudio_model = "qwen"
    real_kb._initialized = True
    real_kb._index = MagicMock()
    real_kb._chroma_client = None

    count = real_kb.ingest_directory("/nonexistent/path/that/doesnt/exist")
    assert count == 0


def test_ingest_text():
    """add_text inserts a Document into the index."""
    kb = _mock_kb()
    kb._index.insert = MagicMock()

    try:
        from llama_index.core import Document  # noqa: F401

        kb.add_text("Test trading content", metadata={"source": "test"})
        assert kb._index.insert.called
    except ImportError:
        pytest.skip("llama-index-core not installed")


def test_query_returns_answer():
    kb = _mock_kb(answer="A straddle buys both CE and PE at the same strike.")
    answer, sources = kb.query("What is a straddle?")
    assert "straddle" in answer.lower()


def test_query_returns_sources():
    sources_data = [{"text": "Straddle: buy ATM CE + PE", "metadata": {"file": "strategies.md"}, "score": 0.9}]
    kb = _mock_kb(answer="Answer", sources=sources_data)
    answer, sources = kb.query("What is a straddle?", top_k=4)
    assert len(sources) == 1
    assert sources[0].score == 0.9


def test_query_empty_index():
    kb = _mock_kb()
    kb._index = None
    answer, sources = kb.query("test query")
    assert "empty" in answer.lower()
    assert sources == []


def test_query_top_k_respected():
    kb = _mock_kb()
    kb.query("test", top_k=4)
    kb._index.as_query_engine.assert_called_with(similarity_top_k=4)


def test_kb_is_initialized():
    kb = _mock_kb()
    assert kb.is_initialized()

    kb2 = TradingKnowledgeBase(persist_dir="/tmp/test")
    assert not kb2.is_initialized()


# ================================================================
# Async wrapper tests
# ================================================================


@pytest.mark.asyncio
async def test_async_query_rag():
    """End-to-end async wrapper returns RAGQueryResponse."""
    kb = _mock_kb(answer="SEBI mandates audit logs for 5 years.")

    import api.services.ai.rag as rag_svc

    original = rag_svc._knowledge_base

    try:
        rag_svc._knowledge_base = kb
        result = await query_rag("What are SEBI audit requirements?")
        assert isinstance(result, RAGQueryResponse)
        assert len(result.answer) > 0
        assert isinstance(result.query_time_ms, float)
    finally:
        rag_svc._knowledge_base = original


@pytest.mark.asyncio
async def test_async_ingest_documents_text():
    """Ingest a text snippet into the knowledge base."""
    kb = _mock_kb()
    kb.add_text = MagicMock()

    import api.services.ai.rag as rag_svc

    original = rag_svc._knowledge_base

    try:
        rag_svc._knowledge_base = kb
        result = await ingest_documents(text="Test trading content", metadata={"source": "test"})
        assert result.documents_indexed == 1
        assert kb.add_text.called
    finally:
        rag_svc._knowledge_base = original


@pytest.mark.asyncio
async def test_llm_settings_use_lmstudio():
    """TradingKnowledgeBase is configured with LM Studio URL."""
    kb = TradingKnowledgeBase(
        persist_dir="/tmp/test",
        lmstudio_base_url="http://127.0.0.1:1234/v1",
        lmstudio_model="qwen3-8b",
    )
    assert "1234" in kb.lmstudio_base_url
    assert kb.lmstudio_model == "qwen3-8b"
