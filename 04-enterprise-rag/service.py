"""Authenticated RAG HTTP API. User identity is derived from server-side key mapping."""
import os, secrets, sqlite3, json, time
from contextlib import contextmanager
from fastapi import FastAPI, HTTPException, Header, File, UploadFile, Form
from pydantic import BaseModel, Field
from typing import Annotated, Literal
from rag import query,permitted
from corpus import NewDocument,create,read_document
from advanced import corrective,graph_query
app=FastAPI(title="Enterprise Knowledge Assistant")
DB=os.getenv("RAG_DB","rag-traces.db")
@contextmanager
def db():
    c=sqlite3.connect(DB);c.row_factory=sqlite3.Row
    try:
        c.execute("CREATE TABLE IF NOT EXISTS traces(id INTEGER PRIMARY KEY, role TEXT, timestamp REAL, latency_ms INTEGER, sources TEXT, status TEXT)")
        yield c;c.commit()
    except Exception:c.rollback();raise
    finally:c.close()
def identity(auth):
    employee=os.getenv("EMPLOYEE_KEY","local-employee-demo")
    finance=os.getenv("FINANCE_KEY","local-finance-demo")
    token=auth[7:] if auth and auth.startswith("Bearer ") else ""
    if secrets.compare_digest(token,finance):return "finance"
    if secrets.compare_digest(token,employee):return "employee"
    raise HTTPException(401,"Invalid knowledge access token")
class Question(BaseModel):
    question:str=Field(min_length=2,max_length=2000)
    mode:Literal["semantic","keyword","corrective","graph"]="semantic"
@app.get("/health")
def health():return {"status":"ok"}
@app.get("/documents")
def docs(authorization:Annotated[str|None,Header()]=None):
    return permitted(identity(authorization))

@app.post("/documents",status_code=201)
def ingest(v:NewDocument,authorization:Annotated[str|None,Header()]=None):
    if identity(authorization)!="finance":raise HTTPException(403,"Finance workspace required for ingestion")
    # Never disclose a restricted link from a public document.
    allowed=[d["id"] for d in permitted("finance") if v.role=="finance" or d["role"]=="all"]
    try:return create(v,allowed)
    except ValueError as e:raise HTTPException(422,str(e))

@app.post("/upload",status_code=201)
def upload(file:UploadFile=File(...),title:str=Form(...),role:Literal["all","finance"]=Form("finance"),links:str=Form(""),authorization:Annotated[str|None,Header()]=None):
    if identity(authorization)!="finance":raise HTTPException(403,"Finance workspace required for ingestion")
    try:
        text,kind=read_document(file.filename,file.file.read(5*1024*1024+1))
        if not text.strip():raise ValueError("No extractable text; use image OCR for scans")
        v=NewDocument(title=title,text=text,role=role,links=[x.strip() for x in links.split(",") if x.strip()],kind=kind)
    except Exception:raise HTTPException(422,"Unable to extract supported document or invalid metadata")
    return ingest(v,authorization)
@app.post("/ask")
def ask(v:Question,authorization:Annotated[str|None,Header()]=None):
    role=identity(authorization);start=time.monotonic();status="ok";result=None
    try:
        result=corrective(v.question,role) if v.mode=="corrective" else graph_query(v.question,role) if v.mode=="graph" else query(v.question,role,v.mode)
    except Exception:
        status="error"
    latency=int((time.monotonic()-start)*1000)
    with db() as c:
        pk=c.execute("INSERT INTO traces(role,timestamp,latency_ms,sources,status) VALUES(?,?,?,?,?)",(role,time.time(),latency,json.dumps([s["id"] for s in (result or {}).get("sources",[])]),status)).lastrowid
    if status=="error":raise HTTPException(503,"Local model unavailable. Start Ollama and pull generation and embedding models.")
    return {**result,"trace_id":pk,"latency_ms":latency,"role":role}
@app.get("/traces")
def traces(authorization:Annotated[str|None,Header()]=None):
    role=identity(authorization)
    with db() as c:return [dict(r) for r in c.execute("SELECT * FROM traces WHERE role=? ORDER BY id DESC LIMIT 100",(role,))]
