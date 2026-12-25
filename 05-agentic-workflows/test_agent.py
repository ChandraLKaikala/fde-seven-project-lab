import unittest
from unittest.mock import patch
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.types import Command
import agent
class TestAgent(unittest.TestCase):
    def test_approval_resume(self):
        with patch.object(agent,"classify",return_value={"route":{"destination":"lisbon","days":3}}):
            # StateGraph needs a typed callable, not a MagicMock signature.
            def fake(s):return {"route":{"destination":"lisbon","days":3}}
            with patch.object(agent,"classify",fake),SqliteSaver.from_conn_string(":memory:") as cp:
                workflow=agent.graph(cp)
                config={"configurable":{"thread_id":"check"}}
                first=workflow.invoke({"request":"3 days Lisbon"},config)
                self.assertIn("__interrupt__",first)
                self.assertEqual(len(first["itinerary"]["days"]),3)
                self.assertEqual(first["itinerary"]["estimated_local_demo_eur"],195)
                result=workflow.invoke(Command(resume=True),config)
                self.assertIn("Approved simulation",result["result"])
if __name__=="__main__":unittest.main()

class TestCourseApps(unittest.TestCase):
    def test_calculator_and_thread_memory(self):
        from course_apps import chat_graph,calculate
        from langchain_core.messages import HumanMessage,AIMessage
        self.assertIsNone(calculate("__import__('os')"))
        with SqliteSaver.from_conn_string(":memory:") as cp:
            g=chat_graph(cp);conf={"configurable":{"thread_id":"chat-test"}}
            out=g.invoke({"messages":[HumanMessage(content="calculate 25 * 4")]},conf)
            self.assertIn("100",out["messages"][-1].content)
            self.assertEqual(out["active_tool"],"calculator")
            out=g.invoke({"messages":[HumanMessage(content="2+3")]},conf)
            self.assertEqual(len(out["messages"]),4)
            self.assertIn("5",out["messages"][-1].content)
    def test_writer_stages(self):
        from course_apps import writer_graph
        with patch("course_apps.call_writer",side_effect=["Outline","Draft","Critique","Revised"]):
            out=writer_graph().invoke({"topic":"Local workbench","notes":"Test source notes"})
        self.assertEqual(out["stages"],["outline","draft","review","revise"])
        self.assertEqual(out["final"],"Revised")

class TestWorkflowAccess(unittest.TestCase):
    def test_invalid_configuration_is_unavailable(self):
        import os
        from fastapi.testclient import TestClient
        from service import app
        with TestClient(app) as client:
            for value in ("", " ", "two words", "é", "x"*257):
                with patch.dict(os.environ, AGENT_KEY=value):
                    self.assertEqual(client.get("/health").status_code,503)
                    self.assertEqual(client.get("/chat/test",headers={"X-Workspace-Key":"local-agent-demo"}).status_code,503)

    def test_access_and_input_bounds_before_model_or_storage(self):
        import os
        from fastapi.testclient import TestClient
        from service import app
        headers={"X-Workspace-Key":"test-agent"}
        with patch.dict(os.environ, AGENT_KEY="test-agent"), TestClient(app) as client:
            self.assertEqual(client.get("/health").status_code,200)
            for key in ("","bad","x"*257):
                self.assertEqual(client.get("/threads/test",headers={"X-Workspace-Key":key}).status_code,401)
            for path in ("/threads/","/chat/"):
                for tid in ("x"*81, "bad.id"):
                    self.assertEqual(client.get(path+tid,headers=headers).status_code,422)
            for path,data in [("/chat",{"message":"  "}),("/threads",{"request":"   "}),
                              ("/writer",{"topic":"test","notes":" "*12}),
                              ("/threads/test/decision",{"approve":"yes"}),
                              ("/threads/test/decision",{"approve":1})]:
                self.assertEqual(client.post(path,headers=headers,json=data).status_code,422)
