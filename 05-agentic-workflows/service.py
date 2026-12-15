"""Actual LangGraph workflow with persistent checkpoint and explicit resume."""
import os, secrets, sqlite3, json
from fastapi import FastAPI, HTTPException, Header
from pydantic import BaseModel, Field
from typing import Literal, Annotated
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.types import Command
from agent import graph
app=FastAPI(title="TripMate Agent")
DB=os.getenv("AGENT_DB","agent-memory.sqlite")
class Start(BaseModel):
    request:str=Field(min_length=3,max_length=1500)
class Decision(BaseModel):
    approve:bool
def key(header):
    if not header or not secrets.compare_digest(header,os.getenv("AGENT_KEY","local-agent-demo")):raise HTTPException(401,"Invalid agent workspace key")
def view(out):
    return {"route":out.get("route"),"itinerary":out.get("itinerary"),"result":out.get("result"),"pending":bool(out.get("__interrupt__"))}
@app.get("/health")
def health():return {"status":"ok"}
@app.post("/threads",status_code=201)
def start(v:Start,x_workspace_key:Annotated[str|None,Header()]=None):
    key(x_workspace_key);id=secrets.token_urlsafe(18)
    try:
        with SqliteSaver.from_conn_string(DB) as cp:out=graph(cp).invoke({"request":v.request},{"configurable":{"thread_id":id}})
    except Exception:raise HTTPException(503,"Local model unavailable or route could not be extracted")
    return {"thread_id":id,**view(out)}
@app.get("/threads/{id}")
def get(id:str,x_workspace_key:Annotated[str|None,Header()]=None):
    key(x_workspace_key)
    with SqliteSaver.from_conn_string(DB) as cp:
        state=graph(cp).get_state({"configurable":{"thread_id":id}})
        if not state.values:raise HTTPException(404,"Thread not found")
        return {"thread_id":id,**view(state.values),"pending":bool(state.next)}
@app.post("/threads/{id}/decision")
def decision(id:str,v:Decision,x_workspace_key:Annotated[str|None,Header()]=None):
    key(x_workspace_key)
    with SqliteSaver.from_conn_string(DB) as cp:
        workflow=graph(cp);conf={"configurable":{"thread_id":id}};state=workflow.get_state(conf)
        if not state.values:raise HTTPException(404,"Thread not found")
        if not state.next:raise HTTPException(409,"No pending approval")
        out=workflow.invoke(Command(resume=v.approve),conf)
    return {"thread_id":id,**view(out)}
