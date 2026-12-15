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
    def test_keyword_grounding_and_roles(self):
        with patch.object(rag,"OllamaEmbeddings",side_effect=AssertionError("keyword must not call model")):
            answer=rag.query("When are expense receipts due?","employee","keyword")
            self.assertIn("30 days",answer["answer"])
            self.assertIn("[expense-01]",answer["answer"])
            private=rag.query("What is the GL account for cleaning?","employee","keyword")
            self.assertNotIn("6100",private["answer"])
            finance=rag.query("What is the GL account for cleaning?","finance","keyword")
            self.assertIn("6100",finance["answer"])
    def test_unavailable_models_explicitly_fallback(self):
        with patch.object(rag,"index_for",side_effect=RuntimeError("offline")):
            answer=rag.query("expense receipts","employee")
            self.assertEqual(answer["answer_mode"],"keyword evidence")
            self.assertIn("30 days",answer["answer"])
            self.assertIn("unavailable",answer["notice"])
    def test_missing_relevance_returns_no_matching_evidence(self):
        answer=rag.query("volcanoes on Mars","employee","keyword")
        self.assertEqual(answer["answer_mode"],"no matching evidence")
        self.assertEqual(answer["sources"],[])
if __name__=="__main__":unittest.main()
