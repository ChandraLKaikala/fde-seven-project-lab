"""Indexes for owner lookups and aggregation by post."""
from alembic import op
revision="0002_query_indexes"
down_revision="0001_initial"
branch_labels=None
depends_on=None
def upgrade():
    op.create_index("ix_posts_owner_id","posts",["owner_id"])
    op.create_index("ix_votes_post_id","votes",["post_id"])
def downgrade():
    op.drop_index("ix_votes_post_id",table_name="votes")
    op.drop_index("ix_posts_owner_id",table_name="posts")
