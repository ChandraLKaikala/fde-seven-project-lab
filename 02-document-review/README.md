# 02 · Invoice and receipt review
Reference: [Dave Ebbelaar](https://youtu.be/YYeZh6Hac9E), [course handbook](https://learn.datalumina.com/docs/invoice-review).

Run backend from backend/: `pip install -r requirements.txt`, then `uvicorn main:app --reload`.
Run frontend from frontend/: `npm install && npm run dev`. Open http://localhost:5173.
API docs: http://localhost:8000/docs. Use sample-invoice.txt or paste the prefilled sample. Upload works with text PDFs and bounded scanned PDF/image OCR; install Tesseract separately when running outside Docker. Text parser supports explicit label-based sample documents, not arbitrary invoice layouts.

The optional ollama_extract.py provides typed local LLM extraction; set EXTRACTION_MODE=ollama before launching the backend to enable it (Ollama must be running with the model pulled). It is not enabled by default. Azure Document Intelligence, Azure OpenAI and Azure Container Apps are deliberately not provisioned. Human review stays mandatory, and correction requests are recorded locally rather than sent. There is no public-facing authentication on this local prototype; do not expose the API to the internet.

### Exact Azure service option (not required or free-guaranteed)
If you already have the tutorial's Azure resources, install requirements-azure.txt.
Set the five AZURE_ variables defined by azure_extract.py, set EXTRACTION_MODE=azure and explicitly set ALLOW_BILLABLE_AZURE=yes only after confirming your quota/cost. Use /upload?kind=receipt for receipts (invoice default). This optional adapter uses the tutorial's Document Intelligence prebuilt invoice/receipt service and Azure OpenAI typed output; it has not been live-tested and has no credentials or provisioned resources here. The sample upload frontend uses the invoice default; Swagger exposes the kind parameter. No Azure calls are made by default.

## v4 local enhancements
Text labels cover common English, Dutch, German and French examples, and unambiguous comma decimals normalize before validation. Scanned PDFs use bounded page rendering and OCR (up to eight blank pages). OCR language support and precision depend on installed Tesseract data; manual verification remains required. The local typed model/Azure options remain optional.
