"""
RAG Pipeline Service (Phase 6).

Ports zeptiq/rag_pipeline.py with:
- LM Studio (OpenAI-compatible) instead of Ollama
- LlamaIndex + ChromaDB for vector storage
- Lazy initialization
- Async wrappers via asyncio.to_thread
- Source tracking with relevance scores
"""

import asyncio
import logging
import time
from pathlib import Path

from api.models.ai import RAGIngestResponse, RAGQueryResponse, RAGSource

logger = logging.getLogger(__name__)


class TradingKnowledgeBase:
    """
    LlamaIndex-powered RAG knowledge base backed by ChromaDB.

    - Embeddings and LLM via LM Studio (OpenAI-compatible API)
    - Lazy initialization: index not created until first query/ingest
    - Persistent ChromaDB store at configured path
    """

    def __init__(
        self,
        persist_dir: str = "./data/chromadb",
        collection_name: str = "kalamiq_knowledge",
        lmstudio_base_url: str = "http://127.0.0.1:1234/v1",
        lmstudio_model: str = "qwen3-8b",
    ):
        self.persist_dir = persist_dir
        self.collection_name = collection_name
        self.lmstudio_base_url = lmstudio_base_url
        self.lmstudio_model = lmstudio_model
        self._index = None
        self._chroma_client = None
        self._initialized = False

    def _init(self) -> None:
        """Lazy initialization — called synchronously inside thread pool."""
        if self._initialized:
            return

        try:
            import chromadb
            from llama_index.core import Settings, StorageContext, VectorStoreIndex
            from llama_index.embeddings.openai import OpenAIEmbedding
            from llama_index.llms.openai_like import OpenAILike
            from llama_index.vector_stores.chroma import ChromaVectorStore
        except ImportError as e:
            raise ImportError(
                f"RAG dependencies not installed: {e}. "
                "Install: pip install llama-index-core llama-index-vector-stores-chroma "
                "llama-index-llms-openai-like llama-index-embeddings-openai chromadb"
            ) from e

        # Configure LM Studio as LLM and embedding provider
        Settings.llm = OpenAILike(
            model=self.lmstudio_model,
            api_base=self.lmstudio_base_url,
            api_key="lm-studio",
            is_chat_model=True,
            max_tokens=512,
        )
        Settings.embed_model = OpenAIEmbedding(
            model="nomic-embed-text",
            api_base=self.lmstudio_base_url,
            api_key="lm-studio",
        )

        # Initialize ChromaDB
        Path(self.persist_dir).mkdir(parents=True, exist_ok=True)
        self._chroma_client = chromadb.PersistentClient(path=self.persist_dir)
        chroma_collection = self._chroma_client.get_or_create_collection(self.collection_name)

        vector_store = ChromaVectorStore(chroma_collection=chroma_collection)
        storage_context = StorageContext.from_defaults(vector_store=vector_store)

        # Try loading existing index or create empty one
        try:
            self._index = VectorStoreIndex.from_vector_store(vector_store, storage_context=storage_context)
        except Exception:
            self._index = VectorStoreIndex([], storage_context=storage_context)

        self._initialized = True
        logger.info("RAG knowledge base initialized (collection: %s)", self.collection_name)

    def ingest_directory(self, directory_path: str, extensions: list[str] = None) -> int:
        """Index documents from a directory. Returns count of documents indexed."""
        self._init()

        if not Path(directory_path).exists():
            logger.warning("RAG ingest: directory not found: %s", directory_path)
            return 0

        try:
            from llama_index.core import SimpleDirectoryReader

            extensions = extensions or [".md", ".txt"]
            reader = SimpleDirectoryReader(
                input_dir=directory_path,
                required_exts=extensions,
                recursive=True,
            )
            documents = reader.load_data()

            if not documents:
                return 0

            for doc in documents:
                self._index.insert(doc)

            logger.info("Indexed %d documents from %s", len(documents), directory_path)
            return len(documents)
        except Exception as e:
            logger.error("RAG ingest failed: %s", e)
            return 0

    def add_text(self, text: str, metadata: dict | None = None) -> None:
        """Insert a single text document into the index."""
        self._init()

        from llama_index.core import Document

        doc = Document(text=text, metadata=metadata or {})
        self._index.insert(doc)
        logger.debug("Inserted text document into RAG index")

    def query(self, query_text: str, top_k: int = 4) -> tuple[str, list[RAGSource]]:
        """
        Query the knowledge base.

        Returns:
            (answer, sources) where sources include text, metadata, score
        """
        self._init()

        if self._index is None:
            return "Knowledge base is empty.", []

        try:
            query_engine = self._index.as_query_engine(similarity_top_k=top_k)
            response = query_engine.query(query_text)

            answer = str(response)

            sources: list[RAGSource] = []
            if hasattr(response, "source_nodes"):
                for node in response.source_nodes:
                    metadata = {k: str(v) for k, v in (node.metadata or {}).items()}
                    sources.append(
                        RAGSource(
                            text=node.text[:500] if node.text else "",
                            metadata=metadata,
                            score=float(getattr(node, "score", 0.0) or 0.0),
                        )
                    )

            return answer, sources

        except Exception as e:
            logger.error("RAG query failed: %s", e)
            return f"Query failed: {str(e)}", []

    def is_initialized(self) -> bool:
        return self._initialized


# ================================================================
# Singleton
# ================================================================

_knowledge_base: TradingKnowledgeBase | None = None
_kb_lock = asyncio.Lock()


async def _get_knowledge_base() -> TradingKnowledgeBase:
    global _knowledge_base
    if _knowledge_base is None:
        async with _kb_lock:
            if _knowledge_base is None:
                from api.core.config import get_settings

                settings = get_settings()
                _knowledge_base = TradingKnowledgeBase(
                    persist_dir=settings.chromadb_path,
                    lmstudio_base_url=settings.lmstudio_base_url,
                    lmstudio_model=settings.lmstudio_model,
                )
    return _knowledge_base


# ================================================================
# Async wrappers
# ================================================================


async def query_rag(
    query_text: str,
    top_k: int = 4,
    collection: str = "kalamiq_knowledge",
) -> RAGQueryResponse:
    """Async query the trading knowledge base."""
    kb = await _get_knowledge_base()
    start = time.monotonic()
    answer, sources = await asyncio.to_thread(kb.query, query_text, top_k)
    elapsed_ms = (time.monotonic() - start) * 1000

    return RAGQueryResponse(
        answer=answer,
        sources=sources,
        query_time_ms=elapsed_ms,
    )


async def ingest_documents(
    directory_path: str | None = None,
    text: str | None = None,
    metadata: dict | None = None,
    extensions: list[str] | None = None,
    collection: str = "kalamiq_knowledge",
) -> RAGIngestResponse:
    """Async ingest documents into the RAG knowledge base."""
    kb = await _get_knowledge_base()
    count = 0

    if directory_path:
        count = await asyncio.to_thread(kb.ingest_directory, directory_path, extensions or [".md", ".txt"])

    if text:
        await asyncio.to_thread(kb.add_text, text, metadata)
        count += 1

    return RAGIngestResponse(
        documents_indexed=count,
        collection=collection,
        message=f"Indexed {count} document(s) into '{collection}'",
    )
