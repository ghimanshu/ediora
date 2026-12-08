"""Require approval for new editor accounts; preserve existing access."""
from alembic import op
import sqlalchemy as sa
revision="0043"
down_revision="0042"
branch_labels=None
depends_on=None

def upgrade():
    op.add_column("editors",sa.Column("approval_status",sa.String(24),nullable=False,server_default="Approved"))
    op.create_table("editor_approval_events",sa.Column("id",sa.Integer(),primary_key=True),sa.Column("editor_id",sa.Integer(),sa.ForeignKey("editors.id",ondelete="CASCADE"),nullable=False),sa.Column("admin_id",sa.Integer(),sa.ForeignKey("editors.id",ondelete="SET NULL"),nullable=True),sa.Column("action",sa.String(24),nullable=False),sa.Column("message",sa.Text(),nullable=False,server_default=""),sa.Column("created_at",sa.DateTime(timezone=True),nullable=False))
    op.create_index("ix_editor_approval_events_editor_id","editor_approval_events",["editor_id"])
    op.create_table("account_email_outbox",sa.Column("id",sa.Integer(),primary_key=True),sa.Column("editor_id",sa.Integer(),sa.ForeignKey("editors.id",ondelete="CASCADE"),nullable=False),sa.Column("recipient",sa.String(254),nullable=False),sa.Column("template",sa.String(80),nullable=False),sa.Column("context",sa.JSON(),nullable=False),sa.Column("status",sa.String(20),nullable=False,server_default="Pending"),sa.Column("attempts",sa.Integer(),nullable=False,server_default="0"),sa.Column("next_attempt_at",sa.DateTime(timezone=True),nullable=False),sa.Column("lease_until",sa.DateTime(timezone=True),nullable=True),sa.Column("last_error",sa.String(200),nullable=False,server_default=""))
    op.create_index("ix_account_email_outbox_editor_id","account_email_outbox",["editor_id"])
    table=sa.table("email_templates",sa.column("name"),sa.column("subject"),sa.column("text"),sa.column("html"),sa.column("placeholders",sa.JSON()))
    placeholders=["app_name","frontend_url","platform_website_url","year","email_header_name","email_header_description","editor_name","message","admin_contact"]
    op.get_bind().execute(table.insert(),[
      {"name":"editor_registration_rejected","subject":"Your JournalSetu editor registration","text":"Dear ${editor_name},\n\nYour editor registration was not approved.\n\nReason: ${message}\n\nFor questions, contact ${admin_contact}.","html":"<p>Dear ${editor_name},</p><p>Your editor registration was not approved.</p><p><strong>Reason:</strong> ${message}</p><p>For questions, contact ${admin_contact}.</p>","placeholders":placeholders},
      {"name":"editor_registration_clarification","subject":"More information about your JournalSetu registration","text":"Dear ${editor_name},\n\nBefore deciding on your editor registration, we need more information:\n\n${message}\n\nPlease reply to this email or contact ${admin_contact}.","html":"<p>Dear ${editor_name},</p><p>Before deciding on your editor registration, we need more information:</p><p>${message}</p><p>Please reply to this email or contact ${admin_contact}.</p>","placeholders":placeholders}])
    op.execute("INSERT INTO journal_email_templates (journal_id,name,subject,text,html) SELECT j.id,t.name,t.subject,t.text,t.html FROM editor_journals j CROSS JOIN email_templates t WHERE t.name IN ('editor_registration_rejected','editor_registration_clarification')")

def downgrade():
    op.execute("DELETE FROM journal_email_templates WHERE name IN ('editor_registration_rejected','editor_registration_clarification')")
    op.execute("DELETE FROM email_templates WHERE name IN ('editor_registration_rejected','editor_registration_clarification')")
    op.drop_table("account_email_outbox")
    op.drop_table("editor_approval_events")
    op.drop_column("editors","approval_status")
