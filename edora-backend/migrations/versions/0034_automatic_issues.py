"""Add calendar metadata without changing existing issues, articles or volume states."""
from alembic import op
import sqlalchemy as sa
revision="0034"
down_revision="0033"
branch_labels=None
depends_on=None

def upgrade():
    with op.batch_alter_table("journal_issues") as batch:
        batch.add_column(sa.Column("period_start",sa.Date,nullable=True))
        batch.add_column(sa.Column("period_end",sa.Date,nullable=True))
        batch.add_column(sa.Column("source_frequency",sa.String(20),nullable=True))
        batch.create_unique_constraint("uq_automatic_issue_period",["volume_id","period_start","source_frequency"])

def downgrade():
    with op.batch_alter_table("journal_issues") as batch:
        batch.drop_constraint("uq_automatic_issue_period",type_="unique")
        for name in ["source_frequency","period_end","period_start"]:batch.drop_column(name)
