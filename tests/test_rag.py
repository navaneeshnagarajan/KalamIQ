import unittest
import os
import tempfile
import shutil
from unittest.mock import patch, MagicMock

# Import the knowledge base
from zeptiq.rag_pipeline import TradingKnowledgeBase

# Import the knowledge base
from llama_index.core.embeddings.mock_embed_model import MockEmbedding
from llama_index.core.llms.mock import MockLLM
from llama_index.core.base.llms.types import CompletionResponse

class TestRAGPipeline(unittest.TestCase):
    def setUp(self):
        # Create a temporary directory for the mock ChromaDB
        self.test_dir = tempfile.mkdtemp()
        self.db_path = os.path.join(self.test_dir, "mock_trading_db")
        
        # Configure global LlamaIndex settings for tests to avoid OpenAI fallback completely
        from llama_index.core import Settings
        Settings.embed_model = MockEmbedding(embed_dim=3)
        Settings.llm = MockLLM()
        
        # Create a mock document
        self.mock_docs_dir = os.path.join(self.test_dir, "mock_docs")
        os.makedirs(self.mock_docs_dir)
        with open(os.path.join(self.mock_docs_dir, "test.md"), "w") as f:
            f.write("# Test Strategy\nThis is a mock strategy where we always buy the dip.")

    def tearDown(self):
        # Ensure we don't hold the lock on ChromaDB files
        import chromadb
        chromadb.api.client.SharedSystemClient.clear_system_cache()
        
        # On Windows, ChromaDB might still hold the SQLite lock for a moment.
        # We can try to remove the tree and ignore errors if locked.
        shutil.rmtree(self.test_dir, ignore_errors=True)

    def test_rag_initialization_and_ingestion(self):
        # Create the knowledge base instance with our custom mocks
        kb = TradingKnowledgeBase(
            db_path=self.db_path,
            llm_model=MockLLM(),
            embed_model=MockEmbedding(embed_dim=3)
        )
        
        self.assertTrue(os.path.exists(self.db_path))
        
        # Test directory ingestion (will attempt to read the mock docs, but won't send actual embeddings due to mock)
        kb.add_directory(self.mock_docs_dir, required_exts=[".md"])
        
        # Test direct text insertion
        kb.add_text("VIX above 25 signifies high risk.")
        
        # Ensure the index object was created successfully
        self.assertIsNotNone(kb.index)

if __name__ == '__main__':
    unittest.main()
