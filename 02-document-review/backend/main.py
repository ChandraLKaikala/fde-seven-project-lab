"""Local finance document review; no payment or outbound messages."""
import re, io, os, sqlite3, json, subprocess, tempfile
from pathlib import Path
from decimal import Decimal, InvalidOperation
from datetime import datetime, timezone
from contextlib import contextmanager
from fastapi import FastAPI, File, UploadFile, HTTPException, Path as PathParam
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, ConfigDict
from typing import Literal, Annotated
import pdfplumber
import unicodedata
from collections import Counter

app = FastAPI(title="Northstar Document Review")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173","http://127.0.0.1:5173"], allow_methods=["GET","POST","PUT"],allow_headers=["Content-Type"])
DB=os.getenv("REVIEW_DB","review.db")
ReviewID = Annotated[int, PathParam(ge=1, le=2**63-1)]
@contextmanager
def db():
    conn=sqlite3.connect(DB)
    conn.row_factory=sqlite3.Row
    try:
        conn.execute("CREATE TABLE IF NOT EXISTS reviews(id INTEGER PRIMARY KEY, data TEXT NOT NULL, status TEXT NOT NULL)")
        conn.execute("CREATE TABLE IF NOT EXISTS history(id INTEGER PRIMARY KEY, review_id INTEGER, action TEXT, reason TEXT, timestamp TEXT)")
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally: conn.close()

def extract(text):
    text = unicodedata.normalize('NFC', text)
    def field(name, money=False):
        pattern = r"(?im)^[^\S\r\n]*(?:" + name + r")[^\S\r\n]*:([^\r\n]*)"
        observed = set()
        for match in re.finditer(pattern, text):
            value = match[1].strip()
            if money and re.fullmatch(r"[0-9]+,[0-9]{2}", value):
                value = value.replace(",", ".")
            observed.add(value)
        # No first/last value wins when the source contradicts itself.
        return (observed.pop() or None) if len(observed) == 1 else None

    receipt = re.search(r"(?im)^[^\S\r\n]*(?:receipt|bon|quittung|reçu|bonnummer|numéro de reçu)\b",text)
    invoice = re.search(r"(?im)^[^\S\r\n]*(?:invoice|factuur|rechnung|facture|factuurnummer|rechnungsnummer|numéro de facture)\b",text)
    kind = "unknown" if bool(receipt) == bool(invoice) else "receipt" if receipt else "invoice"
    return {
        "type":kind,
        "vendor":field("vendor|supplier|leverancier|lieferant|fournisseur"),
        "document_number":field("(?:invoice|receipt)(?: number| no| #)?|factuurnummer|rechnungsnummer|bonnummer|numéro de facture|numéro de reçu"),
        "date":field("date|datum"),"currency":field("currency|valuta|währung|devise"),
        "net":field("net|netto",money=True),"vat":field("vat|tax|btw|mwst|tva",money=True),
        "total":field("total|totaal|gesamt",money=True),
        "description":field("description|omschrijving|beschreibung")
    }

GL_TERMS = {
    "6100": frozenset("cleaning schoonmaak schoonmaakkosten schoonmaakdienst reinigung reinigungskosten nettoyage".split()),
    "6200": frozenset("repair repairs reparatie reparaties reparatiekosten reparatur reparaturen reparaturkosten réparation réparations".split()),
    "6300": frozenset("office offices kantoor kantoorartikelen kantoorkosten kantoormateriaal büro bürobedarf büromaterial bürokosten bureau bureaux".split()),
    "6400": frozenset("travel travelling traveling reis reizen reiskosten reise reisen reisekosten voyage voyages".split()),
}

def validate(d):
    errors=[]
    for key in ("vendor","document_number","date","currency","net","vat","total"):
        if not (d.get(key) or "").strip(): errors.append("Missing "+key)
    if d.get("type") not in ("invoice","receipt"): errors.append("Unknown document type")
    if d.get("currency") != "EUR": errors.append("Currency must be EUR")
    try:
        if datetime.strptime(d.get("date") or "","%Y-%m-%d").date().isoformat()!=d["date"]: raise ValueError()
    except (ValueError,TypeError): errors.append("Date must be YYYY-MM-DD")
    try:
        amounts = [d[k] for k in ("net", "vat", "total")]
        if any(not isinstance(v, str) or not re.fullmatch(r"[0-9]{1,16}(?:[.][0-9]{1,2})?", v)
               for v in amounts):
            raise InvalidOperation
        vals = [Decimal(v) for v in amounts]
        if vals[0]+vals[1]!=vals[2]: errors.append("Net + VAT does not equal total")
    except (InvalidOperation,TypeError,KeyError): errors.append("Amounts must be nonnegative decimal values with at most two fractional digits and 16 integer digits")
    desc = unicodedata.normalize("NFC", d.get("description") or "").lower()
    words = set(re.findall(r"\w+", desc))
    accounts = {code for code, terms in GL_TERMS.items() if not terms.isdisjoint(words)}
    gl = accounts.pop() if len(accounts) == 1 else None
    if not gl: errors.append("No GL suggestion; manual correction required")
    return errors,gl

def identity(data):
    # Keep punctuation and leading zeros; normalize casing, spacing and NFC only.
    fields = tuple(unicodedata.normalize("NFC", " ".join((data.get(k) or "").split())).lower()
                   for k in ("vendor", "document_number"))
    return fields if all(fields) else None


def active_conflict(conn, data, exclude=0):
    key = identity(data)
    if key is None:
        return False
    others = conn.execute("SELECT data FROM reviews WHERE status <> 'rejected' AND id <> ?", (exclude,))
    return any(identity(json.loads(r["data"])) == key for r in others)


def checked(data, duplicate):
    errors, gl = validate(data)
    if duplicate:
        errors.append("Possible duplicate")
    return {**data, "errors":errors, "gl_account":gl}


def file_text(name,body):
    ext=Path(name).suffix.lower()
    if ext==".txt": return body.decode("utf-8")
    if ext==".pdf":
        with pdfplumber.open(io.BytesIO(body)) as pdf:
            if len(pdf.pages)>30: raise ValueError("PDF has too many pages")
            texts=[p.extract_text() or "" for p in pdf.pages]
            blank=[i for i,t in enumerate(texts) if not t.strip()]
            if len(blank)>8:raise ValueError("Scanned PDF OCR limit: eight pages")
            for i in blank:
                page=pdf.pages[i]
                if page.width*page.height>2_000_000:raise ValueError("PDF page dimensions too large")
                with tempfile.TemporaryDirectory() as tmp:
                    path=Path(tmp)/"page.png";page.to_image(resolution=150).original.save(path)
                    texts[i]=subprocess.run(["tesseract",str(path),"stdout"],capture_output=True,text=True,check=True,timeout=25).stdout
        return "\n".join(texts)
    if ext in (".png",".jpg",".jpeg"):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/("input"+ext);path.write_bytes(body)
            return subprocess.run(["tesseract",str(path),"stdout"],capture_output=True,text=True,timeout=30,check=True).stdout
    raise ValueError("Use .txt, .pdf, .png or .jpg")

class TextDocument(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    text: str=Field(min_length=1,max_length=100000)
class ReviewChange(BaseModel):
    revision: int = Field(default=0, ge=0, strict=True)

    def next_revision(self, row):
        current = json.loads(row["data"]).get("revision", 0)
        if self.revision != current:
            raise HTTPException(409, "Review changed. Reload and check the latest fields before continuing.")
        return current + 1

class Decision(ReviewChange):
    model_config = ConfigDict(str_strip_whitespace=True)
    action: Literal["approved","rejected","correction_requested"]
    reason: str=Field(min_length=3,max_length=1000)

def create_review(text, extracted=None):
    if extracted is not None:
        d=extracted
    elif os.getenv("EXTRACTION_MODE") == "ollama":
        try:
            from ollama_extract import extract_with_model
            d=extract_with_model(text)
        except Exception:
            raise HTTPException(502,"Local model extraction unavailable; check Ollama and model")
    else:
        d=extract(text)
    d["revision"] = 0
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        d = checked(d, active_conflict(c, d))
        pk=c.execute("INSERT INTO reviews(data,status) VALUES(?,?)",(json.dumps(d),"pending")).lastrowid
    return dict(id=pk,status="pending",**d)

@app.get("/health")
def health(): return {"status":"ok"}
@app.post("/reviews",status_code=201)
def from_text(doc:TextDocument): return create_review(doc.text)
@app.post("/upload",status_code=201)
def upload(file:UploadFile=File(...),kind:Literal["invoice","receipt"]="invoice"):
    body=file.file.read(10*1024*1024+1)
    if len(body)>10*1024*1024: raise HTTPException(413,"Maximum 10 MB")
    if os.getenv("EXTRACTION_MODE")=="azure":
        try:
            from azure_extract import extract_azure
            if Path(file.filename or "").suffix.lower() not in (".pdf",".png",".jpg",".jpeg"):
                raise HTTPException(422,"Azure extraction accepts PDF and images")
            return create_review("",extracted=extract_azure(body,kind))
        except HTTPException: raise
        except Exception: raise HTTPException(502,"Azure extraction unavailable or not explicitly enabled")
    try: txt=file_text(file.filename or "",body)
    except Exception as exc:
        # PDF parsing/rendering raises several library-specific exception types.
        if Path(file.filename or "").suffix.lower() != ".pdf" and not isinstance(exc, (ValueError,OSError,subprocess.SubprocessError)):
            raise
        raise HTTPException(422,"Unable to extract document using local parser") from None
    if not txt.strip(): raise HTTPException(422,"No text extracted")
    if len(txt)>100000: raise HTTPException(422,"Extracted text exceeds 100,000 characters")
    return create_review(txt)
@app.get("/activity")
def activity():
    with db() as c:
        pending = c.execute("SELECT count(*) FROM reviews WHERE status IN ('pending','correction_requested')")
        return {"count": pending.fetchone()[0]}

@app.get("/reviews")
def reviews():
    with db() as c:
        rows = [{"revision":0, **json.loads(r["data"]), "id":r["id"], "status":r["status"]}
                for r in c.execute("SELECT * FROM reviews ORDER BY id DESC")]
    active = Counter(identity(row) for row in rows if row["status"] != "rejected")
    for index, row in enumerate(rows):
        if row["status"] in ("pending", "correction_requested"):
            key = identity(row)
            rows[index] = checked(row, key is not None and active[key] > 1)
    return rows


@app.post("/reviews/{pk}/decision")
def decide(pk:ReviewID,decision:Decision):
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        row=c.execute("SELECT * FROM reviews WHERE id=?",(pk,)).fetchone()
        if not row: raise HTTPException(404,"Unknown review")
        if row["status"]!="pending": raise HTTPException(409,"Decision already final")
        data = json.loads(row["data"])
        data["revision"] = decision.next_revision(row)
        if decision.action == "approved":
            expected = checked(data, active_conflict(c, data, pk))
            if expected["errors"] or data.get("gl_account") != expected["gl_account"]:
                raise HTTPException(409, "Recheck invoice fields and active duplicates before approval")
            data = expected
        c.execute("UPDATE reviews SET status=?, data=? WHERE id=?",(decision.action,json.dumps(data),pk))
        c.execute("INSERT INTO history(review_id,action,reason,timestamp) VALUES(?,?,?,?)",(pk,decision.action,decision.reason,datetime.now(timezone.utc).isoformat()))
        return {"id":pk,"status":decision.action,"revision":data["revision"]}
@app.get("/reviews/{pk}/history")
def history(pk:ReviewID):
    with db() as c:
        if not c.execute("SELECT 1 FROM reviews WHERE id=?",(pk,)).fetchone():
            raise HTTPException(404,"Unknown review")
        return [dict(r) for r in c.execute("SELECT * FROM history WHERE review_id=? ORDER BY id",(pk,))]

class Correction(ReviewChange):
    model_config = ConfigDict(str_strip_whitespace=True)
    type:Literal["invoice","receipt","unknown"]
    vendor:str|None=None
    document_number:str|None=None
    date:str|None=None
    currency:str|None=None
    net:str|None=None
    vat:str|None=None
    total:str|None=None
    description:str|None=None
    reason:str=Field(min_length=3,max_length=1000)

@app.put("/reviews/{pk}")
def correct(pk:ReviewID,correction:Correction):
    d=correction.model_dump(exclude={"reason"})
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        row=c.execute("SELECT * FROM reviews WHERE id=?",(pk,)).fetchone()
        if not row:raise HTTPException(404,"Unknown review")
        if row["status"] not in ("pending","correction_requested"):raise HTTPException(409,"Final decisions cannot be edited")
        d["revision"] = correction.next_revision(row)
        d = checked(d, active_conflict(c, d, pk))
        c.execute("UPDATE reviews SET data=?,status='pending' WHERE id=?",(json.dumps(d),pk))
        c.execute("INSERT INTO history(review_id,action,reason,timestamp) VALUES(?,?,?,?)",(pk,"corrected",correction.reason,datetime.now(timezone.utc).isoformat()))
    return dict(id=pk,status="pending",**d)
