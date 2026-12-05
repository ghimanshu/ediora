"""Align existing manuscript workflow records with editorial lifecycle statuses."""
from alembic import op
import sqlalchemy as sa
revision="0037"
down_revision="0036"
branch_labels=None
depends_on=None

def upgrade():
    rows=sa.table("journal_articles",sa.column("id",sa.Integer),sa.column("status",sa.String),sa.column("workflow_status",sa.String),sa.column("is_published",sa.Boolean),sa.column("payment_token_hash",sa.String),sa.column("payment_token_expires_at",sa.DateTime))
    connection=op.get_bind()
    mapping={"UnderReview":"Submitted","AwaitingPayment":"Accepted","PaymentReview":"Accepted","PaymentVerified":"Approved"}
    for old,new in mapping.items():
        connection.execute(rows.update().where(rows.c.workflow_status==old,rows.c.status!="Published").values(workflow_status=new,status=new,is_published=False))
    connection.execute(rows.update().where(rows.c.status=="Submitted").values(workflow_status="Submitted",is_published=False))
    connection.execute(rows.update().where(rows.c.status=="Published",rows.c.workflow_status!="Legacy").values(workflow_status="Published"))
    connection.execute(rows.update().where(rows.c.payment_token_hash.is_not(None)).values(payment_token_hash=None,payment_token_expires_at=None))

def downgrade():
    # Preserve editorial decisions and audit history rather than erasing them.
    pass
