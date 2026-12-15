import json,time,urllib.request
base="http://127.0.0.1:8080/api/rag/"
def call(path,body=None):
    req=urllib.request.Request(base+path,data=json.dumps(body).encode() if body else None,headers={"Authorization":"Bearer local-employee-demo","Content-Type":"application/json"})
    with urllib.request.urlopen(req,timeout=300) as r:return json.loads(r.read())
for i in range(30):
    try:
        if call("health")["status"]=="ok":break
    except Exception:time.sleep(2)
else:raise RuntimeError("RAG unavailable")
body={"question":"When must expense receipts be submitted?","mode":"semantic"}
first=call("ask",body);second=call("ask",body)
assert first["vector_backend"]=="pgvector",first
assert second["vector_backend"]=="pgvector" and second["index_cached"],second
assert all(not d["id"].startswith("finance") for d in second["sources"]),second
print("True local pgvector query, persistent index reuse and authorized scope verified")
