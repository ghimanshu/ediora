"""Store the irreversible first-publication editorial lock; retain legacy drafts."""
from alembic import op
import sqlalchemy as sa
revision="0032"
down_revision="0031"
branch_labels=None
depends_on=None

def upgrade():
    op.add_column("editor_journals",sa.Column("editorial_locked_at",sa.DateTime(timezone=True),nullable=True))
    # Do not infer missing names, institutions or countries for existing journals.
    op.execute("UPDATE web_pages SET title='Editor Board' WHERE lower(title)='editorial team'")
    op.execute("UPDATE editor_journal_pages SET title='Editor Board' WHERE lower(title)='editorial team'")

def downgrade():
    op.drop_column("editor_journals","editorial_locked_at")
