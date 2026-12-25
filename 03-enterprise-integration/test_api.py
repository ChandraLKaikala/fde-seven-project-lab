import os,tempfile,unittest
from pathlib import Path
tmp=tempfile.TemporaryDirectory()
os.environ["DATABASE_URL"]="sqlite:///"+str(Path(tmp.name)/"posts.db")
from fastapi.testclient import TestClient
from main import app
class ApiTest(unittest.TestCase):
    def test_auth_crud_vote(self):
        with TestClient(app) as client:
            self.assertEqual(client.get("/posts").status_code,401)
            def account(email):
                password="example-pass-1234"
                self.assertEqual(client.post("/users",json={"email":email,"password":password}).status_code,201)
                token=client.post("/login",data={"username":email,"password":password}).json()["access_token"]
                return {"Authorization":"Bearer "+token}
            owner=account("owner@example.test");other=account("other@example.test")
            p=client.post("/posts",headers=owner,json={"title":"First","content":"Content"});self.assertEqual(p.status_code,201)
            pk=p.json()["id"]
            self.assertEqual(client.put(f"/posts/{pk}",headers=other,json={"title":"Other","content":"Content"}).status_code,403)
            for _ in range(2):self.assertEqual(client.put(f"/posts/{pk}/vote",headers=other).json()["votes"],1)
            self.assertEqual(client.delete(f"/posts/{pk}/vote",headers=other).json()["votes"],0)
            self.assertEqual(client.delete(f"/posts/{pk}",headers=other).status_code,403)
            self.assertEqual(client.delete(f"/posts/{pk}",headers=owner).status_code,200)
            self.assertEqual(client.get(f"/posts/{pk}",headers=owner).status_code,404)

    def test_search_literals_vote_counts_and_bounds(self):
        with TestClient(app) as client:
            email, password = "search@example.test", "example-pass-1234"
            self.assertEqual(client.post("/users",json=dict(email=email,password=password)).status_code,201)
            token = client.post("/login",data=dict(username=email,password=password)).json()["access_token"]
            headers = {"Authorization":"Bearer "+token}
            for title in ("A_B", "A%B", "a/b", r"a\b", "AXB"):
                result = client.post("/posts",headers=headers,json=dict(title=title,content="Test"))
                self.assertEqual(result.status_code,201)
                if title=="A%B":
                    client.put(f"/posts/{result.json()['id']}/vote",headers=headers)
            def posts(**params):
                return client.get("/posts",headers=headers,params=params)
            for symbol,title in [("_","A_B"),("%","A%B"),("/","a/b"),("\\",r"a\b")]:
                rows = posts(search=symbol).json()
                self.assertEqual([p["title"] for p in rows],[title])
                self.assertEqual(rows[0]["votes"],int(symbol=="%"))
            self.assertEqual(posts(search="a",offset=1,limit=1).json()[0]["title"],"A%B")
            for params in (dict(offset=1000001),dict(limit=101),dict(search="x"*101),dict(search="\x00")):
                self.assertEqual(posts(**params).status_code,422)
            for invalid in (" ", "null\x00byte", "x"*201):
                result=client.post("/posts",headers=headers,json=dict(title=invalid,content="ok"))
                self.assertEqual(result.status_code,422)
            self.assertEqual(client.get("/posts/2147483648",headers=headers).status_code,422)
            self.assertEqual(client.post("/login",data=dict(username=email,password="a"*129)).status_code,401)
            self.assertEqual(len(posts().json()),5)

if __name__=="__main__":unittest.main()
