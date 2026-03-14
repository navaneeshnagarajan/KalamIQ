import os
import glob
import logging
from typing import List, Optional

# LlamaIndex core and specific local LLM/embedding integrations
from llama_index.core import (
    VectorStoreIndex, 
    SimpleDirectoryReader, 
    StorageContext,
    Settings,
    Document
)
from llama_index.vector_stores.chroma import ChromaVectorStore
from llama_index.llms.ollama import Ollama
from llama_index.embeddings.ollama import OllamaEmbedding
import chromadb

# Setup basic logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("rag_pipeline")

class TradingKnowledgeBase:
    """
    RAG Pipeline for OpenClaw autonomous agent.
    Uses LlamaIndex + ChromaDB for local vector storage, and Ollama for LLM and embeddings.
    """
    
    def __init__(
        self, 
        db_path: str = "./trading_knowledge_db", 
        collection_name: str = "kalamiq_knowledge",
        ollama_base_url: str = None,
        llm_model: str = "qwen3:8b", # Qwen3 8B for inference
        embed_model: str = "nomic-embed-text" # nomic-embed-text for embeddings
    ):
        self.db_path = db_path
        self.collection_name = collection_name
        
        # Determine Ollama URL (defaults to localhost:11434, but checks env vars)
        self.ollama_base_url = ollama_base_url or os.environ.get("OLLAMA_HOST", "http://localhost:11434")
        
        # Configure global settings for LlamaIndex to use local models
        logger.info(f"Configuring LlamaIndex with LLM: {llm_model} and Embeddings: {embed_model}")
        try:
            # If the user passes in pre-instantiated mocks, use them directly
            if hasattr(llm_model, "complete"):
                Settings.llm = llm_model
            else:
                Settings.llm = Ollama(model=llm_model, base_url=self.ollama_base_url, request_timeout=60.0)
                
            if hasattr(embed_model, "get_text_embedding"):
                Settings.embed_model = embed_model
            else:
                Settings.embed_model = OllamaEmbedding(model_name=embed_model, base_url=self.ollama_base_url)
        except Exception as e:
            logger.warning(f"Could not initialize Ollama connection, continuing anyway: {e}")
            
        self.index = self._initialize_chroma_index()
        
    def _initialize_chroma_index(self) -> VectorStoreIndex:
        """Initializes or loads the ChromaDB vector store."""
        logger.info(f"Initializing ChromaDB connection at {self.db_path}...")
        
        os.makedirs(self.db_path, exist_ok=True)
        db = chromadb.PersistentClient(path=self.db_path)
        
        chroma_collection = db.get_or_create_collection(self.collection_name)
        
        vector_store = ChromaVectorStore(chroma_collection=chroma_collection)
        self.storage_context = StorageContext.from_defaults(vector_store=vector_store)

        
        # Load existing index from the vector store, explicitly passing our models
        index = VectorStoreIndex.from_vector_store(
            vector_store,
            storage_context=self.storage_context,
            embed_model=Settings.embed_model
        )
        return index
        
    def add_directory(self, dir_path: str, required_exts: Optional[List[str]] = None):
        """
        Indexes all files in a given directory into the RAG database.
        """
        if not os.path.isdir(dir_path):
            logger.error(f"Directory not found: {dir_path}")
            return
            
        logger.info(f"Loading documents from {dir_path}...")
        reader = SimpleDirectoryReader(
            input_dir=dir_path, 
            recursive=True,
            required_exts=required_exts or [".md", ".txt", ".json"]
        )
        
        documents = reader.load_data()
        if not documents:
            logger.warning("No documents found to parse.")
            return
            
        logger.info(f"Indexing {len(documents)} documents...")
        # Since we use append-only conceptually, we just insert into our existing index
        for doc in documents:
            self.index.insert(doc)
            
        logger.info("Indexing complete.")
        
    def add_text(self, text: str, metadata: dict = None):
        """
        Dynamically adds a text snippet to the RAG database (useful for daily logs/memory).
        """
        metadata = metadata or {}
        doc = Document(text=text, metadata=metadata)
        self.index.insert(doc)
        logger.info("Added dynamically generated text to knowledge base.")
        
    def query(self, prompt: str, similarity_top_k: int = 4) -> str:
        """
        Queries the RAG knowledge base to answer a specific trading-related question.
        Returns the generated response from the local LLM.
        """
        logger.info(f"Querying knowledge base: {prompt}")
        
        query_engine = self.index.as_query_engine(similarity_top_k=similarity_top_k)
        response = query_engine.query(prompt)
        
        return str(response)

# Example Usage:
if __name__ == "__main__":
    # Initialize knowledge base
    kb = TradingKnowledgeBase()
    
    docs_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "docs"))
    
    # Example ingestion of master blueprints
    if os.path.exists(docs_dir):
        kb.add_directory(docs_dir, required_exts=[".md"])
        
    # Example query (Requires Ollama server to be running)
    print("\nAttempting query...")
    try:
        ans = kb.query("What is the difference between a straddle and a strangle?")
        print("\nResult:\n", ans)
    except Exception as e:
        print("\nQuery failed (is Ollama running?):", e)
