"""Zenodo article metadata and durable DOI request queue."""
from alembic import op
import sqlalchemy as sa
revision="0025"
down_revision="0024"
branch_labels=None
depends_on=None

def upgrade():
    op.add_column("journal_articles",sa.Column("doi_metadata",sa.JSON,nullable=False,server_default="{}"))
    op.add_column("journal_articles",sa.Column("doi",sa.String(255),nullable=True))
    op.create_index("uq_article_doi","journal_articles",["doi"],unique=True)
    op.add_column("journal_articles",sa.Column("doi_record_url",sa.String(500),nullable=False,server_default=""))
    op.create_table("article_doi_requests",
        sa.Column("id",sa.Integer,primary_key=True),sa.Column("article_id",sa.Integer,sa.ForeignKey("journal_articles.id"),nullable=False),
        sa.Column("requested_by",sa.Integer,sa.ForeignKey("editors.id"),nullable=False),sa.Column("environment",sa.String(20),nullable=False),
        sa.Column("status",sa.String(30),nullable=False),sa.Column("metadata_snapshot",sa.JSON,nullable=False),sa.Column("pdf_snapshot",sa.LargeBinary,nullable=False),
        sa.Column("pdf_sha256",sa.String(64),nullable=False),sa.Column("tracking_key",sa.String(64),nullable=False,unique=True),
        sa.Column("deposition_id",sa.Integer,nullable=True),sa.Column("bucket_url",sa.String(500),nullable=False),sa.Column("doi",sa.String(255),nullable=False),sa.Column("record_url",sa.String(500),nullable=False),
        sa.Column("last_http_status",sa.Integer,nullable=True),sa.Column("error_code",sa.String(80),nullable=False),sa.Column("error_message",sa.String(1000),nullable=False),sa.Column("attempts",sa.Integer,nullable=False),
        sa.Column("next_check_at",sa.DateTime(timezone=True),nullable=True),sa.Column("last_checked_at",sa.DateTime(timezone=True),nullable=True),sa.Column("lease_until",sa.DateTime(timezone=True),nullable=True),sa.Column("lease_token",sa.String(64),nullable=False),
        sa.Column("history",sa.JSON,nullable=False),sa.Column("created_at",sa.DateTime(timezone=True),nullable=False),sa.Column("updated_at",sa.DateTime(timezone=True),nullable=False),
        sa.UniqueConstraint("article_id","environment",name="uq_article_doi_environment"))
    op.create_index("ix_article_doi_requests_article_id","article_doi_requests",["article_id"])
    op.create_index("ix_doi_queue_due","article_doi_requests",["status","next_check_at"])
def downgrade():
    op.drop_table("article_doi_requests")
    op.drop_column("journal_articles","doi_record_url")
    op.drop_index("uq_article_doi",table_name="journal_articles")
    op.drop_column("journal_articles","doi")
    op.drop_column("journal_articles","doi_metadata")
