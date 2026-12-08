"""Editorial welcome mail and explicit APC setup state."""
from alembic import op
import sqlalchemy as sa
revision="0042"
down_revision="0041"
branch_labels=None
depends_on=None

def upgrade():
    op.add_column("editor_account_settings",sa.Column("apc_configured",sa.Boolean(),nullable=False,server_default=sa.false()))
    op.execute("UPDATE editor_account_settings SET apc_configured = true WHERE CAST(apc_amount AS NUMERIC) <> 0")
    op.create_table("journal_email_outbox",sa.Column("id",sa.Integer(),primary_key=True),sa.Column("journal_id",sa.Integer(),sa.ForeignKey("editor_journals.id",ondelete="CASCADE"),nullable=False),sa.Column("recipient",sa.String(254),nullable=False),sa.Column("template",sa.String(80),nullable=False),sa.Column("context",sa.JSON(),nullable=False),sa.Column("status",sa.String(20),nullable=False,server_default="Pending"),sa.Column("attempts",sa.Integer(),nullable=False,server_default="0"),sa.Column("next_attempt_at",sa.DateTime(timezone=True),nullable=False),sa.Column("lease_until",sa.DateTime(timezone=True),nullable=True),sa.Column("last_error",sa.String(200),nullable=False,server_default=""))
    op.create_index("ix_journal_email_outbox_journal_id","journal_email_outbox",["journal_id"])
    table=sa.table("email_templates",sa.column("name"),sa.column("subject"),sa.column("text"),sa.column("html"),sa.column("placeholders",sa.JSON()))
    op.get_bind().execute(table.insert(),{"name":"editorial_member_welcome","subject":"Welcome to the editorial board of ${journal_name}","text":"Dear ${member_name},\n\nWelcome to the editorial board of ${journal_name} as ${member_role}. We look forward to working with you.\n\nFor questions, contact ${editor_email}.\n\n${journal_name}","html":"<p>Dear ${member_name},</p><p>Welcome to the editorial board of <strong>${journal_name}</strong> as ${member_role}. We look forward to working with you.</p><p>For questions, contact ${editor_email}.</p><p>${journal_name}</p>","placeholders":["app_name","frontend_url","platform_website_url","year","email_header_name","email_header_description","member_name","member_role","journal_name","editor_email"]})
    op.execute("INSERT INTO journal_email_templates (journal_id,name,subject,text,html) SELECT j.id,t.name,t.subject,t.text,t.html FROM editor_journals j CROSS JOIN email_templates t WHERE t.name='editorial_member_welcome'")

def downgrade():
    op.execute("DELETE FROM journal_email_templates WHERE name='editorial_member_welcome'")
    op.execute("DELETE FROM email_templates WHERE name='editorial_member_welcome'")
    op.drop_table("journal_email_outbox")
    op.drop_column("editor_account_settings","apc_configured")
