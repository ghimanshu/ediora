from datetime import datetime
from html import escape
from io import BytesIO
import re
import mammoth
from weasyprint import HTML, default_url_fetcher
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, ConfigDict
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import Editor, PdfTemplate
from app.routes import current_admin, current_editor
from app.article_workflow import private_article
from app.journal_identity import journal_identity

router = APIRouter(prefix='/api/v1')
FIELDS = {'journal_description','journal_name','title','authors','affiliations','article_type','access','citation','doi','issn','received','revised','accepted','published','keywords','corresponding_author','corresponding_email','orcid','abstract','manuscript'}
class TemplateInput(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    description: str = Field(default='', max_length=500)
    html: str = Field(min_length=1, max_length=100000)
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
class GenerateInput(BaseModel):
    template_id: int = Field(gt=0)
    fields: dict[str, str] = Field(default_factory=dict)
    model_config = ConfigDict(extra='forbid')
def output(row):
    return {'id':row.id, 'name':row.name, 'description':row.description, 'html':row.html}
def editor_or_admin(user: Editor = Depends(current_editor)):
    if user.role not in ('editor','super_admin'): raise HTTPException(403, 'Editor account required')
    return user
@router.get('/pdf-templates')
def list_templates(user: Editor = Depends(editor_or_admin), db: Session = Depends(get_db)):
    return [output(row) for row in db.scalars(select(PdfTemplate).order_by(PdfTemplate.id))]
@router.post('/admin/pdf-templates', status_code=201)
def create_template(data: TemplateInput, admin: Editor = Depends(current_admin), db: Session = Depends(get_db)):
    row = PdfTemplate(**data.model_dump()); db.add(row)
    try: db.commit()
    except IntegrityError:
        db.rollback(); raise HTTPException(409, 'A template with this name already exists')
    return output(row)
@router.patch('/admin/pdf-templates/{template_id}')
def update_template(template_id: int, data: TemplateInput, admin: Editor = Depends(current_admin), db: Session = Depends(get_db)):
    row = db.get(PdfTemplate, template_id)
    if not row: raise HTTPException(404, 'Template not found')
    for key, value in data.model_dump().items(): setattr(row, key, value)
    try: db.commit()
    except IntegrityError:
        db.rollback(); raise HTTPException(409, 'A template with this name already exists')
    return output(row)
@router.delete('/admin/pdf-templates/{template_id}', status_code=204)
def delete_template(template_id: int, admin: Editor = Depends(current_admin), db: Session = Depends(get_db)):
    row = db.get(PdfTemplate, template_id)
    if not row: raise HTTPException(404, 'Template not found')
    db.delete(row); db.commit()

def deny_fetch(url, *args, **kwargs):
    if url.startswith('data:image/'): return default_url_fetcher(url)
    raise ValueError('External resources are disabled')
def generate(article_id: int, data: GenerateInput, user: Editor, db: Session):
    import base64
    journal, article = private_article(db, user, article_id)
    if article.status not in ('Approved','Published'): raise HTTPException(409, 'Article must be approved before generating a PDF')
    if not article.word_content: raise HTTPException(422, 'No Word manuscript is available')
    template = db.get(PdfTemplate, data.template_id)
    if not template: raise HTTPException(404, 'Template not found')
    if set(data.fields) - FIELDS or any(len(v) > 10000 for v in data.fields.values()): raise HTTPException(422, 'Invalid template fields')
    try:
        converted = mammoth.convert_to_html(BytesIO(article.word_content))
        values = {key: escape(value).replace('\n','<br>') for key, value in data.fields.items() if key != 'manuscript'}
        values.setdefault('journal_description', escape(journal_identity(journal).get('description') or '').replace('\n', '<br>'))
        values['manuscript'] = converted.value
        html = re.sub(r'\{\{\s*([a-z_]+)\s*\}\}', lambda m: values.get(m.group(1), ''), template.html)
        pdf = HTML(string=html, url_fetcher=deny_fetch).write_pdf()
    except Exception:
        raise HTTPException(422, 'Unable to convert this manuscript or template to PDF')
    if len(pdf) > 10485760: raise HTTPException(422, 'Generated PDF exceeds 10 MB')
    return {'pdf_base64':base64.b64encode(pdf).decode(), 'warnings':[str(w.get('message', 'Conversion warning')) for w in converted.messages]}
@router.post('/editor/articles/{article_id}/generate-pdf')
def editor_generate(article_id: int, data: GenerateInput, user: Editor = Depends(editor_or_admin), db: Session = Depends(get_db)):
    return generate(article_id,data,user,db)
@router.post('/admin/articles/{article_id}/generate-pdf')
def admin_generate(article_id: int, data: GenerateInput, user: Editor = Depends(current_admin), db: Session = Depends(get_db)):
    return generate(article_id,data,user,db)



