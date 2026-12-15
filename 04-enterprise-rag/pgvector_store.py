"""Optional local pgvector exact cosine search. Version and role isolate vector rows."""
import os, json, hashlib
import psycopg
from langchain_ollama import OllamaEmbeddings
from langchain_core.documents import Document

class VectorStore:
    def __init__(self,url,scope,embeddings):
        self.url=url;self.scope=scope;self.embeddings=embeddings
    def similarity_search(self,question,k=4):
        vector=json.dumps(self.embeddings.embed_query(question))
        with psycopg.connect(self.url) as db:
            rows=db.execute("SELECT content, metadata FROM rag_vectors WHERE scope=%s ORDER BY embedding <=> %s::vector LIMIT %s",(self.scope,vector,k)).fetchall()
        return [Document(page_content=content,metadata=metadata) for content,metadata in rows]
def store_for(role,chunks,model,url,version):
    dburl=os.environ["RAG_VECTOR_URL"]
    scope=role+":"+hashlib.sha256((model+url+version).encode()).hexdigest()
    embeddings=OllamaEmbeddings(model=model,base_url=url)
    with psycopg.connect(dburl) as db:
        db.execute("CREATE EXTENSION IF NOT EXISTS vector")
        db.execute("CREATE TABLE IF NOT EXISTS rag_vectors(scope TEXT, chunk TEXT, content TEXT NOT NULL, metadata JSONB NOT NULL, embedding vector NOT NULL, PRIMARY KEY(scope,chunk))")
        # Lock scope while a worker populates a new version.
        db.execute("SELECT pg_advisory_xact_lock(hashtext(%s))",(scope,))
        cached=db.execute("SELECT count(*) FROM rag_vectors WHERE scope=%s",(scope,)).fetchone()[0]==len(chunks)
        if not cached:
            vectors=embeddings.embed_documents([d.page_content for d in chunks])
            for d,v in zip(chunks,vectors,strict=True):
                db.execute("INSERT INTO rag_vectors VALUES(%s,%s,%s,%s::jsonb,%s::vector) ON CONFLICT DO NOTHING",(scope,d.metadata["chunk"],d.page_content,json.dumps(d.metadata),json.dumps(v)))
    return VectorStore(dburl,scope,embeddings),cached
