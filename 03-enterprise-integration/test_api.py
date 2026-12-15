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
if __name__=="__main__":unittest.main()
