"""Retain template identity and placeholders for queued DOI mail."""
from alembic import op
import sqlalchemy as sa
revision="0031"
down_revision="0030"
branch_labels=None
depends_on=None

def upgrade():
    op.add_column("doi_email_outbox",sa.Column("template_name",sa.String(80),nullable=False,server_default=""))
    op.add_column("doi_email_outbox",sa.Column("template_context",sa.JSON,nullable=False,server_default="{}"))

def downgrade():
    op.drop_column("doi_email_outbox","template_context")
    op.drop_column("doi_email_outbox","template_name")
