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

class TestAdvanced(unittest.TestCase):
    def setUp(self):
        import tempfile,os
        self.tmp=tempfile.TemporaryDirectory()
        self.env=patch.dict(os.environ,{"RAG_CORPUS_DB":self.tmp.name+"/corpus.sqlite"})
        self.env.start()
    def tearDown(self):
        self.env.stop();self.tmp.cleanup()
    def test_ingestion_role_and_graph(self):
        from corpus import create,NewDocument
        from advanced import graph_query,corrective
        restricted=create(NewDocument(title="Secret accounting",text="Quasar approvals use account 9911.",role="finance",links=["finance-02"]),["finance-02"])
        self.assertNotIn(restricted["id"],[x["id"] for x in rag.permitted("employee")])
        self.assertIn("9911",rag.query("Quasar approvals","finance","keyword")["answer"])
        out=graph_query("duplicate vendor invoice","finance")
        self.assertTrue(out["graph"])
        public=graph_query("expense receipts","employee")
        self.assertTrue(all(not x["id"].startswith("finance") for x in public["sources"]))
        self.assertTrue(all(not x["to"].startswith("finance") for x in public["graph"]))
        out=corrective("reimbursement","employee")
        self.assertIn("30 days",out["answer"])
        self.assertIn("expand query with known synonyms",out["steps"])
    def test_reject_unknown_links(self):
        from corpus import create,NewDocument
        with self.assertRaises(ValueError):create(NewDocument(title="Test policy",text="This is a test policy.",links=["unknown"]),[])

class TestVisualManifest(unittest.TestCase):
    def test_role_filter_before_loading_model_or_images(self):
        import tempfile,json
        from pathlib import Path
        from visual_search import select_documents
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);(root/"all.png").write_bytes(b"fixture")
            manifest=root/"manifest.json"
            manifest.write_text(json.dumps([{"id":"public","path":"all.png","role":"all"},{"id":"private","path":"missing.png","role":"finance"}]))
            self.assertEqual([x[0] for x in select_documents(manifest,"employee")],["public"])
            with self.assertRaises(ValueError):select_documents(manifest,"finance")

class TestKnowledgeAccess(unittest.TestCase):
    def test_invalid_key_configuration_blocks_all_access(self):
        import os
        from fastapi.testclient import TestClient
        from service import app
        with TestClient(app) as client:
            for employee, finance in [("", "fin"), ("emp", ""), ("same", "same"),
                                      ("emp", "   "), ("é", "fin"), ("emp", "x"*257)]:
                with self.subTest(employee=employee), patch.dict(os.environ, EMPLOYEE_KEY=employee, FINANCE_KEY=finance):
                    self.assertEqual(client.get("/health").status_code,503)
                    for headers in ({}, {"Authorization":"Bearer "+finance}):
                        self.assertEqual(client.get("/documents",headers=headers).status_code,503)

    def test_distinct_roles_and_bounded_metadata(self):
        import os
        from fastapi.testclient import TestClient
        from service import app
        headers = {"Authorization":"Bearer employee-demo"}
        doc = dict(title="Policy",text="Ten days to respond")
        with patch.dict(os.environ,EMPLOYEE_KEY="employee-demo",FINANCE_KEY="finance-demo"), TestClient(app) as client:
            self.assertEqual(client.get("/health").status_code,200)
            for value in ("", "Basic finance-demo", "Bearer ", "Bearer "+"x"*257):
                self.assertEqual(client.get("/documents",headers={"Authorization":value}).status_code,401)
            self.assertEqual(client.post("/documents",json=doc,headers=headers).status_code,403)
            self.assertEqual(client.post("/ask",json={"question":"   "},headers=headers).status_code,422)
            for extra in (dict(title="   "),dict(links=["x"*65]),dict(text=" "*20)):
                self.assertEqual(client.post("/documents",json={**doc,**extra},headers=headers).status_code,422)
            with patch("service.permitted",side_effect=lambda role: [role]):
                for role in ("employee","finance"):
                    res=client.get("/documents",headers={"Authorization":f"bearer {role}-demo"})
                    self.assertEqual(res.json(),[role])
