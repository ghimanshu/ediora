"""Word submissions, author contacts, acceptance/payment lifecycle and durable emails."""
from alembic import op
import sqlalchemy as sa
revision="0036"
down_revision="0035"
branch_labels=None
depends_on=None

def upgrade():
    columns=[sa.Column("author_details",sa.JSON,nullable=False,server_default="[]"),sa.Column("article_number",sa.String(100),nullable=False,server_default=""),sa.Column("word_content",sa.LargeBinary,nullable=True),sa.Column("workflow_status",sa.String(30),nullable=False,server_default="Legacy"),sa.Column("accepted_at",sa.DateTime(timezone=True),nullable=True),sa.Column("acceptance_letter",sa.LargeBinary,nullable=True),sa.Column("apc_amount",sa.String(20),nullable=True),sa.Column("apc_currency",sa.String(3),nullable=True),sa.Column("payment_instructions",sa.Text,nullable=False,server_default=""),sa.Column("payment_token_hash",sa.String(64),nullable=True),sa.Column("payment_token_expires_at",sa.DateTime(timezone=True),nullable=True),sa.Column("payment_reference",sa.String(150),nullable=False,server_default=""),sa.Column("payment_verified_at",sa.DateTime(timezone=True),nullable=True),sa.Column("workflow_history",sa.JSON,nullable=False,server_default="[]")]
    with op.batch_alter_table("journal_articles") as batch:
        for column in columns: batch.add_column(column)
        batch.create_unique_constraint("uq_article_payment_token_hash",["payment_token_hash"])
    op.create_table("article_workflow_emails",sa.Column("id",sa.Integer,primary_key=True),sa.Column("article_id",sa.Integer,sa.ForeignKey("journal_articles.id",ondelete="CASCADE"),nullable=False),sa.Column("event_key",sa.String(80),nullable=False),sa.Column("recipient",sa.String(254),nullable=False),sa.Column("template",sa.String(50),nullable=False),sa.Column("context",sa.JSON,nullable=False),sa.Column("status",sa.String(20),nullable=False,server_default="Pending"),sa.Column("attempts",sa.Integer,nullable=False,server_default="0"),sa.Column("next_attempt_at",sa.DateTime(timezone=True),nullable=False),sa.Column("lease_until",sa.DateTime(timezone=True),nullable=True),sa.Column("last_error",sa.String(200),nullable=False,server_default=""),sa.UniqueConstraint("article_id","event_key","recipient",name="uq_article_workflow_email"))
    op.create_index("ix_article_workflow_emails_article_id","article_workflow_emails",["article_id"])

def downgrade():
    op.drop_table("article_workflow_emails")
    with op.batch_alter_table("journal_articles") as batch:
        batch.drop_constraint("uq_article_payment_token_hash",type_="unique")
        for name in ["author_details","article_number","word_content","workflow_status","accepted_at","acceptance_letter","apc_amount","apc_currency","payment_instructions","payment_token_hash","payment_token_expires_at","payment_reference","payment_verified_at","workflow_history"]: batch.drop_column(name)
