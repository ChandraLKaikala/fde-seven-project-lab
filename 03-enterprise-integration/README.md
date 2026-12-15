# 03 · Enterprise integration
Based on [Python API Development](https://youtu.be/0sOvCWFmrtA), [original repository](https://github.com/Sanjeev-Thiyagarajan/fastapi-course). Implements users, login, JWT, authenticated CRUD posts, voting, relational database and owner authorization.
Run `pip install -r requirements.txt && uvicorn main:app --port 8001` in this directory. Open http://localhost:8001/docs; create users and authorize in Swagger using email/password. SQLite is default for local practice; course's PostgreSQL can be set via DATABASE_URL=postgresql+psycopg://... and a locally provisioned database. Set a unique JWT_SECRET before deploying; random key by default resets on restart. Versioned Alembic migrations are supported by v4; see below.

## v4 migrations
In standalone mode, run `alembic upgrade head` with your configured DATABASE_URL before starting the API; set SCHEMA_MANAGED=1 to prevent create_all. Compose executes migrations automatically. Initial migration preserves compatible pre-v4 tables and refuses incompatible columns; back up your own data first. Post listing supports limit (1–100), offset and title search, and aggregates votes with an indexed join.
