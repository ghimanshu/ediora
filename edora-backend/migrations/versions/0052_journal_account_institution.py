"""Store institution and location for journal authors and reviewers."""
from alembic import op
import sqlalchemy as sa

revision = "0052"
down_revision = "0051"
branch_labels = None
depends_on = None

def upgrade():
    for name, length in [("institution", 250), ("country", 100), ("state", 100)]:
        op.add_column("journal_accounts", sa.Column(name, sa.String(length), nullable=False, server_default=""))

def downgrade():
    for name in ["state", "country", "institution"]:
        op.drop_column("journal_accounts", name)
