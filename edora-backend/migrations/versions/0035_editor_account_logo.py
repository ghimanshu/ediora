"""Private encrypted bank settings, account charges and journal logos."""
from alembic import op
import sqlalchemy as sa
revision="0035"
down_revision="0034"
branch_labels=None
depends_on=None

def upgrade():
    op.create_table("editor_account_settings",
        sa.Column("editor_id",sa.Integer,sa.ForeignKey("editors.id",ondelete="CASCADE"),primary_key=True),
        sa.Column("bank_ciphertext",sa.Text,nullable=True),
        sa.Column("apc_amount",sa.String(20),nullable=False,server_default="0.00"),
        sa.Column("apc_currency",sa.String(3),nullable=False,server_default="INR"))
    op.add_column("editor_journals",sa.Column("logo_data_url",sa.Text,nullable=True))

def downgrade():
    op.drop_column("editor_journals","logo_data_url")
    op.drop_table("editor_account_settings")
