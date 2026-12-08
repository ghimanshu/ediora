"""Store publication PDF templates and seed four layouts."""
from alembic import op
import sqlalchemy as sa
revision = '0048'
down_revision = '0047'
branch_labels = None
depends_on = None

def upgrade():
    table = op.create_table('pdf_templates', sa.Column('id',sa.Integer,primary_key=True), sa.Column('name',sa.String(100),nullable=False,unique=True), sa.Column('description',sa.String(500),nullable=False), sa.Column('html',sa.Text,nullable=False))
    def layout(color, family, columns):
        return '''<!doctype html><html><head><meta charset="utf-8"><style>@page { size: A4; margin: 19mm 18mm; @bottom-center { content: counter(page); font-size: 9pt } } body { font-family: '''+family+'''; font-size: 10pt; line-height: 1.45; color: #222 } .journal { color: '''+color+'''; font-size: 20pt; font-weight: bold; border-bottom: 3px solid '''+color+'''; padding-bottom: 8px } .meta { font-size: 8pt; color: '''+color+'''; margin: 10px 0 } h1 { font-size: 19pt; line-height: 1.15; margin-bottom: 8px } .authors { font-size: 11pt; font-weight: bold } .dates { border-block: 1px solid #bbb; padding: 6px 0; font-size: 8pt } .summary { background: #f4f5f6; padding: 10px; margin: 12px 0 } h2 { font-size: 11pt; color: '''+color+''' } .body { columns: '''+str(columns)+'''; column-gap: 7mm } img { max-width: 100% } table { max-width: 100%; border-collapse: collapse } td,th { border: 1px solid #aaa; padding: 3px }</style></head><body><div class="journal">{{journal_name}}</div><div class="meta">{{article_type}} &nbsp; {{access}} &nbsp; {{citation}} &nbsp; {{doi}} &nbsp; {{issn}}</div><h1>{{title}}</h1><div class="authors">{{authors}}</div><p>{{affiliations}}</p><div class="dates">Received: {{received}} &nbsp; Revised: {{revised}} &nbsp; Accepted: {{accepted}} &nbsp; Published: {{published}}</div><div class="summary"><strong>KEYWORDS</strong><p>{{keywords}}</p><strong>CORRESPONDING AUTHOR</strong><p>{{corresponding_author}}<br>{{corresponding_email}}<br>{{orcid}}</p><h2>ABSTRACT</h2><p>{{abstract}}</p></div><div class="body">{{manuscript}}</div></body></html>'''
    op.bulk_insert(table, [{'name':'Journal classic','description':'Inspired by the supplied journal article, with a blue masthead and structured metadata.','html':layout('#205a87','Georgia, serif',1)}, {'name':'Academic two column','description':'Compact two-column journal layout.','html':layout('#203e60','Georgia, serif',2)}, {'name':'Contemporary teal','description':'Clean sans-serif publication style.','html':layout('#087d80','Arial, sans-serif',1)}, {'name':'Editorial burgundy','description':'Traditional serif journal style.','html':layout('#802e40','Georgia, serif',1)}])
def downgrade():
    op.drop_table('pdf_templates')
