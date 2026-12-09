"""Seed the editorial-board deployment completion email."""
from alembic import op
import sqlalchemy as sa

revision = "0049"
down_revision = "0048"
branch_labels = None
depends_on = None


def upgrade():
    templates = sa.table(
        "email_templates",
        sa.column("name", sa.String),
        sa.column("subject", sa.Text),
        sa.column("text", sa.Text),
        sa.column("html", sa.Text),
        sa.column("placeholders", sa.JSON),
    )
    op.get_bind().execute(templates.insert(), {
        "name": "journal_published",
        "subject": "Journal published: ${journal_name}",
        "text": (
            "Dear ${member_name},\n\n"
            "${journal_name} has been published and its website is now live. "
            "An administrator confirmed deployment version ${version}, containing ${page_count} pages.\n\n"
            "${publication_details}\n\n"
            "Thank you for serving on the editorial board as ${member_role}.\n\n"
            "${journal_name}"
        ),
        "html": (
            "<p>Dear ${member_name},</p>"
            "<p><strong>${journal_name}</strong> has been published and its website is now live.</p>"
            "<p>An administrator confirmed deployment version ${version}, containing ${page_count} pages.</p>"
            "<p>${publication_details}</p>"
            "<p>Thank you for serving on the editorial board as ${member_role}.</p>"
            "<p>${journal_name}</p>"
        ),
        "placeholders": [
            "app_name", "email_header_description", "email_header_name", "frontend_url",
            "journal_description", "journal_name", "member_name", "member_role", "page_count", "publication_details",
            "platform_website_url", "version", "year",
        ],
    })
    op.execute(
        "INSERT INTO journal_email_templates (journal_id,name,subject,text,html) "
        "SELECT j.id,t.name,t.subject,t.text,t.html FROM editor_journals j "
        "CROSS JOIN email_templates t WHERE t.name='journal_published'"
    )


def downgrade():
    op.execute("DELETE FROM journal_email_templates WHERE name='journal_published'")
    op.execute("DELETE FROM email_templates WHERE name='journal_published'")
