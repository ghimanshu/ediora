import base64
import binascii
import hashlib
import hmac
import secrets
from datetime import timedelta
from fastapi import APIRouter, Depends, HTTPException, Path
from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator
from sqlalchemy import select, delete, func
from sqlalchemy.orm import Session as DBSession
from app.database import get_db
from app.models import Editor, EditorJournal, SubmissionCaptcha, JournalArticle, now
from app.emails import send_manuscript_email
from app.notifications import notify
router = APIRouter(prefix="/api/v1/public/journals")

def published_journal(db, editor_code, journal_slug):
    result = db.execute(select(EditorJournal, Editor).join(Editor, Editor.id == EditorJournal.editor_id).where(Editor.public_code == editor_code, EditorJournal.slug == journal_slug, EditorJournal.status == "Published", Editor.is_active.is_(True), Editor.is_verified.is_(True), Editor.role == "editor")).first()
    if not result:
        raise HTTPException(404, "Published journal not found")
    return result

def challenge_hash(token, answer):
    return hashlib.sha256((token + answer.strip().upper()).encode()).hexdigest()

from app.article_workflow import AuthorContact,validate_word,active_volume,event,queue_authors
from app.automatic_issues import automatic_issue

class SubmissionInput(BaseModel):
    author_details:list[AuthorContact]=Field(default_factory=list,max_length=50)
    word_base64:str|None=Field(default=None,max_length=13981020)
    how_to_cite: str = Field(default="",max_length=2000)
    full_name: str = Field(default="",max_length=150)
    email: EmailStr | None = None
    title: str = Field(min_length=1,max_length=300)
    authors: str = Field(default="",max_length=2000)
    abstract: str = Field(min_length=1,max_length=10000)
    keywords: list[str] = Field(min_length=1,max_length=30)
    pdf_base64: str | None = Field(default=None,max_length=13981020)
    captcha_id: str = Field(min_length=32,max_length=64)
    captcha_answer: str = Field(min_length=1,max_length=12)
    model_config = ConfigDict(extra="forbid",str_strip_whitespace=True)
    @field_validator("full_name", "email")
    @classmethod
    def no_header_newlines(cls,value):
        if value and ("\r" in value or "\n" in value):
            raise ValueError("Use a single line")
        return value
    @model_validator(mode="after")
    def require_author_details(self):
        if not self.author_details and not self.authors.strip():
            raise ValueError("Author details are required")
        return self

@router.get("/{editor_code}/{journal_slug}/submission/captcha")
def captcha(editor_code: str = Path(pattern=r"^[a-z0-9]{8}$"), journal_slug: str = Path(pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$",max_length=150), db: DBSession = Depends(get_db)):
    journal, _ = published_journal(db,editor_code,journal_slug)
    db.execute(delete(SubmissionCaptcha).where(SubmissionCaptcha.expires_at < now()))
    count = db.scalar(select(func.count()).select_from(SubmissionCaptcha).where(SubmissionCaptcha.journal_id == journal.id,SubmissionCaptcha.created_at > now()-timedelta(minutes=10)))
    if count >= 100:
        db.commit()
        raise HTTPException(429,"Too many verification requests. Try again later.")
    token=secrets.token_hex(24)
    answer="".join(secrets.choice("ABCDEFGHJKLMNPQRSTUVWXYZ23456789") for _ in range(6))
    db.add(SubmissionCaptcha(id=token,journal_id=journal.id,answer_hash=challenge_hash(token,answer),expires_at=now()+timedelta(minutes=10)))
    db.commit()
    letters="".join(f'<text x="{18+i*27}" y="37" transform="rotate({secrets.randbelow(15)-7} {18+i*27} 37)">{char}</text>' for i,char in enumerate(answer))
    noise="".join(f'<path d="M0 {secrets.randbelow(55)} L190 {secrets.randbelow(55)}" stroke="#a2b8ac"/>' for _ in range(5))
    svg=f'<svg xmlns="http://www.w3.org/2000/svg" width="190" height="55" viewBox="0 0 190 55"><rect width="190" height="55" fill="#eef3f0"/>{noise}<g font-family="monospace" font-size="29" font-weight="bold" fill="#214d3e">{letters}</g></svg>'
    return {"captcha_id":token,"image":"data:image/svg+xml;base64,"+base64.b64encode(svg.encode()).decode(),"expires_in":600}

@router.post("/{editor_code}/{journal_slug}/submission",status_code=201)
def submit(data: SubmissionInput, editor_code: str = Path(pattern=r"^[a-z0-9]{8}$"),journal_slug: str = Path(pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$",max_length=150),db: DBSession=Depends(get_db)):
    journal, editor = published_journal(db,editor_code,journal_slug)
    word=validate_word(data.word_base64) if data.word_base64 else None
    pdf=None
    # Older downloaded sites can still submit their existing PDF form.
    if not word:
        try: pdf=base64.b64decode(data.pdf_base64 or "",validate=True)
        except (ValueError,binascii.Error): raise HTTPException(422,"Upload a Word document")
        if len(pdf)>10485760 or not pdf.startswith(b"%PDF-") or b"%%EOF" not in pdf[-2048:]: raise HTTPException(422,"Upload a valid Word document")
    contacts=[{**author.model_dump(),"email":str(author.email).lower()} for author in data.author_details]
    if contacts:
        names=[author["name"] for author in contacts];submitter_name=contacts[0]["name"];submitter_email=contacts[0]["email"]
    else:
        import re
        names=[name.strip() for name in re.split(r"[,;\n]+",data.authors) if name.strip()]
        if not data.email or not names: raise HTTPException(422,"Add author names and email addresses")
        submitter_name=data.full_name or names[0];submitter_email=str(data.email)
        contacts=[{"name":name,"email":submitter_email if i==0 else "","affiliation":"","phone":""} for i,name in enumerate(names)]
    if not 1<=len(names)<=50 or any(len(name)>120 for name in names): raise HTTPException(422,"Add between 1 and 50 author names")
    # Lock the parent first so CAPTCHA/rate checks and deletion use the same lock order.
    db.scalar(select(EditorJournal.id).where(EditorJournal.id==journal.id).with_for_update())
    challenge=db.scalar(select(SubmissionCaptcha).where(SubmissionCaptcha.id==data.captcha_id,SubmissionCaptcha.journal_id==journal.id,SubmissionCaptcha.expires_at>now()).with_for_update())
    if not challenge:
        raise HTTPException(422,"CAPTCHA expired or already used. Refresh it and try again.")
    valid=hmac.compare_digest(challenge.answer_hash,challenge_hash(data.captcha_id,data.captcha_answer))
    db.delete(challenge)
    if not valid:
        db.commit()
        raise HTTPException(422,"Incorrect CAPTCHA. Enter the new code and try again.")
    count=db.scalar(select(func.count()).select_from(JournalArticle).where(JournalArticle.journal_id==journal.id,JournalArticle.submitter_email==submitter_email,JournalArticle.created_at>now()-timedelta(hours=1)))
    if count>=5:
        db.commit()
        raise HTTPException(429,"Submission limit reached. Please try again later.")
    volume=active_volume(db,journal);today=now().date();issue=automatic_issue(db,journal,volume,today)
    record=JournalArticle(journal_id=journal.id,issue_id=issue.id,submitter_name=submitter_name,submitter_email=submitter_email,title=data.title,authors=names,author_details=contacts,abstract=data.abstract,how_to_cite=data.how_to_cite,word_content=word,pdf_content=pdf,pdf_size=len(pdf) if pdf else 0,pdf_filename="manuscript.pdf" if pdf else None,status="Submitted",is_published=False,doi_metadata={"publication_date":today.isoformat(),"keywords":data.keywords,"creators":[{"name":a["name"],"affiliation":a["affiliation"],"orcid":""} for a in contacts]})
    db.add(record);db.flush();event(record,"Submitted","Website submission","Manuscript submitted through journal website")
    queue_authors(db,record,journal,"article_received","received")
    notify(db, editor, "New manuscript submission - " + journal.name, f"Article: {record.title}\nSubmitted by: {record.submitter_name} <{record.submitter_email}>\nAuthors: {', '.join(record.authors)}\n\n{record.abstract}", "/dashboard/articles")
    db.commit()
    try:
        send_manuscript_email(editor.email,journal.name,record,journal_description=(journal.journal_info or {}).get("description") or next((section.get("content","") for section in journal.template_layout["sections"] if section["type"]=="header"),""))
    except Exception:
        return {"message":"Your manuscript was received. The editor notification is pending.","reference":record.id}
    record.notification_sent=True
    db.commit()
    return {"message":"Your manuscript has been submitted to the editor.","reference":record.id}
