import importlib.util, sys, tempfile, unittest
from pathlib import Path
from fastapi.testclient import TestClient
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location("document_review",ROOT/"02-document-review/backend/main.py")
mod=importlib.util.module_from_spec(spec);sys.modules[spec.name]=mod;spec.loader.exec_module(mod)
SAMPLE=(ROOT/"02-document-review/sample-invoice.txt").read_text()
class ReviewTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();mod.DB=str(Path(self.tmp.name)/"test.db");self.client=TestClient(mod.app)
    def tearDown(self): self.client.close();self.tmp.cleanup()
    def post(self,text=SAMPLE):return self.client.post("/reviews",json={"text":text})
    def test_good_invoice(self):
        r=self.post();self.assertEqual(r.status_code,201);self.assertEqual(r.json()["errors"],[]);self.assertEqual(r.json()["gl_account"],"6300")
    def test_approve(self):
        id=self.post().json()["id"];r=self.client.post(f"/reviews/{id}/decision",json={"action":"approved","reason":"Verified against source"})
        self.assertEqual(r.status_code,200);self.assertEqual(self.client.get(f"/reviews/{id}/history").json()[0]["action"],"approved")
        self.assertEqual(self.client.post(f"/reviews/{id}/decision",json={"action":"rejected","reason":"Late change"}).status_code,409)
    def test_duplicate(self):
        self.post();self.assertIn("Possible duplicate",self.post().json()["errors"])
    def test_wrong_total(self):
        id=self.post(SAMPLE.replace("121.00","125.00")).json()["id"]
        self.assertEqual(self.client.post(f"/reviews/{id}/decision",json={"action":"approved","reason":"Verified"}).status_code,409)
    def test_reject(self):
        id=self.post("UNKNOWN DOCUMENT").json()["id"]
        self.assertEqual(self.client.post(f"/reviews/{id}/decision",json={"action":"rejected","reason":"Unknown document"}).status_code,200)
    def test_upload(self):
        self.assertEqual(self.client.post("/upload",files={"file":("invoice.txt",SAMPLE,"text/plain")}).status_code,201)
        self.assertEqual(self.client.post("/upload",files={"file":("bad.exe",b"abc","application/octet-stream")}).status_code,422)
    def test_404(self):
        self.assertEqual(self.client.post("/reviews/999/decision",json={"action":"rejected","reason":"Unknown"}).status_code,404)
    def test_receipt(self):
        r=self.post(SAMPLE.replace("INVOICE","RECEIPT").replace("Invoice number","Receipt number")).json();self.assertEqual(r["type"],"receipt")
    def test_invalid_dates(self):
        for value in ["2026-02-30","2026-1-1","garbage",""]:
            with self.subTest(value=value):self.assertTrue(mod.validate(mod.extract(SAMPLE.replace("2026-12-01",value)))[0])
    def test_invalid_amounts(self):
        for value in ["NaN","Infinity","-1","1.000","bad"]:
            with self.subTest(value=value):self.assertTrue(mod.validate(mod.extract(SAMPLE.replace("100.00",value)))[0])
    def test_arithmetic_cases(self):
        from decimal import Decimal
        for i in range(1,101):
            with self.subTest(i=i):
                net=Decimal(i);vat=net*Decimal(".21");total=net+vat
                d=mod.extract(SAMPLE);d.update(net=str(net),vat=f"{vat:.2f}",total=f"{total:.2f}")
                self.assertEqual(mod.validate(d)[0],[])
                d["total"]=f"{total+Decimal('.01'):.2f}";self.assertIn("Net + VAT does not equal total",mod.validate(d)[0])
if __name__=="__main__":unittest.main()

class MultilingualTests(unittest.TestCase):
    def test_dutch_invoice_label_and_decimal_normalization(self):
        text="FACTUUR\nLeverancier: Tulip\nFactuurnummer: NL-01\nDatum: 2026-12-01\nValuta: EUR\nNetto: 100,00\nBTW: 21,00\nTotaal: 121,00\nOmschrijving: Kantoorartikelen"
        result=mod.extract(text)
        self.assertEqual(result["type"],"invoice")
        self.assertEqual(result["total"],"121.00")
        self.assertEqual(mod.validate(result),([], "6300"))
