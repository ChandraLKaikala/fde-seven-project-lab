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

# Course-aligned additional applications; separate chat checkpoints from travel threads.
from langchain_core.messages import HumanMessage
from course_apps import chat_graph,writer_graph
class ChatInput(BaseModel):
    message:str=Field(min_length=1,max_length=2000)
    thread_id:str|None=Field(default=None,max_length=80,pattern=r"^[a-zA-Z0-9_-]+$")
class WriterInput(BaseModel):
    topic:str=Field(min_length=3,max_length=150)
    notes:str=Field(min_length=10,max_length=4000)
def chat_view(state,thread_id):
    return {"thread_id":thread_id,"messages":[{"role":"user" if m.type=="human" else "assistant","content":str(m.content)} for m in state.get("messages",[])],"active_tool":state.get("active_tool"),"execution":"LangGraph / Ollama or calculator"}
@app.post("/chat")
def chat(v:ChatInput,x_workspace_key:Annotated[str|None,Header()]=None):
    key(x_workspace_key);tid=v.thread_id or secrets.token_urlsafe(18);conf={"configurable":{"thread_id":"chat-"+tid}}
    try:
        with SqliteSaver.from_conn_string(DB) as cp:
            workflow=chat_graph(cp)
            state=workflow.get_state(conf)
            if len(state.values.get("messages",[]))>=40:raise HTTPException(409,"Chat limit reached; start a new thread")
            out=workflow.invoke({"messages":[HumanMessage(content=v.message)]},conf)
        return chat_view(out,tid)
    except HTTPException:raise
    except Exception:raise HTTPException(503,"Local chat model unavailable. Calculator works without Ollama.")
@app.get("/chat/{tid}")
def chat_history(tid:str,x_workspace_key:Annotated[str|None,Header()]=None):
    key(x_workspace_key)
    with SqliteSaver.from_conn_string(DB) as cp:
        state=chat_graph(cp).get_state({"configurable":{"thread_id":"chat-"+tid}})
    if not state.values:raise HTTPException(404,"Chat thread not found")
    return chat_view(state.values,tid)
@app.post("/writer")
def writer(v:WriterInput,x_workspace_key:Annotated[str|None,Header()]=None):
    key(x_workspace_key)
    try:
        out=writer_graph().invoke(v.model_dump())
        return {**out,"execution":"LangGraph / Ollama","notice":"Model draft, review accuracy against notes before publication."}
    except Exception:raise HTTPException(503,"Local writer model unavailable. Start Ollama and pull a model.")
