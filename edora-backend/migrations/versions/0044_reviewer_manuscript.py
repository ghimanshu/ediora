"""Separate editor-prepared anonymous manuscripts from originals."""
from alembic import op
import sqlalchemy as sa
revision="0044"
down_revision="0043"
branch_labels=None
depends_on=None

def upgrade():
    op.add_column("journal_articles",sa.Column("reviewer_manuscript",sa.LargeBinary(),nullable=True))
    op.add_column("journal_articles",sa.Column("reviewer_manuscript_type",sa.String(10),nullable=False,server_default=""))

def downgrade():
    op.drop_column("journal_articles","reviewer_manuscript_type")
    op.drop_column("journal_articles","reviewer_manuscript")
