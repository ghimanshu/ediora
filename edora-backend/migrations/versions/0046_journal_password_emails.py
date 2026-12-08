"""Add journal account credential email templates."""
from alembic import op
import sqlalchemy as sa
revision="0046"
down_revision="0045"
branch_labels=None
depends_on=None

def upgrade():
    table=sa.table("email_templates",sa.column("name"),sa.column("subject"),sa.column("text"),sa.column("html"),sa.column("placeholders",sa.JSON()))
    common=["app_name","frontend_url","platform_website_url","year","email_header_name","email_header_description","journal_name","journal_description","user_name","password","verification_url"]
    op.get_bind().execute(table.insert(),[
        {"name":"journal_account_welcome","subject":"Your ${journal_name} account","text":"Hello ${user_name},\n\nYour journal account has been created. Your password is: ${password}\n\nVerify your email before signing in: ${verification_url}\n\nReturn to the journal website to sign in.","html":"<p>Hello ${user_name},</p><p>Your journal account has been created. Your password is: <strong>${password}</strong></p><p><a href=\"${verification_url}\">Verify your email</a> before signing in.</p><p>Return to the journal website to sign in.</p>","placeholders":common},
        {"name":"journal_password_generated","subject":"Your new ${journal_name} password","text":"Hello ${user_name},\n\nYour new journal password is: ${password}\n\nReturn to the journal website to sign in. Your previous password and sessions are no longer valid.","html":"<p>Hello ${user_name},</p><p>Your new journal password is: <strong>${password}</strong></p><p>Return to the journal website to sign in. Your previous password and sessions are no longer valid.</p>","placeholders":common}])
    op.execute("INSERT INTO journal_email_templates (journal_id,name,subject,text,html) SELECT j.id,t.name,t.subject,t.text,t.html FROM editor_journals j CROSS JOIN email_templates t WHERE t.name IN ('journal_account_welcome','journal_password_generated')")

def downgrade():
    op.execute("DELETE FROM journal_email_templates WHERE name IN ('journal_account_welcome','journal_password_generated')")
    op.execute("DELETE FROM email_templates WHERE name IN ('journal_account_welcome','journal_password_generated')")
