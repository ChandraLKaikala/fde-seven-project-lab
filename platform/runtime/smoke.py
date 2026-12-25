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
prior=call("discovery/activity")["count"]
r=call("discovery/requirements","POST",{"title":"Validate invoice totals","stakeholder":"Finance","acceptance":"Mismatch turns into exception","priority":"must","status":"proposed"})
assert call("discovery/activity")=={"count":prior+1}
assert any(x["id"]==r["id"] for x in call("discovery/workspace")["requirements"])
r=call("discovery/requirements/"+str(r["id"]),"PUT",{**r,"status":"verified"});assert r["status"]=="verified"
print("Discovery database workflow passed",flush=True)

invoice=f"INVOICE\nVendor: Tulip Office\nInvoice number: {uuid.uuid4()}\nDate: 2026-12-01\nCurrency: EUR\nNet: 100.00\nVAT: 21.00\nTotal: 120.00\nDescription: Office stationery"
prior=call("review/activity")["count"]
r=call("review/reviews","POST",{"text":invoice});assert r["errors"]
assert call("review/activity")=={"count":prior+1}
r=call("review/reviews/"+str(r["id"]),"PUT",{**r,"total":"121.00","reason":"Checked original document"});assert not r["errors"]
assert call("review/reviews/"+str(r["id"])+"/decision","POST",{"action":"approved","revision":r["revision"],"reason":"Verified all checks"})["status"]=="approved"
assert call("review/activity")=={"count":prior}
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

prior=call("eval/activity")["count"]
e=call("eval/run","POST",{"mode":"reference"});assert e["passed"]
assert call("eval/activity")=={"count":prior+1}
bad=call("eval/run","POST",{"mode":"regression"});assert not bad["passed"]
call("eval/feedback","POST",{"run_id":bad["id"],"case_id":1,"rating":"fail","reason":"Fabricated change"})
if os.getenv("RUN_REAL_MODEL")=="1":
    actual=call("eval/run","POST",{"mode":"llm"},timeout=300);assert len(actual["results"])==5
    print("Actual model evaluation scores (not target claims):",actual["averages"],flush=True)
print("Evaluation experiment, regression and feedback passed",flush=True)

prior=call("deployment/api/activity")["count"]
task=call("deployment/api/tasks","POST",{"title":"Actual MongoDB CI task"})
assert call("deployment/api/activity")=={"count":prior+1}
assert call("deployment/api/tasks/"+task["id"],"PATCH")["done"]
assert call("deployment/api/activity")=={"count":prior}
assert any(x["id"]==task["id"] and x["done"] for x in call("deployment/api/tasks"))
print("Go/MongoDB task persistence passed",flush=True)

risk=call("discovery/risks","POST",{"title":"Incorrect invoice values","owner":"Finance","likelihood":3,"impact":4,"mitigation":"Validate source totals","status":"open"})
assert call("discovery/risks/"+str(risk["id"]),"PUT",{**risk,"status":"mitigated"})["status"]=="mitigated"
finance={"Authorization":"Bearer local-finance-demo"}
doc=call("rag/documents","POST",{"title":"Quasar project approval","role":"finance","text":"Quasar expense approvals require account 9911.","links":["finance-02"]},finance)
assert doc["id"] not in {x["id"] for x in call("rag/documents",headers=employee)}
graph=call("rag/ask","POST",{"question":"Quasar approvals","mode":"graph"},finance)
assert graph["graph"] and "9911" in graph["answer"]
corrected=call("rag/ask","POST",{"question":"reimbursement","mode":"corrective"},employee)
assert "30 days" in corrected["answer"] and len(corrected["steps"])>=3
key={"X-Workspace-Key":"local-agent-demo"}
chat=call("agents/chat","POST",{"message":"calculate 25 * 4"},key)
assert "100" in chat["messages"][-1]["content"] and chat["active_tool"]=="calculator"
chat=call("agents/chat","POST",{"message":"2+3","thread_id":chat["thread_id"]},key)
assert len(chat["messages"])==4 and "5" in chat["messages"][-1]["content"]
if os.getenv("RUN_REAL_MODEL")=="1":
    writing=call("agents/writer","POST",{"topic":"Local AI","notes":"Local models avoid API fees. Hardware affects speed. Human review is required."},key,timeout=300)
    assert writing["stages"]==["outline","draft","review","revise"] and writing["final"]
    print("Real LangGraph model writer completed",flush=True)
print("Extended risk, graph retrieval, corrective retrieval, and chat workflows passed",flush=True)
# Verify Go byte-range streaming with an original FFmpeg-generated WebM clip.
import base64
from pathlib import Path
boundary="fde-test-boundary"
video=base64.b64decode((Path(__file__).resolve().parents[2]/"tests/fixtures/generated-preview.webm.b64").read_text())
body=(f"--{boundary}\r\nContent-Disposition: form-data; name=\"title\"\r\n\r\nCI media fixture\r\n--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"fixture.webm\"\r\nContent-Type: video/webm\r\n\r\n").encode()+video+f"\r\n--{boundary}--\r\n".encode()
req=urllib.request.Request(BASE+"deployment/api/media",data=body,headers={"Content-Type":"multipart/form-data; boundary="+boundary},method="POST")
with urllib.request.urlopen(req,timeout=30) as response:media=json.loads(response.read())
assert any(x["id"]==media["id"] for x in call("deployment/api/media"))
req=urllib.request.Request(BASE+"deployment/api/media/"+media["id"]+"/stream",headers={"Range":"bytes=0-11"})
with urllib.request.urlopen(req,timeout=30) as response:
    assert response.status==206 and response.read()==video[:12]
print("Go media metadata persistence and HTTP Range transport passed",flush=True)
