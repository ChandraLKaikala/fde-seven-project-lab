"""LangGraph assistant with structured tools, thread-scoped memory and approval."""
import os, json, argparse, sqlite3
from typing import TypedDict, Literal
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.types import interrupt, Command
from langchain_ollama import ChatOllama
from pydantic import BaseModel, Field

DESTINATIONS={"amsterdam":{"activities":["Canal walk","Museum district","Vondelpark"],"daily_eur":85},"lisbon":{"activities":["Alfama walk","Belém visit","Riverfront"],"daily_eur":65},"berlin":{"activities":["Museum Island","Tiergarten","East Side Gallery"],"daily_eur":75}}
class Route(BaseModel):
    destination:Literal["amsterdam","lisbon","berlin","unknown"]
    days:int=Field(ge=1,le=7)
class State(TypedDict,total=False):
    request:str
    route:dict
    itinerary:dict
    result:str
def classify(s):
    llm=ChatOllama(model=os.getenv("OLLAMA_MODEL","qwen2.5:3b"),temperature=0,base_url=os.getenv("OLLAMA_URL","http://127.0.0.1:11434")).with_structured_output(Route)
    route=llm.invoke("Extract destination and days only. Choose unknown for unsupported cities. Default days 1. Request: "+s["request"][:1500])
    return {"route":route.model_dump()}
def plan(s):
    r=s["route"]; d=DESTINATIONS.get(r["destination"])
    if not d:return {"itinerary":{"error":"Only Amsterdam, Lisbon and Berlin are supported in this sample."}}
    return {"itinerary":{"destination":r["destination"],"days":[{"day":i+1,"activity":d["activities"][i%len(d["activities"])]} for i in range(r["days"])],"estimated_local_demo_eur":r["days"]*d["daily_eur"],"note":"Fictional daily planning estimate; excludes transport and hotels. No actual booking."}}
def approve(s):
    if "error" in s["itinerary"]:return {"result":"Request unsupported"}
    decision=interrupt({"review":s["itinerary"],"prompt":"Approve this simulated itinerary?"})
    return {"result":"Approved simulation; no bookings made" if decision is True else "Rejected"}
def graph(checkpointer):
    g=StateGraph(State)
    g.add_node("classify",classify);g.add_node("plan",plan);g.add_node("approval",approve)
    g.add_edge(START,"classify");g.add_edge("classify","plan");g.add_edge("plan","approval");g.add_edge("approval",END)
    return g.compile(checkpointer=checkpointer)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--thread",required=True);p.add_argument("--request");p.add_argument("--decision",choices=["yes","no"]);a=p.parse_args()
    if (a.request is None)==(a.decision is None):p.error("Specify one of --request or --decision")
    with SqliteSaver.from_conn_string("agent-memory.sqlite") as cp:
        workflow=graph(cp);config={"configurable":{"thread_id":a.thread}}
        out=workflow.invoke({"request":a.request},config) if a.request else workflow.invoke(Command(resume=a.decision=="yes"),config)
        print(json.dumps({k:v for k,v in out.items() if k!="__interrupt__"},indent=2))
        if "__interrupt__" in out:print("Pending human decision. Resume same thread with --decision yes or no.")
