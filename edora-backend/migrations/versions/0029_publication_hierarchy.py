"""Introduce parent volumes without changing existing issue/article identities."""
from alembic import op
import sqlalchemy as sa
revision="0029"
down_revision="0028"
branch_labels=None
depends_on=None

def upgrade():
    volumes=op.create_table("journal_volumes",sa.Column("id",sa.Integer,primary_key=True),sa.Column("journal_id",sa.Integer,sa.ForeignKey("editor_journals.id",ondelete="CASCADE"),nullable=False),sa.Column("title",sa.String(200),nullable=False),sa.Column("volume",sa.String(40),nullable=False),sa.Column("is_published",sa.Boolean,nullable=False,server_default=sa.false()),sa.Column("is_archived",sa.Boolean,nullable=False,server_default=sa.false()),sa.Column("published_at",sa.DateTime(timezone=True),nullable=True),sa.Column("created_at",sa.DateTime(timezone=True),nullable=False),sa.UniqueConstraint("id","journal_id",name="uq_volume_journal"))
    op.create_index("ix_journal_volumes_journal_id","journal_volumes",["journal_id"])
    op.add_column("journal_issues",sa.Column("volume_id",sa.Integer,nullable=True))
    issues=sa.table("journal_issues",*[sa.column(name,kind) for name,kind in [("id",sa.Integer),("journal_id",sa.Integer),("volume_id",sa.Integer),("title",sa.String),("volume",sa.String),("number",sa.String),("is_published",sa.Boolean),("is_archived",sa.Boolean),("published_at",sa.DateTime(timezone=True)),("created_at",sa.DateTime(timezone=True))]])
    connection=op.get_bind();groups={}
    for row in connection.execute(sa.select(issues).order_by(issues.c.id)).mappings():
        key=(row["journal_id"],row["volume"] or "legacy-"+str(row["id"]))
        if key not in groups:
            identifier=connection.execute(volumes.insert().values(journal_id=row["journal_id"],title=row["title"],volume=row["volume"] or "",is_published=row["is_published"],is_archived=row["is_archived"],published_at=None,created_at=row["created_at"])).inserted_primary_key[0]
            groups[key]=identifier
        if row["is_published"]: connection.execute(volumes.update().where(volumes.c.id==groups[key]).values(is_published=True))
        if not row["is_archived"]: connection.execute(volumes.update().where(volumes.c.id==groups[key]).values(is_archived=False))
        connection.execute(issues.update().where(issues.c.id==row["id"]).values(volume_id=groups[key]))
    with op.batch_alter_table("journal_issues") as batch:
        batch.alter_column("volume_id",existing_type=sa.Integer,nullable=False)
        batch.create_foreign_key("fk_issue_volume_journal","journal_volumes",["volume_id","journal_id"],["id","journal_id"])
        batch.create_index("ix_journal_issues_volume_id",["volume_id"])

def downgrade():
    # Refuse a downgrade that would flatten a volume with multiple issues silently.
    connection=op.get_bind()
    if connection.execute(sa.text("SELECT volume_id FROM journal_issues GROUP BY volume_id HAVING count(*)>1")).first():
        raise RuntimeError("Cannot flatten volumes containing multiple issues. Export and reconcile the hierarchy first.")
    with op.batch_alter_table("journal_issues") as batch:
        batch.drop_constraint("fk_issue_volume_journal",type_="foreignkey")
        batch.drop_index("ix_journal_issues_volume_id")
        batch.drop_column("volume_id")
    op.drop_table("journal_volumes")
