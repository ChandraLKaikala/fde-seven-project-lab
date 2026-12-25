"""Authenticated social-post API following the course's domain."""
import os, hashlib, secrets, hmac
from datetime import datetime, timedelta, timezone
from typing import Annotated
from fastapi import FastAPI, Depends, HTTPException, Query, Path
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from pydantic import BaseModel, Field, ConfigDict, field_validator
from sqlalchemy import create_engine, String, Integer, Text, ForeignKey, UniqueConstraint, select, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker, Session
import jwt

DB_URL=os.getenv("DATABASE_URL","sqlite:///./posts.db")
SECRET=os.getenv("JWT_SECRET") or secrets.token_urlsafe(48)
engine=create_engine(DB_URL,connect_args={"check_same_thread":False} if DB_URL.startswith("sqlite") else {},pool_pre_ping=True)
SessionLocal=sessionmaker(bind=engine)
class Base(DeclarativeBase): pass
class User(Base):
    __tablename__="users"
    id:Mapped[int]=mapped_column(primary_key=True)
    email:Mapped[str]=mapped_column(String(254),unique=True)
    password_hash:Mapped[str]=mapped_column(String(200))
class Post(Base):
    __tablename__="posts"
    id:Mapped[int]=mapped_column(primary_key=True)
    title:Mapped[str]=mapped_column(String(200))
    content:Mapped[str]=mapped_column(Text)
    owner_id:Mapped[int]=mapped_column(ForeignKey("users.id"))
class Vote(Base):
    __tablename__="votes"
    user_id:Mapped[int]=mapped_column(ForeignKey("users.id"),primary_key=True)
    post_id:Mapped[int]=mapped_column(ForeignKey("posts.id"),primary_key=True)
if os.getenv("SCHEMA_MANAGED")!="1":Base.metadata.create_all(engine)
app=FastAPI(title="Enterprise Integration · Posts API")
def get_db():
    with SessionLocal() as db: yield db
Db=Annotated[Session,Depends(get_db)]
oauth=OAuth2PasswordBearer(tokenUrl="login")
def hash_password(password,salt=None):
    salt=salt or secrets.token_hex(16)
    return salt+":"+hashlib.scrypt(password.encode(),salt=bytes.fromhex(salt),n=16384,r=8,p=1).hex()
def current_user(db:Db,token:Annotated[str,Depends(oauth)]):
    if len(token)>4096: raise HTTPException(401,"Invalid credentials")
    try:
        data=jwt.decode(token,SECRET,algorithms=["HS256"],options={"require":["exp","sub"]})
        user=db.get(User,int(data["sub"]))
        if user: return user
    except (jwt.PyJWTError,ValueError,KeyError): pass
    raise HTTPException(401,"Invalid credentials",headers={"WWW-Authenticate":"Bearer"})
Auth=Annotated[User,Depends(current_user)]
class Signup(BaseModel):
    email:str=Field(min_length=5,max_length=254,pattern=r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
    password:str=Field(min_length=12,max_length=128)
    @field_validator("email")
    @classmethod
    def normalized_email(cls, value):
        email = value.lower()
        if len(email) > 254 or "\x00" in email:
            raise ValueError("Invalid email")
        return email

PostID = Annotated[int, Path(ge=1, le=2147483647)]
class PostInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    title:str=Field(min_length=1,max_length=200)
    content:str=Field(min_length=1,max_length=10000)
    @field_validator("title", "content")
    @classmethod
    def no_null_bytes(cls, value):
        if "\x00" in value:
            raise ValueError("Null bytes are not supported")
        return value

def post_dict(p,db):
    return {"id":p.id,"title":p.title,"content":p.content,"owner_id":p.owner_id,"votes":db.scalar(select(func.count()).select_from(Vote).where(Vote.post_id==p.id))}
@app.post("/users",status_code=201)
def signup(data:Signup,db:Db):
    from sqlalchemy.exc import IntegrityError
    u=User(email=data.email.lower(),password_hash=hash_password(data.password));db.add(u)
    try: db.commit()
    except IntegrityError: db.rollback();raise HTTPException(409,"Email already registered")
    return {"id":u.id,"email":u.email}
@app.post("/login")
def login(form:Annotated[OAuth2PasswordRequestForm,Depends()],db:Db):
    if len(form.username)>254 or "\x00" in form.username or len(form.password)>128:
        raise HTTPException(401,"Invalid credentials")
    u=db.scalar(select(User).where(User.email==form.username.lower()))
    if not u or not hmac.compare_digest(u.password_hash,hash_password(form.password,u.password_hash.split(":")[0])): raise HTTPException(401,"Invalid credentials")
    return {"access_token":jwt.encode({"sub":str(u.id),"exp":datetime.now(timezone.utc)+timedelta(hours=1)},SECRET,algorithm="HS256"),"token_type":"bearer"}
@app.get("/posts")
def list_posts(db:Db,user:Auth,limit:Annotated[int,Query(ge=1,le=100)]=100,offset:Annotated[int,Query(ge=0,le=1000000)]=0,search:Annotated[str,Query(max_length=100)]=""):
    stmt=select(Post,func.count(Vote.user_id)).outerjoin(Vote,Vote.post_id==Post.id)
    if "\x00" in search:
        raise HTTPException(422, "Invalid search text")
    if search:
        stmt = stmt.where(Post.title.icontains(search, autoescape=True))
    stmt=stmt.group_by(Post.id).order_by(Post.id).offset(offset).limit(limit)
    return [{"id":p.id,"title":p.title,"content":p.content,"owner_id":p.owner_id,"votes":count} for p,count in db.execute(stmt)]
@app.post("/posts",status_code=201)
def create(data:PostInput,db:Db,user:Auth):
    p=Post(**data.model_dump(),owner_id=user.id);db.add(p);db.commit();return post_dict(p,db)
def find(db,id):
    p=db.get(Post,id)
    if not p: raise HTTPException(404,"Post not found")
    return p
@app.get("/posts/{id}")
def read(id:PostID,db:Db,user:Auth): return post_dict(find(db,id),db)
@app.put("/posts/{id}")
def update(id:PostID,data:PostInput,db:Db,user:Auth):
    p=find(db,id)
    if p.owner_id!=user.id: raise HTTPException(403,"Not owner")
    p.title=data.title;p.content=data.content;db.commit();return post_dict(p,db)
@app.delete("/posts/{id}")
def delete(id:PostID,db:Db,user:Auth):
    p=find(db,id)
    if p.owner_id!=user.id: raise HTTPException(403,"Not owner")
    for v in db.scalars(select(Vote).where(Vote.post_id==id)): db.delete(v)
    db.flush();db.delete(p);db.commit();return {"deleted":id}
@app.put("/posts/{id}/vote")
def vote(id:PostID,db:Db,user:Auth):
    from sqlalchemy.exc import IntegrityError
    p=find(db,id)
    if not db.get(Vote,(user.id,id)):
        db.add(Vote(user_id=user.id,post_id=id))
        try:db.commit()
        except IntegrityError:db.rollback()
    return post_dict(p,db)
@app.delete("/posts/{id}/vote")
def unvote(id:PostID,db:Db,user:Auth):
    p=find(db,id);v=db.get(Vote,(user.id,id))
    if v: db.delete(v);db.commit()
    return post_dict(p,db)

@app.get("/health")
def health():return {"status":"ok"}
@app.get("/me")
def me(user:Auth):return {"id":user.id,"email":user.email}
