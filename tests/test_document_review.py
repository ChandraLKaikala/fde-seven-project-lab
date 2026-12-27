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


class InvoiceIntegrity(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        mod.DB = str(Path(tmp.name) / "review.db")
        self.client = TestClient(mod.app)
        self.addCleanup(self.client.close)

    def test_blank_fields_cannot_borrow_the_next_line(self):
        for value, field in [("Tulip Office Supplies","vendor"),("INV-2026-017","document_number")]:
            text = SAMPLE.replace(value, "  ").replace("\n", "\r\n")
            row = self.client.post("/reviews",json={"text":text}).json()
            self.assertIsNone(row[field])
            self.assertIn("Missing "+field,row["errors"])
            response = self.client.post(f"/reviews/{row['id']}/decision",json={"action":"approved","reason":"Inspected"})
            self.assertEqual(response.status_code,409)

    def test_invalid_sources_never_create_reviews(self):
        self.assertEqual(self.client.post("/reviews",json={"text":" \n "}).status_code,422)
        for name, content in [("broken.pdf",b"%PDF-1.7 garbage"),("large.txt",b"x"*100001)]:
            result = self.client.post("/upload",files={"file":(name,content)})
            self.assertEqual(result.status_code,422)
        self.assertEqual(self.client.get("/activity").json(),{"count":0})

    def test_unknown_history_and_invalid_ids(self):
        self.assertEqual(self.client.get("/reviews/1/history").status_code,404)
        for pk in (0,-1,2**63):
            path=f"/reviews/{pk}"
            self.assertEqual(self.client.get(path+"/history").status_code,422)
            self.assertEqual(self.client.post(path+"/decision",json=dict(action="rejected",reason="Wrong id")).status_code,422)
            self.assertEqual(self.client.put(path,json=dict(type="unknown",reason="Wrong id")).status_code,422)

    def test_stale_corrections_and_decisions_leave_no_audit_event(self):
        row = self.client.post("/reviews",json={"text":SAMPLE}).json()
        path = f"/reviews/{row['id']}"
        correction = dict(row,reason="Checked source",vendor="Updated supplier")
        saved = self.client.put(path,json=correction).json()
        self.assertEqual(saved["revision"],1)
        self.assertEqual(self.client.put(path,json=correction).status_code,409)
        approval=dict(action="approved",reason="Verified invoice")
        for stale in (approval,dict(approval,revision=0)):
            self.assertEqual(self.client.post(path+"/decision",json=stale).status_code,409)
        self.assertEqual(self.client.get("/reviews").json()[0]["vendor"],"Updated supplier")
        latest = self.client.post(path+"/decision",json=dict(approval,revision=1)).json()
        self.assertEqual(latest["revision"],2)
        self.assertEqual([r["action"] for r in self.client.get(path+"/history").json()],["corrected","approved"])

    def test_request_then_correct_then_approve(self):
        row = self.client.post("/reviews",json={"text":SAMPLE}).json()
        path = f"/reviews/{row['id']}"
        requested=self.client.post(path+"/decision",json=dict(action="correction_requested",reason="Check source")).json()
        self.assertEqual(requested["revision"],1)
        update=dict(row,reason="Checked source")
        self.assertEqual(self.client.put(path,json=update).status_code,409)
        saved=self.client.put(path,json=dict(update,revision=1)).json()
        self.assertEqual(saved["status"],"pending")
        approval=dict(action="approved",reason="Validated",revision=saved["revision"])
        self.assertEqual(self.client.post(path+"/decision",json=approval).status_code,200)

class ApprovalConflicts(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        mod.DB = str(Path(tmp.name)/"reviews.db")
        self.client = TestClient(mod.app)
        self.addCleanup(self.client.close)

    def submit(self, text=SAMPLE):
        response = self.client.post("/reviews",json={"text":text})
        self.assertEqual(response.status_code,201)
        return response.json()

    def decide(self, review, action="approved"):
        return self.client.post(f"/reviews/{review['id']}/decision",json={
            "action":action,"revision":review["revision"],"reason":"Checked original"})

    def test_contradictory_source_cannot_pass(self):
        for i,(extra,field) in enumerate([("Total: 322.00","total"),("Totaal: 44,00","total"),
                                           ("Fournisseur: Other","vendor"),("Receipt number: Other","document_number")]):
            with self.subTest(extra=extra):
                row=self.submit(SAMPLE.replace("017",str(i))+"\n"+extra)
                self.assertIsNone(row[field])
                self.assertEqual(self.decide(row).status_code,409)

    def test_repeated_evidence_and_unambiguous_corrections(self):
        row=self.submit(SAMPLE+"\nTotaal: 121,00\nVendor: Tulip Office Supplies")
        self.assertEqual(row["errors"],[])
        conflict=self.submit(SAMPLE.replace("017","018")+"\nTotal: 999")
        corrected=self.client.put(f"/reviews/{conflict['id']}",json=dict(conflict,total="121.00",reason="Matched original")).json()
        self.assertEqual(self.decide(corrected).status_code,200)

    def test_uncertain_kind_and_gl_require_correction(self):
        ambiguous=self.submit(SAMPLE+"\nRECEIPT")
        self.assertEqual(ambiguous["type"],"unknown")
        self.assertEqual(self.decide(ambiguous).status_code,409)
        multi=self.submit(SAMPLE.replace("017","018").replace("Office stationery","Office and travel"))
        self.assertIsNone(multi["gl_account"])
        self.assertEqual(self.decide(multi).status_code,409)

    def test_normalized_duplicates_rechecked_at_approval_and_after_rejection(self):
        first=self.submit()
        duplicate=self.submit(SAMPLE.replace("Tulip Office Supplies","TULIP  OFFICE supplies").replace("INV-","inv-"))
        self.assertIn("Possible duplicate",duplicate["errors"])
        self.assertEqual(self.decide(first).status_code,409)
        self.assertEqual(self.client.get("/reviews").json()[1]["errors"],["Possible duplicate"])
        self.assertEqual(self.client.get(f"/reviews/{first['id']}/history").json(),[])
        self.assertEqual(self.decide(duplicate,"rejected").status_code,200)
        self.assertEqual(self.client.get("/reviews").json()[1]["errors"],[])
        self.assertEqual(self.decide(first).status_code,200)
        self.assertEqual(self.decide(self.submit()).status_code,409)

    def test_resubmission_and_correction_recompute_conflicts(self):
        failed=self.submit()
        self.assertEqual(self.decide(failed,"rejected").status_code,200)
        new=self.submit()
        self.assertEqual(new["errors"],[])
        second=self.submit(SAMPLE.replace("017","018"))
        path=f"/reviews/{second['id']}"
        conflict=self.client.put(path,json=dict(second,document_number=new["document_number"],reason="Verified number")).json()
        self.assertIn("Possible duplicate", conflict["errors"])
        self.assertEqual(self.decide(new).status_code,409)
        fixed=self.client.put(path,json=dict(conflict,document_number="INV-019",reason="Resolved number")).json()
        self.assertEqual(self.decide(fixed).status_code,200)
        self.assertEqual(self.decide(new).status_code,200)

    def test_original_approval_racing_a_correction_cannot_double_approve(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Barrier
        first = self.submit()
        second = self.submit(SAMPLE.replace("017","018"))
        ready = Barrier(2)

        def approve_first():
            ready.wait(timeout=5)
            return self.decide(first).status_code

        def correct_second():
            ready.wait(timeout=5)
            changed = dict(second, document_number=first["document_number"],reason="Checked source")
            return self.client.put(f"/reviews/{second['id']}",json=changed)

        with ThreadPoolExecutor(max_workers=2) as pool:
            result = pool.submit(approve_first)
            revised = pool.submit(correct_second).result(timeout=10)
            self.assertIn(result.result(timeout=10), (200,409))
        self.assertEqual(revised.status_code,200)
        self.assertIn("Possible duplicate",revised.json()["errors"])
        self.assertEqual(self.decide(revised.json()).status_code,409)
        self.assertLessEqual(sum(r["status"]=="approved" for r in self.client.get("/reviews").json()),1)

    def test_normalization_preserves_distinct_numbers_and_zeroes(self):
        row = self.submit(SAMPLE.replace("Tulip Office Supplies","Café Goods"))
        duplicate = self.submit(SAMPLE.replace("Tulip Office Supplies","CAFE\u0301  GOODS"))
        self.assertIn("Possible duplicate",duplicate["errors"])
        for number in ("INV-2026-17","INV2026017"):
            distinct = self.submit(SAMPLE.replace("Tulip Office Supplies","Café Goods").replace(row["document_number"],number))
            self.assertEqual(distinct["errors"],[])

class InvoiceLanguageEvidence(unittest.TestCase):
    def test_number_labels_contribute_type_evidence(self):
        for label, kind, other in [
            ("Factuurnummer", "invoice", "BON"),
            ("Rechnungsnummer", "invoice", "QUITTUNG"),
            ("Nume\u0301ro de facture", "invoice", "REÇU"),
            ("Numéro de reçu", "receipt", "FACTURE"),
            ("Bonnummer", "receipt", "FACTUUR"),
        ]:
            with self.subTest(label=label):
                text = f"{label}: 44"
                self.assertEqual(mod.extract(text)["type"], kind)
                self.assertEqual(mod.extract(text)["document_number"], "44")
                self.assertEqual(mod.extract(other + "\n" + text)["type"], "unknown")

    def test_gl_matches_words_without_classifying_unrelated_prices(self):
        for description, account in [
            ("Preis", None), ("Reissue", None), ("Officer", None),
            ("Bürobedarf Preis", "6300"), ("Reisekosten", "6400"),
            ("Reiskosten", "6400"), ("Re\u0301paration", "6200"),
            ("Kantoorartikelen", "6300"), ("Office / travel", None),
        ]:
            with self.subTest(description=description):
                errors, gl = mod.validate({**mod.extract(SAMPLE), "description": description})
                self.assertEqual(gl, account)
                self.assertEqual(bool(errors), account is None)
