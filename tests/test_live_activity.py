import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]


def service(name, path):
    spec = importlib.util.spec_from_file_location(name, ROOT / path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


class Activity(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.discovery = service("discovery_api", "platform/discovery/main.py")
        self.review = service("review_api", "02-document-review/backend/main.py")
        for m in (self.discovery, self.review):
            m.DB = str(Path(temp.name) / (m.__name__ + ".db"))

    def test_discovery_count_is_persisted_without_customer_fields(self):
        with TestClient(self.discovery.app) as client:
            self.assertEqual(client.get("/activity").json(), {"count": 0})
            row = {"title": "Review exceptions", "stakeholder": "Finance", "acceptance": "All totals reconcile"}
            self.assertEqual(client.post("/requirements", json=row).status_code, 201)
        with TestClient(self.discovery.app) as client:
            self.assertEqual(client.get("/activity").json(), {"count": 1})

    def test_kpi_rejects_infinite_measurements(self):
        with TestClient(self.discovery.app, raise_server_exceptions=False) as client:
            result = client.post("/kpis", json={"name":"Latency","unit":"ms","baseline":"1e500","target":20})
            self.assertEqual(result.status_code, 422)
            self.assertEqual(client.get("/workspace").json()["kpis"], [])

    def test_review_count_tracks_work_in_progress_only(self):
        with TestClient(self.review.app) as client:
            for action in ("rejected", "correction_requested"):
                pk = client.post("/reviews", json={"text":"Unclear"}).json()["id"]
                res = client.post(f"/reviews/{pk}/decision", json={"action":action,"reason":"Needs review"})
                self.assertEqual(res.status_code, 200)
            self.assertEqual(client.get("/activity").json(), {"count":1})

    def test_money_is_bounded_and_plain_decimal(self):
        doc = self.review.extract((ROOT/"02-document-review/sample-invoice.txt").read_text())
        for raw in ("1e9999999", "1_00", "1e2", "10000000000000000.01"):
            with self.subTest(raw=raw):
                errors, _ = self.review.validate(dict(doc, net=raw, vat="0", total=raw))
                self.assertTrue(errors)

    def test_no_whitespace_audit_reason_or_blank_vendor(self):
        with TestClient(self.review.app) as client:
            row = client.post("/reviews", json={"text":(ROOT/"02-document-review/sample-invoice.txt").read_text()}).json()
            url = f"/reviews/{row['id']}"
            self.assertEqual(client.post(url+"/decision", json={"action":"approved","reason":"    "}).status_code,422)
            updated = client.put(url, json=dict(row, vendor="   ",reason="Missing vendor"))
            self.assertIn("Missing vendor", updated.json()["errors"])


class ServerlessReport(unittest.TestCase):
    def test_aggregate_reconciliation_does_not_send_content(self):
        api = service("serverless_check", "06-ai-evaluations/serverless_check.py")
        scores = dict(accuracy=1, completeness=0.5, formatting=1)
        case = dict(id=1, input="private", scores=scores, output="private")
        report = dict(results=[case], cases=1, averages=scores)
        result = dict(status={"state":"SUCCEEDED"}, manifest={"total_row_count":1},
                      result={"data_array":[["1","1","0.5","1","1"]]})
        self.assertEqual(api.prepare(report), [scores])
        self.assertEqual(api.verify(report,result), {"cases":1, "below_target":1})
        result["result"]["data_array"][0][-1] = "0"
        with self.assertRaises(ValueError):
            api.verify(report,result)
        for value in (True, float("nan"), -1, 1.01):
            with self.assertRaises(ValueError):
                api.prepare(dict(report, results=[dict(case, scores=dict(scores,accuracy=value))]))
