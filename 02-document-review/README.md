# 02 · Invoice and receipt review
Reference: [Dave Ebbelaar](https://youtu.be/YYeZh6Hac9E), [course handbook](https://learn.datalumina.com/docs/invoice-review).

Run backend from backend/: `pip install -r requirements.txt`, then `uvicorn main:app --reload`.
Run frontend from frontend/: `npm ci && npm run dev`. Open http://localhost:5173.
API docs: http://localhost:8000/docs. Use sample-invoice.txt or paste the prefilled sample. Upload works with text PDFs and bounded scanned PDF/image OCR; install Tesseract separately when running outside Docker. Text parser supports explicit label-based sample documents, not arbitrary invoice layouts.

The optional ollama_extract.py provides typed local LLM extraction; set EXTRACTION_MODE=ollama before launching the backend to enable it (Ollama must be running with the model pulled). It is not enabled by default. Azure Document Intelligence, Azure OpenAI and Azure Container Apps are deliberately not provisioned. Human review stays mandatory, and correction requests are recorded locally rather than sent. There is no public-facing authentication on this local prototype; do not expose the API to the internet.

### Exact Azure service option (not required or free-guaranteed)
If you already have the tutorial's Azure resources, install requirements-azure.txt.
Set the five AZURE_ variables defined by azure_extract.py, set EXTRACTION_MODE=azure and explicitly set ALLOW_BILLABLE_AZURE=yes only after confirming your quota/cost. Use /upload?kind=receipt for receipts (invoice default). This optional adapter uses the tutorial's Document Intelligence prebuilt invoice/receipt service and Azure OpenAI typed output; it has not been live-tested and has no credentials or provisioned resources here. The sample upload frontend uses the invoice default; Swagger exposes the kind parameter. No Azure calls are made by default.

## v4 local enhancements
Text labels cover common English, Dutch, German and French examples, and unambiguous comma decimals normalize before validation. Scanned PDFs use bounded page rendering and OCR (up to eight blank pages). OCR language support and precision depend on installed Tesseract data; manual verification remains required. The local typed model/Azure options remain optional.

## Concurrent reviews and validation

A new review starts at revision zero. Send the integer `revision` from the selected review with every correction and decision. Each accepted change increments it, including a request for correction. For compatibility, missing revisions mean zero. After the first change, a client that omits the revision receives a conflict. On HTTP 409, reload the queue and inspect the current fields before making another decision. The SQLite service checks the revision and writes the audit entry in the same transaction. Browser mode requires one editing tab per profile. Web Locks reject simultaneous writes in supporting clients. Older tabs and unsupported browsers cannot enforce this rule. Browser storage does not offer SQLite transaction guarantees.

Blank labels remain missing even when the next line contains another field. Local text input and extracted uploads are limited to 100,000 characters. A malformed upload returns 422 without creating a review. Existing records are not re-extracted. Check older pending documents against their original sources before approval. The browser-only mode compares monetary amounts using exact integer cents with the same 16-digit whole-part limit as the API.

## Ambiguous evidence and duplicate review

The label parser leaves a field empty when repeated labels or their language aliases disagree. Identical repeats and equivalent two-place comma decimals are accepted. Localized number labels such as `Bonnummer` and `Rechnungsnummer` also identify the document type. A document containing both invoice and receipt markers has unknown type. Both browser and server paths normalize accents and match complete GL keywords and listed compounds, including `Kantoorartikelen` and `Reisekosten`. Unlisted compounds need manual review. For example, `Preis` does not imply travel. Multiple matching GL accounts require a correction. Check the original document before supplying a value. These rules do not reconstruct missing data or re-extract older sources.

Duplicate review uses both vendor and document number. It normalizes Unicode NFC, lowercase and runs of whitespace. Punctuation and leading zeros remain significant. Pending, correction-requested and approved records reserve the identity. Rejected records keep their history and no longer block resubmission. If two pending records collide, check the originals, reject the redundant copy or correct its identity, then reload the queue. An approved record remains final.

The queue recalculates conflicts for editable records. The SQLite service repeats the check in the approval transaction so an older screen cannot approve a newly conflicting invoice. Browser mode checks its current local snapshot and still requires one editing tab. Neither mode verifies the identity of a supplier against an external registry.
