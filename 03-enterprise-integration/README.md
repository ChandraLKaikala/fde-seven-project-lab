# 03 · Enterprise integration
Based on [Python API Development](https://youtu.be/0sOvCWFmrtA), [original repository](https://github.com/Sanjeev-Thiyagarajan/fastapi-course). Implements users, login, JWT, authenticated CRUD posts, voting, relational database and owner authorization.
Run `pip install -r requirements.txt && uvicorn main:app --port 8001` in this directory. Open http://localhost:8001/docs; create users and authorize in Swagger using email/password. SQLite is default for local practice; course's PostgreSQL can be set via DATABASE_URL=postgresql+psycopg://... and a locally provisioned database. Set a unique JWT_SECRET before deploying; random key by default resets on restart. Versioned Alembic migrations are supported by v4; see below.

## v4 migrations
In standalone mode, run `alembic upgrade head` with your configured DATABASE_URL before starting the API; set SCHEMA_MANAGED=1 to prevent create_all. Compose executes migrations automatically. Initial migration preserves compatible pre-v4 tables and refuses incompatible columns; back up your own data first. Post listing supports limit (1–100), offset and title search, and aggregates votes with an indexed join.

## Search and input limits

The authenticated `GET /posts` endpoint searches for a case-insensitive literal substring of the title, using the database's case handling. For example, `?search=50%25` matches titles containing `50%`. Percent signs and underscores in the input are ordinary text. Results are ordered by ascending ID before pagination. Search accepts up to 100 characters, limit ranges from 1 to 100, and offset ranges from 0 to 1,000,000.

Titles and content are trimmed, must be nonblank and cannot contain null bytes. Titles accept up to 200 characters and content up to 10,000. Post IDs must be positive signed 32-bit integers. To exercise registration, voting, authorization and literal searches locally, run `python -m unittest -v test_api` in this directory.
