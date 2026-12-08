"""Journal-scoped accounts, sessions, password recovery and article ownership."""
from alembic import op
import sqlalchemy as sa
revision="0045"
down_revision="0044"
branch_labels=None
depends_on=None
def upgrade():
    op.create_table("journal_accounts",sa.Column("user_id",sa.Integer(),sa.ForeignKey("editors.id",ondelete="CASCADE"),primary_key=True),sa.Column("journal_id",sa.Integer(),sa.ForeignKey("editor_journals.id",ondelete="CASCADE"),nullable=False))
    op.create_index("ix_journal_accounts_journal_id","journal_accounts",["journal_id"])
    for table in ("journal_account_sessions","journal_password_resets"):
        op.create_table(table,sa.Column("token_hash",sa.String(64),primary_key=True),sa.Column("user_id",sa.Integer(),sa.ForeignKey("editors.id",ondelete="CASCADE"),nullable=False),sa.Column("journal_id",sa.Integer(),sa.ForeignKey("editor_journals.id",ondelete="CASCADE"),nullable=False),sa.Column("expires_at",sa.DateTime(timezone=True),nullable=False))
        op.create_index("ix_"+table+"_user_id",table,["user_id"])
    op.add_column("journal_articles",sa.Column("author_account_id",sa.Integer(),sa.ForeignKey("editors.id",ondelete="SET NULL"),nullable=True))
    op.create_index("ix_journal_articles_author_account_id","journal_articles",["author_account_id"])
    table=sa.table("email_templates",sa.column("name"),sa.column("subject"),sa.column("text"),sa.column("html"),sa.column("placeholders",sa.JSON()))
    op.get_bind().execute(table.insert(),[{"name":"journal_password_reset","subject":"Reset your journal account password","text":"Hello ${user_name},\n\nReset your password using this link within 30 minutes: ${reset_url}\n\nIf you did not request this, ignore this email.","html":"<p>Hello ${user_name},</p><p><a href=\"${reset_url}\">Reset your password</a> within 30 minutes.</p><p>If you did not request this, ignore this email.</p>","placeholders":["app_name","frontend_url","platform_website_url","year","email_header_name","email_header_description","journal_name","journal_description","user_name","reset_url"]}])
    op.execute("INSERT INTO journal_email_templates (journal_id,name,subject,text,html) SELECT j.id,t.name,t.subject,t.text,t.html FROM editor_journals j CROSS JOIN email_templates t WHERE t.name='journal_password_reset'")
def downgrade():
    op.execute("DELETE FROM journal_email_templates WHERE name='journal_password_reset'")
    op.execute("DELETE FROM email_templates WHERE name='journal_password_reset'")
    op.drop_index("ix_journal_articles_author_account_id",table_name="journal_articles")
    op.drop_column("journal_articles","author_account_id")
    op.drop_table("journal_password_resets")
    op.drop_table("journal_account_sessions")
    op.drop_table("journal_accounts")
