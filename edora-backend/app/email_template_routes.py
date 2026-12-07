from string import Template
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import EmailTemplate, JournalEmailTemplate, Editor
from app.routes import current_admin
from app.journal_routes import editor_account, own_journal

router = APIRouter(prefix="/api/v1")

class TemplateUpdate(BaseModel):
    subject: str = Field(min_length=1, max_length=500)
    text: str = Field(min_length=1, max_length=30000)
    html: str = Field(min_length=1, max_length=50000)
    @field_validator("subject")
    @classmethod
    def valid_subject(cls,value):
        if not value.strip() or "\r" in value or "\n" in value: raise ValueError("Subject must be a single non-empty line")
        return value

def output(template, base):
    return {"name":template.name,"subject":template.subject,"text":template.text,"html":template.html,"placeholders":base.placeholders}

def save(template, base, data, db):
    allowed=set(base.placeholders)
    for value in (data.subject,data.text,data.html):
        parsed=Template(value)
        if not parsed.is_valid(): raise HTTPException(422,"Invalid placeholder syntax. Use ${name}; write $$ for a literal dollar sign.")
        unknown=set(parsed.get_identifiers())-allowed
        if unknown: raise HTTPException(422,"Unsupported placeholders: "+", ".join(sorted(unknown)))
    template.subject=data.subject;template.text=data.text;template.html=data.html
    db.commit()
    return output(template,base)

@router.get("/admin/email-templates")
def admin_templates(admin:Editor=Depends(current_admin),db:Session=Depends(get_db)):
    rows=db.scalars(select(EmailTemplate).order_by(EmailTemplate.name)).all()
    return [output(row,row) for row in rows]

@router.patch("/admin/email-templates/{name}")
def admin_update(name:str,data:TemplateUpdate,admin:Editor=Depends(current_admin),db:Session=Depends(get_db)):
    row=db.get(EmailTemplate,name)
    if not row: raise HTTPException(404,"Email template not found")
    return save(row,row,data,db)

@router.get("/editor/email-templates")
def journal_templates(journal_id:int=Query(gt=0),editor:Editor=Depends(editor_account),db:Session=Depends(get_db)):
    own_journal(db,editor.id,journal_id)
    rows=db.execute(select(JournalEmailTemplate,EmailTemplate).join(EmailTemplate,EmailTemplate.name==JournalEmailTemplate.name).where(JournalEmailTemplate.journal_id==journal_id).order_by(JournalEmailTemplate.name)).all()
    return [output(row,base) for row,base in rows]

@router.patch("/editor/email-templates/{name}")
def journal_update(name:str,data:TemplateUpdate,journal_id:int=Query(gt=0),editor:Editor=Depends(editor_account),db:Session=Depends(get_db)):
    own_journal(db,editor.id,journal_id)
    row=db.get(JournalEmailTemplate,(journal_id,name));base=db.get(EmailTemplate,name)
    if not row or not base: raise HTTPException(404,"Email template not found")
    return save(row,base,data,db)
