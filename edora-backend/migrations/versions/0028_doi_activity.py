"""Persistent article-level Zenodo activity traces, including prior stage history."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB
from datetime import datetime,timezone
revision="0028"
down_revision="0027"
branch_labels=None
depends_on=None

def upgrade():
    table=op.create_table("doi_activities",sa.Column("id",sa.Integer,primary_key=True),
        sa.Column("request_id",sa.Integer,sa.ForeignKey("article_doi_requests.id"),nullable=False),
        sa.Column("article_id",sa.Integer,sa.ForeignKey("journal_articles.id"),nullable=False),
        sa.Column("actor_id",sa.Integer,nullable=True),sa.Column("operation",sa.String(80),nullable=False),
        sa.Column("correlation_id",sa.String(64),nullable=False),
        sa.Column("details",sa.JSON().with_variant(JSONB,"postgresql"),nullable=False),
        sa.Column("created_at",sa.DateTime(timezone=True),nullable=False))
    op.create_index("ix_doi_activities_request_id","doi_activities",["request_id"])
    op.create_index("ix_doi_activities_article_id","doi_activities",["article_id"])
    old=sa.table("article_doi_requests",sa.column("id"),sa.column("article_id"),sa.column("environment"),sa.column("history",sa.JSON))
    connection=op.get_bind()
    for row in connection.execute(sa.select(old)).mappings():
        for entry in row["history"] or []:
            details={key:entry[key] for key in ["status","code","method","http_status"] if key in entry}
            path=entry.get("path","")
            if path.startswith("/api/"): details["path"]=path.split("?")[0]
            details["environment"]=row["environment"];details["imported_from_legacy_history"]=True
            try: stamp=datetime.fromisoformat(entry.get("at","")).replace(tzinfo=timezone.utc)
            except ValueError: stamp=datetime.now(timezone.utc)
            connection.execute(table.insert().values(request_id=row["id"],article_id=row["article_id"],actor_id=None,operation="LEGACY_EVENT",correlation_id="",details=details,created_at=stamp))

def downgrade():
    op.drop_table("doi_activities")
