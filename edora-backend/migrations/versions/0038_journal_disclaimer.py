"""Add responsibility disclaimer to the page library and journal defaults."""
from alembic import op
import sqlalchemy as sa
from datetime import datetime,timezone
revision="0038"
down_revision="0037"
branch_labels=None
depends_on=None
DISCLAIMER_HTML='<h1>Disclaimer</h1><p>Responsibility for independently managed journals and research content.</p><h2>Independent journals and editorial responsibility</h2><p>Each journal on JournalSetu is operated by its individual editor or editorial team. The editor is responsible for the journal, its identity, editorial policies, review decisions, publication charges, permissions, website pages and all content selected for publication. Editors must address complaints, corrections, conflicts of interest and retractions concerning their journals.</p><h2>Author responsibility</h2><p>Authors are responsible for their articles and submitted materials, including the accuracy of claims and data, originality, authorship and affiliations, citations, permissions, ethical approvals and compliance with the journal&#x27;s policies. Authors must obtain the agreement of all co-authors and report significant errors to the editor.</p><h2>Role of JournalSetu</h2><p>JournalSetu provides technical tools for journal websites and editorial administration. Hosting a journal, displaying an article or assisting with DOI registration does not mean JournalSetu endorses its content, verifies its scientific claims or guarantees indexing, quality, acceptance or publication.</p><h2>Payments and external services</h2><p>Journal publication charges and payment instructions are set by the individual editor. Authors should verify the journal, recipient and payment terms before paying. Payment references recorded on the platform are subject to manual verification by the editor. External websites and DOI services have their own terms and policies.</p><h2>Raise a concern</h2><p>Contact the journal&#x27;s editorial office first about an article, editorial decision, fee, correction or journal content. Contact JournalSetu through the platform contact page about technical problems or suspected misuse of the platform. Keep the journal name, article title and relevant evidence with your report.</p><h2>Applicable rights</h2><p>This notice explains the respective responsibilities of editors, authors and the platform. It does not exclude any responsibility or remedy that cannot lawfully be excluded under applicable law.</p>'

def upgrade():
    connection=op.get_bind();stamp=datetime.now(timezone.utc)
    pages=sa.table("web_pages",sa.column("id",sa.Integer),sa.column("slug",sa.String),sa.column("title",sa.String),sa.column("content_html",sa.Text),sa.column("menu_group",sa.String),sa.column("created_at",sa.DateTime),sa.column("updated_at",sa.DateTime))
    copies=sa.table("editor_journal_pages",sa.column("id",sa.Integer),sa.column("journal_id",sa.Integer),sa.column("slug",sa.String),sa.column("title",sa.String),sa.column("content_html",sa.Text),sa.column("menu_group",sa.String),sa.column("source_type",sa.String),sa.column("position",sa.Integer),sa.column("is_active",sa.Boolean),sa.column("created_at",sa.DateTime),sa.column("updated_at",sa.DateTime))
    journals=sa.table("editor_journals",sa.column("id",sa.Integer))
    master=connection.execute(sa.select(pages.c.id,pages.c.content_html).where(pages.c.slug=="disclaimer")).first()
    if master:
        old=master.content_html
        connection.execute(pages.update().where(pages.c.id==master.id).values(title="Disclaimer",content_html=DISCLAIMER_HTML,menu_group="",updated_at=stamp))
        # Update unchanged admin copies only; preserve editors' customized content.
        connection.execute(copies.update().where(copies.c.slug=="disclaimer",copies.c.source_type=="admin",copies.c.content_html==old).values(content_html=DISCLAIMER_HTML,menu_group="",updated_at=stamp))
    else:
        connection.execute(pages.insert().values(title="Disclaimer",slug="disclaimer",content_html=DISCLAIMER_HTML,menu_group="",created_at=stamp,updated_at=stamp))
    for journal_id in connection.execute(sa.select(journals.c.id)).scalars().all():
        if connection.execute(sa.select(copies.c.id).where(copies.c.journal_id==journal_id,copies.c.slug=="disclaimer")).first():continue
        position=connection.execute(sa.select(sa.func.max(copies.c.position)).where(copies.c.journal_id==journal_id)).scalar()
        connection.execute(copies.insert().values(journal_id=journal_id,title="Disclaimer",slug="disclaimer",content_html=DISCLAIMER_HTML,menu_group="",source_type="admin",position=(position+1 if position is not None else 0),is_active=True,created_at=stamp,updated_at=stamp))
    templates=sa.table("website_templates",sa.column("id",sa.Integer),sa.column("layout",sa.JSON))
    for row in connection.execute(sa.select(templates.c.id,templates.c.layout)).all():
        layout=dict(row.layout);layout["sections"]=[dict(section) for section in layout.get("sections",[])]
        for section in layout["sections"]:
            if section.get("type")=="menu" and "disclaimer" not in section.get("content","").casefold():section["content"]=(section.get("content","").rstrip()+"\nDisclaimer").strip()
        connection.execute(templates.update().where(templates.c.id==row.id).values(layout=layout))

def downgrade():
    # Keep policy pages and editors' personal copies; do not delete their content.
    pass
