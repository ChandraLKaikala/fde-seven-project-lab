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
