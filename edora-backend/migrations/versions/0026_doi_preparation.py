"""Separate DOI preparation, approval and verification with immutable file audit."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB
revision="0026"
down_revision="0025"
branch_labels=None
depends_on=None

def upgrade():
    columns=[
        sa.Column("provider",sa.String(30),nullable=False,server_default="zenodo"),
        sa.Column("registration_agency",sa.String(30),nullable=False,server_default="datacite"),
        sa.Column("article_version",sa.Integer,nullable=False,server_default="1"),
        sa.Column("record_id",sa.Integer,nullable=True),sa.Column("prepared_pdf",sa.LargeBinary,nullable=True),
        sa.Column("prepared_by",sa.Integer,sa.ForeignKey("editors.id",name="fk_doi_prepared_by"),nullable=True),
        sa.Column("publish_approved_by",sa.Integer,sa.ForeignKey("editors.id",name="fk_doi_publish_approved_by"),nullable=True),
        sa.Column("failures",sa.Integer,nullable=False,server_default="0"),
        sa.Column("manual_check",sa.Boolean,nullable=False,server_default=sa.false())]
    for name,size in [("source_fingerprint",64),("reserved_doi",255),("doi_url",500),("prepared_sha256",64),("verification_method",30)]:
        columns.append(sa.Column(name,sa.String(size),nullable=False,server_default=""))
    columns.extend([sa.Column("checkpoint",sa.String(30),nullable=False,server_default="REQUESTED"),sa.Column("pdf_filename",sa.String(200),nullable=False,server_default="article.pdf")])
    for name in ["file_details","provider_response"]: columns.append(sa.Column(name,sa.JSON().with_variant(JSONB,"postgresql"),nullable=False,server_default="{}"))
    for name in ["prepared_at","published_at","doi_verified_at"]: columns.append(sa.Column(name,sa.DateTime(timezone=True),nullable=True))
    with op.batch_alter_table("article_doi_requests") as batch:
        for column in columns: batch.add_column(column)
        batch.drop_constraint("uq_article_doi_environment",type_="unique")
        batch.create_unique_constraint("uq_article_doi_primary_version",["article_id","article_version","environment"])
        batch.create_unique_constraint("uq_article_doi_provider_version",["article_id","article_version","provider","environment"])
    if op.get_bind().dialect.name=="postgresql":
        for name in ["metadata_snapshot","history"]:
            op.alter_column("article_doi_requests",name,type_=JSONB,postgresql_using=name+"::jsonb")
    # Old in-flight jobs require review rather than silently publishing with the new worker.
    op.execute("UPDATE article_doi_requests SET checkpoint=status, status='INVALIDATED', next_check_at=NULL WHERE status NOT IN ('REQUESTED','REGISTERED','SANDBOX_COMPLETE','CANCELLED')")

def downgrade():
    with op.batch_alter_table("article_doi_requests") as batch:
        batch.drop_constraint("uq_article_doi_provider_version",type_="unique")
        batch.drop_constraint("uq_article_doi_primary_version",type_="unique")
        batch.create_unique_constraint("uq_article_doi_environment",["article_id","environment"])
        for name in ["provider","registration_agency","article_version","record_id","prepared_pdf","prepared_by","publish_approved_by","failures","manual_check","source_fingerprint","reserved_doi","doi_url","prepared_sha256","verification_method","checkpoint","pdf_filename","file_details","provider_response","prepared_at","published_at","doi_verified_at"]: batch.drop_column(name)
