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
    def field(name):
        m=re.search(r"(?im)^[^\S\r\n]*"+name+r"[^\S\r\n]*:([^\r\n]*)",text)
        return (m.group(1).strip() or None) if m else None
    kind="receipt" if re.search(r"(?im)^\s*(?:receipt|bon|quittung|reçu)\b",text) else "invoice" if re.search(r"(?im)^\s*(?:invoice|factuur|rechnung|facture)\b",text) else "unknown"
    values={"type":kind,"vendor":field("(?:vendor|supplier|leverancier|lieferant|fournisseur)"),"document_number":field("(?:(?:invoice|receipt)(?: number| no| #)?|factuurnummer|rechnungsnummer|bonnummer|numéro de facture|numéro de reçu)"),"date":field("(?:date|datum)"),"currency":field("(?:currency|valuta|währung|devise)"),"net":field("(?:net|netto)"),"vat":field("(?:vat|tax|btw|mwst|tva)"),"total":field("(?:total|totaal|gesamt)"),"description":field("(?:description|omschrijving|beschreibung)")}
    for k in ("net","vat","total"):
        # Only unambiguous comma decimals are normalized; ambiguous grouping is reviewed.
        if values[k] and re.fullmatch(r"\d+,\d{2}",values[k]):values[k]=values[k].replace(",",".")
    return values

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
    desc=(d.get("description") or "").lower()
    gl=next((code for term,code in [("cleaning","6100"),("schoonmaak","6100"),("reinigung","6100"),("nettoyage","6100"),("repair","6200"),("reparatie","6200"),("reparatur","6200"),("réparation","6200"),("office","6300"),("kantoor","6300"),("büro","6300"),("bureau","6300"),("travel","6400"),("reis","6400"),("reise","6400"),("voyage","6400")] if term in desc),None)
    if not gl: errors.append("No GL suggestion; manual correction required")
    return errors,gl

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
    errors,gl=validate(d)
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        for row in c.execute("SELECT data FROM reviews"):
            prev=json.loads(row["data"])
            if d["vendor"] and d["document_number"] and (prev["vendor"],prev["document_number"])==(d["vendor"],d["document_number"]): errors.append("Possible duplicate");break
        d.update(errors=errors,gl_account=gl)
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
        return [dict({"revision":0},id=r["id"],status=r["status"],**json.loads(r["data"])) for r in c.execute("SELECT * FROM reviews ORDER BY id DESC")]
@app.post("/reviews/{pk}/decision")
def decide(pk:ReviewID,decision:Decision):
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        row=c.execute("SELECT * FROM reviews WHERE id=?",(pk,)).fetchone()
        if not row: raise HTTPException(404,"Unknown review")
        if row["status"]!="pending": raise HTTPException(409,"Decision already final")
        data = json.loads(row["data"])
        data["revision"] = decision.next_revision(row)
        if decision.action=="approved" and data["errors"]: raise HTTPException(409,"Resolve exceptions before approval")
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
    errors,gl=validate(d)
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        row=c.execute("SELECT * FROM reviews WHERE id=?",(pk,)).fetchone()
        if not row:raise HTTPException(404,"Unknown review")
        if row["status"] not in ("pending","correction_requested"):raise HTTPException(409,"Final decisions cannot be edited")
        d["revision"] = correction.next_revision(row)
        for r in c.execute("SELECT data FROM reviews WHERE id<>?",(pk,)):
            prev=json.loads(r["data"])
            if d["vendor"] and d["document_number"] and (prev.get("vendor"),prev.get("document_number"))==(d["vendor"],d["document_number"]):
                errors.append("Possible duplicate");break
        d.update(errors=errors,gl_account=gl)
        c.execute("UPDATE reviews SET data=?,status='pending' WHERE id=?",(json.dumps(d),pk))
        c.execute("INSERT INTO history(review_id,action,reason,timestamp) VALUES(?,?,?,?)",(pk,"corrected",correction.reason,datetime.now(timezone.utc).isoformat()))
    return dict(id=pk,status="pending",**d)
