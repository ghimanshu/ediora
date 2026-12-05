"""Scheduled announcements scoped to a journal and its editor."""
from alembic import op
import sqlalchemy as sa
revision="0033"
down_revision="0032"
branch_labels=None
depends_on=None

def upgrade():
    op.create_table("journal_announcements",sa.Column("id",sa.Integer,primary_key=True),sa.Column("journal_id",sa.Integer,sa.ForeignKey("editor_journals.id",ondelete="CASCADE"),nullable=False),sa.Column("created_by",sa.Integer,sa.ForeignKey("editors.id",ondelete="SET NULL"),nullable=True),sa.Column("title",sa.String(200),nullable=False),sa.Column("start_date",sa.Date,nullable=False),sa.Column("end_date",sa.Date,nullable=False),sa.Column("content_html",sa.Text,nullable=False),sa.Column("created_at",sa.DateTime(timezone=True),nullable=False),sa.Column("updated_at",sa.DateTime(timezone=True),nullable=False),sa.CheckConstraint("end_date >= start_date",name="ck_announcement_dates"))
    op.create_index("ix_journal_announcements_journal_id","journal_announcements",["journal_id"])

def downgrade(): op.drop_table("journal_announcements")
