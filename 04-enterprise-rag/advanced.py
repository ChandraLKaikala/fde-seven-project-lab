"""Original course-inspired graph retrieval and LangGraph corrective retrieval."""
import re
from typing import TypedDict
from langgraph.graph import StateGraph, START, END
from corpus import related
from rag import permitted, query, words

# Bounded synonym expansion is transparent; no unverified model rewriting.
ALIASES={"reimburse":"expense receipt","reimbursement":"expense receipt","vacation":"annual leave","phishing":"suspicious email","bookkeeping":"GL account","bill":"invoice"}
def rewrite(question):
    terms=words(question)
    expansions=[v for k,v in ALIASES.items() if k in terms]
    return question+" "+" ".join(expansions) if expansions else question

class State(TypedDict,total=False):
    question:str
    role:str
    result:dict
    steps:list
def first(s):
    return {"result":query(s["question"],s["role"],"keyword"),"steps":["retrieve authorized evidence","grade lexical relevance"]}
def route(s):
    return "retry" if s["result"]["answer_mode"]=="no matching evidence" else "finish"
def retry(s):
    q=rewrite(s["question"])
    result=query(q,s["role"],"keyword")
    return {"result":result,"steps":s["steps"]+["expand query with known synonyms","retrieve again"],"rewritten_question":q}
def finish(s):
    return {"steps":s["steps"]+["return cited evidence or abstain"]}
def corrective(question,role):
    g=StateGraph(State)
    g.add_node("retrieve",first);g.add_node("retry",retry);g.add_node("finish",finish)
    g.add_edge(START,"retrieve");g.add_conditional_edges("retrieve",route,{"retry":"retry","finish":"finish"});g.add_edge("retry","finish");g.add_edge("finish",END)
    out=g.compile().invoke({"question":question,"role":role})
    return {**out["result"],"steps":out["steps"],"retrieval_strategy":"LangGraph corrective retrieval"}

def graph_query(question,role):
    result=query(question,role,"keyword")
    docs=permitted(role);seeds=[s["id"] for s in result["sources"]]
    edges=related(docs,seeds)
    byid={d["id"]:d for d in docs};seen=set(seeds)
    for edge in edges:
        d=byid[edge["to"]]
        if d["id"] not in seen:
            result["sources"].append({"id":d["id"],"title":d["title"],"excerpt":d["text"][:800]});seen.add(d["id"])
    result["graph"]=edges
    result["steps"]=["retrieve matching evidence","expand authorized links up to two hops","return exact evidence and linked context"]
    result["retrieval_strategy"]="Explicit document relationship graph"
    return result
