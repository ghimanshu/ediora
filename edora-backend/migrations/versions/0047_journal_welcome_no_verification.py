"""Remove the default journal welcome email verification instruction."""
from alembic import op
import sqlalchemy as sa
revision = "0047"
down_revision = "0046"
branch_labels = None
depends_on = None

OLD_TEXT = "\n\nVerify your email before signing in: ${verification_url}"
OLD_HTML = '<p><a href="${verification_url}">Verify your email</a> before signing in.</p>'

def upgrade():
    connection = op.get_bind()
    for table in ("email_templates", "journal_email_templates"):
        connection.execute(sa.text("UPDATE " + table + " SET text = replace(text, :old_text, ''), html = replace(html, :old_html, '') WHERE name = 'journal_account_welcome'"), {"old_text": OLD_TEXT, "old_html": OLD_HTML})

def downgrade():
    # Preserve editor-customized templates; restoring removed text would overwrite edits.
    pass
