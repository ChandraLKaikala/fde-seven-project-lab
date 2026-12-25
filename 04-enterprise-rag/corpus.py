"""Bounded local document ingestion and explicit relationship graph. Synthetic data only."""
import hashlib, json, os, sqlite3, io, subprocess, tempfile
from pathlib import Path
from contextlib import contextmanager
from pydantic import BaseModel, Field, ConfigDict
from typing import Literal, Annotated

class NewDocument(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    title:str=Field(min_length=3,max_length=120)
    text:str=Field(min_length=10,max_length=60000)
    role:Literal["all","finance"]="finance"
    links:list[Annotated[str, Field(min_length=1,max_length=64)]]=Field(default_factory=list,max_length=8)
    kind:Literal["text","pdf","image"]="text"

@contextmanager
def connection():
    db=sqlite3.connect(os.getenv("RAG_CORPUS_DB","rag-corpus.db"))
    db.row_factory=sqlite3.Row
    try:
        db.execute("CREATE TABLE IF NOT EXISTS documents(id TEXT PRIMARY KEY, title TEXT NOT NULL, role TEXT NOT NULL, text TEXT NOT NULL, links TEXT NOT NULL, kind TEXT NOT NULL)")
        yield db
        db.commit()
    finally:db.close()

def additions(role):
    with connection() as db:
        return [{**dict(r),"links":json.loads(r["links"])} for r in db.execute("SELECT * FROM documents WHERE role='all' OR role=? ORDER BY id",(role,))]

def create(doc, allowed_ids):
    if not set(doc.links)<=set(allowed_ids):raise ValueError("Link targets must be existing authorized document IDs")
    data=doc.model_dump()
    pk="doc-"+hashlib.sha256(json.dumps(data,sort_keys=True).encode()).hexdigest()[:16]
    with connection() as db:
        db.execute("BEGIN IMMEDIATE")
        count=db.execute("SELECT count(*) FROM documents").fetchone()[0]
        if count>=50 and not db.execute("SELECT 1 FROM documents WHERE id=?",(pk,)).fetchone():raise ValueError("Workspace limit: 50 uploaded documents")
        db.execute("INSERT OR IGNORE INTO documents VALUES(?,?,?,?,?,?)",(pk,doc.title,doc.role,doc.text,json.dumps(doc.links),doc.kind))
    return {"id":pk,**data}

def read_document(filename,body):
    ext=Path(filename or "").suffix.lower()
    if len(body)>5*1024*1024:raise ValueError("Maximum file size: 5 MB")
    if ext in (".txt",".md"):return body.decode("utf-8")[:60000],"text"
    if ext==".pdf":
        from pypdf import PdfReader
        pdf=PdfReader(io.BytesIO(body))
        if len(pdf.pages)>20:raise ValueError("Maximum 20 PDF pages")
        return "\n".join(p.extract_text() or "" for p in pdf.pages)[:60000],"pdf"
    if ext in (".png",".jpg",".jpeg"):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/("input"+ext);p.write_bytes(body)
            return subprocess.run(["tesseract",str(p),"stdout"],capture_output=True,text=True,timeout=20,check=True).stdout[:60000],"image"
    raise ValueError("Supported formats: TXT, MD, text PDF, PNG, JPG")

def related(docs,seeds,max_depth=2,limit=8):
    """Traverse only the already authorized subgraph; no restricted node/edge metadata."""
    allowed={d["id"]:d for d in docs}
    adj={k:set() for k in allowed}
    for d in docs:
        for target in d.get("links",[]):
            if target in allowed:adj[d["id"]].add(target);adj[target].add(d["id"])
    visited=set(seeds);front=list(seeds);out=[]
    for depth in range(max_depth):
        nxt=[]
        for parent in front:
            for target in sorted(adj.get(parent,[])):
                if target not in visited:
                    visited.add(target);nxt.append(target);out.append({"from":parent,"to":target,"hop":depth+1})
                    if len(out)>=limit:return out
        front=nxt
    return out
