"""Add single-use verification challenges for editor registration."""
from alembic import op
import sqlalchemy as sa

revision = "0050"
down_revision = "0049"
branch_labels = None
depends_on = None

def upgrade():
    op.create_table("registration_captchas", sa.Column("id", sa.String(64), primary_key=True), sa.Column("answer_hash", sa.String(64), nullable=False), sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False))
    op.create_index("ix_registration_captchas_expires_at", "registration_captchas", ["expires_at"])

def downgrade():
    op.drop_index("ix_registration_captchas_expires_at", table_name="registration_captchas")
    op.drop_table("registration_captchas")
