"""Add per-account unread system notifications."""
from alembic import op
import sqlalchemy as sa
revision="0024"
down_revision="0023"
branch_labels=None
depends_on=None

def upgrade():
    op.create_table("notifications",sa.Column("id",sa.Integer,primary_key=True),sa.Column("editor_id",sa.Integer,sa.ForeignKey("editors.id",ondelete="CASCADE"),nullable=False),sa.Column("subject",sa.String(300),nullable=False),sa.Column("body",sa.Text,nullable=False),sa.Column("link",sa.String(500),nullable=False),sa.Column("is_read",sa.Boolean,nullable=False,server_default=sa.false()),sa.Column("created_at",sa.DateTime(timezone=True),nullable=False))
    op.create_index("ix_notifications_editor_id","notifications",["editor_id"])
def downgrade():
    op.drop_table("notifications")
