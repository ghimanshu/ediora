"""Reviewer profiles and assignments."""
from alembic import op
import sqlalchemy as sa
revision = "0039"
down_revision = "0038"
branch_labels = None
depends_on = None

def upgrade():
    op.create_table("reviewer_profiles", sa.Column("reviewer_id", sa.Integer(), sa.ForeignKey("editors.id", ondelete="CASCADE"), primary_key=True), sa.Column("expertise", sa.JSON(), nullable=False))
    op.create_table("reviewer_assignments", sa.Column("id", sa.Integer(), primary_key=True), sa.Column("article_id", sa.Integer(), sa.ForeignKey("journal_articles.id", ondelete="CASCADE"), nullable=False), sa.Column("reviewer_id", sa.Integer(), sa.ForeignKey("editors.id", ondelete="CASCADE"), nullable=False), sa.Column("comments", sa.Text(), nullable=False, server_default=""), sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True), sa.Column("created_at", sa.DateTime(timezone=True), nullable=False), sa.UniqueConstraint("article_id", "reviewer_id", name="uq_reviewer_article"))
    op.create_index("ix_reviewer_assignments_article_id", "reviewer_assignments", ["article_id"])
    op.create_index("ix_reviewer_assignments_reviewer_id", "reviewer_assignments", ["reviewer_id"])

def downgrade():
    op.drop_table("reviewer_assignments")
    op.drop_table("reviewer_profiles")
