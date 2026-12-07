"""Reviewer deadlines, reassignment and assignment email template."""
from alembic import op
import sqlalchemy as sa
revision="0041"
down_revision="0040"
branch_labels=None
depends_on=None

def upgrade():
    op.add_column("reviewer_assignments",sa.Column("due_date",sa.Date(),nullable=True))
    op.add_column("reviewer_assignments",sa.Column("revoked_at",sa.DateTime(timezone=True),nullable=True))
    op.add_column("reviewer_assignments",sa.Column("review_source",sa.String(20),nullable=False,server_default=""))
    templates=sa.table("email_templates",sa.column("name"),sa.column("subject"),sa.column("text"),sa.column("html"),sa.column("placeholders",sa.JSON()))
    op.get_bind().execute(templates.insert(),{"name":"reviewer_assignment","subject":"Review request: ${article_title}","text":"Dear ${reviewer_name},\n\nYou have been assigned to review ${article_title} for ${journal_name}. Please submit your review by ${due_date}. The manuscript is attached.\n\nSign in to your reviewer workspace: ${review_url}\nAlternatively, reply to this email with your review for the editor to record.\n\n${editor_email}","html":"<p>Dear ${reviewer_name},</p><p>You have been assigned to review <strong>${article_title}</strong> for ${journal_name}. Please submit your review by <strong>${due_date}</strong>. The manuscript is attached.</p><p><a href=\"${review_url}\">Open your reviewer workspace</a></p><p>Alternatively, reply to this email with your review for the editor to record.</p><p>${editor_email}</p>","placeholders":["app_name","frontend_url","platform_website_url","year","email_header_name","email_header_description","reviewer_name","article_title","journal_name","due_date","review_url","editor_email"]})
    op.execute("INSERT INTO journal_email_templates (journal_id,name,subject,text,html) SELECT j.id,t.name,t.subject,t.text,t.html FROM editor_journals j CROSS JOIN email_templates t WHERE t.name='reviewer_assignment'")

def downgrade():
    op.execute("DELETE FROM journal_email_templates WHERE name='reviewer_assignment'")
    op.execute("DELETE FROM email_templates WHERE name='reviewer_assignment'")
    op.drop_column("reviewer_assignments","review_source")
    op.drop_column("reviewer_assignments","revoked_at")
    op.drop_column("reviewer_assignments","due_date")
