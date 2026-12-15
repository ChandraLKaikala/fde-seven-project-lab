import unittest
from unittest.mock import patch
from langchain_core.embeddings import Embeddings
from langchain_core.messages import AIMessage
import rag
class LocalEmbedding(Embeddings):
    def embed_documents(self,texts):return [[float(len(s)),float("invoice" in s.lower()),1.0] for s in texts]
    def embed_query(self,text):return self.embed_documents([text])[0]
class FakeChat:
    def invoke(self,messages):
        evidence=messages[1].content
        assert "finance-01" not in evidence
        return AIMessage(content="Receipts due within 30 days [expense-01].")
class TestRag(unittest.TestCase):
    def test_scope(self):
        self.assertTrue(all(p["role"]=="all" for p in rag.permitted("employee")))
        self.assertTrue(any(p["role"]=="finance" for p in rag.permitted("finance")))
        with self.assertRaises(ValueError):rag.permitted("admin")
    def test_hybrid_no_finance_leak(self):
        with patch.object(rag,"OllamaEmbeddings",return_value=LocalEmbedding()),patch.object(rag,"ChatOllama",return_value=FakeChat()):
            result=rag.query("When must receipts be submitted?","employee")
            self.assertTrue(all(not d["id"].startswith("finance") for d in result["sources"]))
            self.assertIn("expense-01",result["answer"])
if __name__=="__main__":unittest.main()
