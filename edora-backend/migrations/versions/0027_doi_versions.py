"""Explicit scholarly versions, metadata corrections and durable DOI email delivery."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB
revision="0027"
down_revision="0026"
branch_labels=None
depends_on=None

def upgrade():
    op.add_column("journal_articles",sa.Column("article_version",sa.Integer,nullable=False,server_default="1"))
    op.add_column("journal_articles",sa.Column("source_article_id",sa.Integer,nullable=True))
    op.create_index("uq_article_next_version","journal_articles",["source_article_id"],unique=True)
    op.add_column("article_doi_requests",sa.Column("operation",sa.String(30),nullable=False,server_default="registration"))
    op.add_column("article_doi_requests",sa.Column("correction_payload",sa.JSON().with_variant(JSONB,"postgresql"),nullable=False,server_default="{}"))
    op.add_column("article_doi_requests",sa.Column("parent_request_id",sa.Integer,nullable=True))
    op.create_table("doi_email_outbox",sa.Column("id",sa.Integer,primary_key=True),sa.Column("recipient",sa.String(254),nullable=False),sa.Column("subject",sa.String(300),nullable=False),sa.Column("body",sa.Text,nullable=False),sa.Column("attempts",sa.Integer,nullable=False),sa.Column("next_attempt_at",sa.DateTime(timezone=True),nullable=False),sa.Column("sent_at",sa.DateTime(timezone=True),nullable=True))

def downgrade():
    op.drop_table("doi_email_outbox")
    for column in ["operation","correction_payload","parent_request_id"]: op.drop_column("article_doi_requests",column)
    op.drop_index("uq_article_next_version",table_name="journal_articles")
    for column in ["article_version","source_article_id"]: op.drop_column("journal_articles",column)
