"""Working customer discovery workshop: persistent requirements, decisions, KPIs."""
from contextlib import contextmanager
import os, sqlite3
from datetime import datetime, timezone
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field, ConfigDict
from typing import Literal

app=FastAPI(title="Discovery Workspace")
DB=os.getenv("DISCOVERY_DB","discovery.db")
@contextmanager
def db():
    con=sqlite3.connect(DB);con.row_factory=sqlite3.Row
    try:
        con.execute("CREATE TABLE IF NOT EXISTS requirements(id INTEGER PRIMARY KEY, title TEXT, stakeholder TEXT, acceptance TEXT, priority TEXT, status TEXT)")
        con.execute("CREATE TABLE IF NOT EXISTS interviews(id INTEGER PRIMARY KEY, stakeholder TEXT, question TEXT, finding TEXT, date TEXT)")
        con.execute("CREATE TABLE IF NOT EXISTS kpis(id INTEGER PRIMARY KEY, name TEXT, baseline REAL, target REAL, actual REAL, unit TEXT)")
        con.execute("CREATE TABLE IF NOT EXISTS risks(id INTEGER PRIMARY KEY, title TEXT, owner TEXT, likelihood INTEGER, impact INTEGER, mitigation TEXT, status TEXT)")
        yield con;con.commit()
    except Exception: con.rollback();raise
    finally:con.close()
class WorkshopInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, allow_inf_nan=False)

class Req(WorkshopInput):
    title:str=Field(min_length=3,max_length=200)
    stakeholder:str=Field(min_length=2,max_length=100)
    acceptance:str=Field(min_length=5,max_length=1000)
    priority:Literal["must","should","could","wont"]="must"
    status:Literal["proposed","accepted","implemented","verified"]="proposed"
class Interview(WorkshopInput):
    stakeholder:str=Field(min_length=2,max_length=100)
    question:str=Field(min_length=3,max_length=1000)
    finding:str=Field(min_length=3,max_length=2000)
class Risk(WorkshopInput):
    title:str=Field(min_length=3,max_length=200)
    owner:str=Field(min_length=2,max_length=100)
    likelihood:int=Field(ge=1,le=5)
    impact:int=Field(ge=1,le=5)
    mitigation:str=Field(min_length=3,max_length=1000)
    status:Literal["open","mitigated"]="open"
class KPI(WorkshopInput):
    name:str=Field(min_length=3,max_length=100)
    baseline:float
    target:float
    actual:float|None=None
    unit:str=Field(min_length=1,max_length=50)
@app.get("/activity")
def activity():
    with db() as c:
        return {"count": c.execute("SELECT count(*) FROM requirements").fetchone()[0]}

@app.get("/health")
def health():return {"status":"ok"}

@app.get("/workspace")
def workspace():
    # Read one consistent snapshot even if another workshop attendee edits a row.
    with db() as c:
        c.execute("BEGIN")
        return {table: [dict(row) for row in c.execute(f"SELECT * FROM {table} ORDER BY id")]
                for table in ("requirements", "interviews", "kpis", "risks")}

@app.post("/requirements",status_code=201)
def requirement(v:Req):
    with db() as c:
        pk=c.execute("INSERT INTO requirements(title,stakeholder,acceptance,priority,status) VALUES (?,?,?,?,?)",(v.title,v.stakeholder,v.acceptance,v.priority,v.status)).lastrowid
    return {"id":pk,**v.model_dump()}
@app.put("/requirements/{pk}")
def update(pk:int,v:Req):
    with db() as c:
        n=c.execute("UPDATE requirements SET title=?,stakeholder=?,acceptance=?,priority=?,status=? WHERE id=?",(v.title,v.stakeholder,v.acceptance,v.priority,v.status,pk)).rowcount
        if n!=1:raise HTTPException(404,"Requirement not found")
    return {"id":pk,**v.model_dump()}
@app.post("/interviews",status_code=201)
def interview(v:Interview):
    date=datetime.now(timezone.utc).isoformat()
    with db() as c:pk=c.execute("INSERT INTO interviews(stakeholder,question,finding,date) VALUES(?,?,?,?)",(v.stakeholder,v.question,v.finding,date)).lastrowid
    return {"id":pk,**v.model_dump(),"date":date}
@app.post("/kpis",status_code=201)
def kpi(v:KPI):
    with db() as c:pk=c.execute("INSERT INTO kpis(name,baseline,target,actual,unit) VALUES(?,?,?,?,?)",(v.name,v.baseline,v.target,v.actual,v.unit)).lastrowid
    return {"id":pk,**v.model_dump()}
@app.get("/export")
def export():
    w=workspace()
    return {"project":"Northstar Finance Review","scope":"Document review, exceptions, human approval","data_kind":"Fictional learning workspace; user-entered notes not independently verified",**w}

@app.post("/risks",status_code=201)
def risk(v:Risk):
    with db() as c:
        pk=c.execute("INSERT INTO risks(title,owner,likelihood,impact,mitigation,status) VALUES(?,?,?,?,?,?)",(v.title,v.owner,v.likelihood,v.impact,v.mitigation,v.status)).lastrowid
    return {"id":pk,**v.model_dump()}
@app.put("/risks/{pk}")
def risk_update(pk:int,v:Risk):
    with db() as c:
        n=c.execute("UPDATE risks SET title=?,owner=?,likelihood=?,impact=?,mitigation=?,status=? WHERE id=?",(v.title,v.owner,v.likelihood,v.impact,v.mitigation,v.status,pk)).rowcount
        if n!=1:raise HTTPException(404,"Risk not found")
    return {"id":pk,**v.model_dump()}
