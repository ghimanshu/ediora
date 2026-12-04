"""Track deployment completion independently from immutable journal versions."""
from alembic import op
import sqlalchemy as sa
revision="0030"
down_revision="0029"
branch_labels=None
depends_on=None

def upgrade():
    with op.batch_alter_table("journal_deployments") as batch:
        batch.add_column(sa.Column("status",sa.String(20),nullable=False,server_default="Requested"))
        batch.add_column(sa.Column("deployed_at",sa.DateTime(timezone=True),nullable=True))
        batch.add_column(sa.Column("deployed_by",sa.Integer,nullable=True))
        batch.add_column(sa.Column("live_url",sa.String(1000),nullable=False,server_default=""))
        batch.create_foreign_key("fk_deployment_completed_by","editors",["deployed_by"],["id"],ondelete="SET NULL")
        batch.create_check_constraint("ck_deployment_status","status IN ('Requested', 'Deployed')")

def downgrade():
    with op.batch_alter_table("journal_deployments") as batch:
        batch.drop_constraint("ck_deployment_status",type_="check")
        batch.drop_constraint("fk_deployment_completed_by",type_="foreignkey")
        for name in ["live_url","deployed_by","deployed_at","status"]: batch.drop_column(name)
