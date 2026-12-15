"""Real end-to-end HTTP acceptance test over the running Compose gateway."""
import json, urllib.request, urllib.parse, time, os, uuid
BASE=os.getenv("PORTAL_URL","http://127.0.0.1:8080/api/")
def call(path,method="GET",data=None,headers=None,timeout=200):
    h=dict(headers or {})
    if data is not None:
        if isinstance(data,bytes):h["Content-Type"]="application/x-www-form-urlencoded"
        else:data=json.dumps(data).encode();h["Content-Type"]="application/json"
    req=urllib.request.Request(BASE+path,data=data,headers=h,method=method)
    with urllib.request.urlopen(req,timeout=timeout) as r:return json.loads(r.read())
for service in ("discovery","review","integration","rag","agents","eval","deployment"):
    for _ in range(30):
        try:
            assert call(service+"/health")["status"]=="ok";break
        except Exception:time.sleep(2)
    else:raise RuntimeError(service+" unavailable")
print("All seven service health checks passed",flush=True)
r=call("discovery/requirements","POST",{"title":"Validate invoice totals","stakeholder":"Finance","acceptance":"Mismatch turns into exception","priority":"must","status":"proposed"})
assert any(x["id"]==r["id"] for x in call("discovery/workspace")["requirements"])
r=call("discovery/requirements/"+str(r["id"]),"PUT",{**r,"status":"verified"});assert r["status"]=="verified"
print("Discovery database workflow passed",flush=True)

invoice=f"INVOICE\nVendor: Tulip Office\nInvoice number: {uuid.uuid4()}\nDate: 2026-12-01\nCurrency: EUR\nNet: 100.00\nVAT: 21.00\nTotal: 120.00\nDescription: Office stationery"
r=call("review/reviews","POST",{"text":invoice});assert r["errors"]
r=call("review/reviews/"+str(r["id"]),"PUT",{**r,"total":"121.00","reason":"Checked original document"});assert not r["errors"]
assert call("review/reviews/"+str(r["id"])+"/decision","POST",{"action":"approved","reason":"Verified all checks"})["status"]=="approved"
assert len(call("review/reviews/"+str(r["id"])+"/history"))==2
print("Document correction, approval and audit passed",flush=True)

email=f"fde-{uuid.uuid4().hex}@example.test";pw="test-password-12345"
call("integration/users","POST",{"email":email,"password":pw})
t=call("integration/login","POST",urllib.parse.urlencode({"username":email,"password":pw}).encode())["access_token"];auth={"Authorization":"Bearer "+t}
p=call("integration/posts","POST",{"title":"CI integration check","content":"test"},auth)
assert call("integration/posts/"+str(p["id"])+"/vote","PUT",headers=auth)["votes"]==1
assert call("integration/posts/"+str(p["id"]),"PUT",{"title":"Edited","content":"verified"},auth)["title"]=="Edited"
assert call("integration/me",headers=auth)["email"]==email
print("PostgreSQL API auth, CRUD and voting passed",flush=True)

employee={"Authorization":"Bearer local-employee-demo"}
assert all(d["role"]=="all" for d in call("rag/documents",headers=employee))
if os.getenv("RUN_REAL_MODEL")=="1":
    a=call("rag/ask","POST",{"question":"When must employees submit expense receipts?"},employee,timeout=300)
    assert a["sources"] and all(not d["id"].startswith("finance") for d in a["sources"])
    print("Real Ollama embeddings + RAG generation completed:",a["answer"][:200],flush=True)
    key={"X-Workspace-Key":"local-agent-demo"}
    t=call("agents/threads","POST",{"request":"Plan 3 days in Lisbon"},key,timeout=300)
    assert t["pending"] and t["itinerary"]["destination"]=="lisbon" and len(t["itinerary"]["days"])==3,t
    assert call("agents/threads/"+t["thread_id"],headers=key)["pending"]
    assert "Approved" in call("agents/threads/"+t["thread_id"]+"/decision","POST",{"approve":True},key)["result"]
    print("Real model-routed LangGraph plan, checkpoint and resume passed",flush=True)

e=call("eval/run","POST",{"mode":"reference"});assert e["passed"]
bad=call("eval/run","POST",{"mode":"regression"});assert not bad["passed"]
call("eval/feedback","POST",{"run_id":bad["id"],"case_id":1,"rating":"fail","reason":"Fabricated change"})
if os.getenv("RUN_REAL_MODEL")=="1":
    actual=call("eval/run","POST",{"mode":"llm"},timeout=300);assert len(actual["results"])==5
    print("Actual model evaluation scores (not target claims):",actual["averages"],flush=True)
print("Evaluation experiment, regression and feedback passed",flush=True)

task=call("deployment/api/tasks","POST",{"title":"Actual MongoDB CI task"})
assert call("deployment/api/tasks/"+task["id"],"PATCH")["done"]
assert any(x["id"]==task["id"] and x["done"] for x in call("deployment/api/tasks"))
print("Go/MongoDB task persistence passed",flush=True)
