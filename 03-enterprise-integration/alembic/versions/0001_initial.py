"""Initial versioned schema. Existing pre-v4 tables are preserved if compatible."""
from alembic import op
import sqlalchemy as sa
revision="0001_initial"
down_revision=None
branch_labels=None
depends_on=None
def upgrade():
    inspector=sa.inspect(op.get_bind())
    existing=set(inspector.get_table_names())
    expected={"users":{"id","email","password_hash"},"posts":{"id","title","content","owner_id"},"votes":{"user_id","post_id"}}
    # The prior release used create_all; don't drop or overwrite any existing data.
    for table,cols in expected.items():
        if table in existing and {c["name"] for c in inspector.get_columns(table)}!=cols:
            raise RuntimeError("Existing "+table+" schema differs; inspect before migration")
    if "users" not in existing:
        op.create_table("users",sa.Column("id",sa.Integer(),primary_key=True),sa.Column("email",sa.String(254),nullable=False,unique=True),sa.Column("password_hash",sa.String(200),nullable=False))
    if "posts" not in existing:
        op.create_table("posts",sa.Column("id",sa.Integer(),primary_key=True),sa.Column("title",sa.String(200),nullable=False),sa.Column("content",sa.Text(),nullable=False),sa.Column("owner_id",sa.Integer(),sa.ForeignKey("users.id"),nullable=False))
    if "votes" not in existing:
        op.create_table("votes",sa.Column("user_id",sa.Integer(),sa.ForeignKey("users.id"),primary_key=True),sa.Column("post_id",sa.Integer(),sa.ForeignKey("posts.id"),primary_key=True))
def downgrade():
    # Initial migration intentionally refuses destructive downgrade of existing records.
    raise RuntimeError("Initial schema cannot be downgraded without deleting data")
