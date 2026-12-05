"""Article management; canonical membership is article.issue_id, then issue.volume_id."""
from typing import Literal
import base64
import binascii
from datetime import datetime, date, time, timedelta, timezone
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from pydantic import BaseModel, ConfigDict, Field, AwareDatetime, field_validator, model_validator
from sqlalchemy import select, delete, func, or_, and_
from sqlalchemy.orm import Session as DBSession
from app.database import get_db
from app.doi_schemas import DoiMetadata
from app.models import ArticleDoiRequest, Editor, EditorJournal, JournalArticle, JournalIssue, JournalVolume, now
from app.journal_routes import editor_account, own_journal
from app.publication_hierarchy import journal_for,legacy_issue

router = APIRouter(prefix="/api/v1/editor")
MAX_PDF_BYTES = 10 * 1024 * 1024

class ArticleInput(BaseModel):
    doi_metadata: DoiMetadata = Field(default_factory=DoiMetadata)
    how_to_cite: str = Field(default="", max_length=2000)
    issue_id: int | None = Field(default=None,gt=0,strict=True)
    volume_id: int | None = Field(default=None, gt=0, strict=True)
    status: Literal["Submitted", "Rejected", "Accepted", "Approved", "Published", "UnPublished"] | None = None
    title: str = Field(min_length=1, max_length=300)
    authors: list[str] = Field(min_length=1, max_length=50)
    abstract: str = Field(default="", max_length=10000)
    is_published: bool = False
    pdf_base64: str | None = Field(default=None, max_length=13981020)
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    @field_validator("authors")
    @classmethod
    def author_names(cls, names):
        if any(not name.strip() or len(name.strip()) > 120 for name in names):
            raise ValueError("Each author needs a name of 1 to 120 characters")
        return [name.strip() for name in names]

class ArticleOutput(BaseModel):
    workflow_status: str = "Legacy"
    has_word: bool = False
    article_number: str = ""
    doi_status: str = "Not requested"
    citation_metadata: dict = {}
    article_version: int = 1
    source_article_id: int | None = None
    doi_metadata: DoiMetadata = Field(default_factory=DoiMetadata)
    doi: str | None = None
    doi_url: str | None = None
    how_to_cite: str
    status: Literal["Submitted", "Rejected", "Accepted", "Approved", "Published", "UnPublished"]
    submitter_name: str
    submitter_email: str
    notification_sent: bool
    journal_name: str
    created_at: datetime
    id: int
    journal_id: int
    title: str
    authors: list[str]
    abstract: str
    is_published: bool
    volume_id: int | None
    volume_title: str | None
    issue_id: int | None = None
    issue_title: str | None = None
    issue_number: str | None = None
    has_pdf: bool
    pdf_size: int

def article_output(db, article, journal_name=None):
    from app.citations import citation_metadata
    issue = db.get(JournalIssue, article.issue_id) if article.issue_id else None
    volume = db.get(JournalVolume,issue.volume_id) if issue else None
    from app.config import settings
    from app.doi_service import editor_status
    registration=db.scalar(select(ArticleDoiRequest).where(ArticleDoiRequest.article_id==article.id,ArticleDoiRequest.environment==settings.zenodo_environment).order_by(ArticleDoiRequest.id.desc()).limit(1))
    doi_status="Registered" if article.doi else editor_status(registration)
    return {"workflow_status":article.workflow_status,"has_word":bool(db.scalar(select(JournalArticle.word_content.is_not(None)).where(JournalArticle.id==article.id))),"article_number":article.article_number,"citation_metadata":citation_metadata(db,article),"doi_status":doi_status,"article_version":article.article_version,"source_article_id":article.source_article_id,"doi_metadata": article.doi_metadata or {}, "doi": article.doi, "doi_url": "https://doi.org/"+article.doi if article.doi else None, "status": article.status, "submitter_name": article.submitter_name, "submitter_email": article.submitter_email, "notification_sent": article.notification_sent, "journal_name": journal_name if journal_name is not None else db.get(EditorJournal, article.journal_id).name, "created_at": article.created_at, "id": article.id, "journal_id": article.journal_id, "title": article.title, "authors": article.authors,
            "how_to_cite": article.how_to_cite, "abstract": article.abstract, "is_published": article.is_published, "volume_id": volume.id if volume else None,"issue_id":article.issue_id,"issue_title":issue.title if issue else None,"issue_number":issue.number if issue else None,
            "volume_title": volume.title if volume else None, "has_pdf": article.pdf_size > 0, "pdf_size": article.pdf_size}

def find_article(db, journal_id, article_id):
    article = db.scalar(select(JournalArticle).where(JournalArticle.id == article_id, JournalArticle.journal_id == journal_id))
    if not article:
        raise HTTPException(404, "Article not found")
    return article

def require_payment_before_publication(article):
    if article.workflow_status not in {None,"Legacy","Approved","Published"}:
        raise HTTPException(409,"Accept the manuscript and verify APC payment before publishing")

def set_article_data(article, data, creating=False):
    if not creating and article.workflow_status in {"Accepted"}:
        raise HTTPException(409,"Complete payment review before editing this accepted manuscript")
    if not creating and article.workflow_status not in {None,"Legacy"} and data.authors!=article.authors:
        raise HTTPException(422,"Author names must match the submitted author contact details")
    if not creating and article.accepted_at and data.title!=article.title:
        raise HTTPException(409,"The accepted title is recorded in the acceptance letter and cannot be changed")
    if creating and not data.pdf_base64:
        raise HTTPException(422, "Upload a PDF for the new article")
    if data.pdf_base64 is not None:
        try:
            pdf = base64.b64decode(data.pdf_base64, validate=True)
        except (ValueError, binascii.Error):
            raise HTTPException(422, "Invalid PDF upload")
        if len(pdf) > MAX_PDF_BYTES:
            raise HTTPException(413, "PDF must not exceed 10 MB")
        if not pdf.startswith(b"%PDF-") or b"%%EOF" not in pdf[-2048:]:
            raise HTTPException(422, "Upload a valid PDF document")
        article.pdf_content = pdf
        article.pdf_filename = "article.pdf"
        article.pdf_size = len(pdf)
    status = data.status or ("Published" if data.is_published else "UnPublished")
    lifecycle=article.workflow_status not in {None,"Legacy"}
    if creating and status in {"Rejected","Accepted","Approved"}: raise HTTPException(422,"New articles must be Submitted")
    if lifecycle and status!=article.status and not (article.status in {"Approved","Published"} and status in {"Published","UnPublished"}): raise HTTPException(409,"Use the review and payment actions to change this article's stage")
    if lifecycle and status=="UnPublished": status="Approved"
    if lifecycle and status in {"Submitted","Rejected"}: raise HTTPException(409,"Use the manuscript editor to revise submitted or rejected articles")
    if status == "Published": require_payment_before_publication(article)
    if status == "Published" and not article.pdf_size:
        raise HTTPException(422, "Add a PDF before publishing this article")
    excluded = {"pdf_base64", "status", "is_published", "volume_id", "issue_id"}
    if "doi_metadata" not in data.model_fields_set:
        excluded.add("doi_metadata")
    if "how_to_cite" not in data.model_fields_set:
        excluded.add("how_to_cite")
    for key, value in data.model_dump(exclude=excluded).items():
        setattr(article, key, data.doi_metadata.model_dump(mode="json") if key=="doi_metadata" else value)
    article.status = status
    article.is_published = status == "Published"
    if lifecycle: article.workflow_status=status

def assign_article_issue(db,journal,article,data,automatic=False):
    if automatic and (({"volume_id","issue_id"}&data.model_fields_set) or ("doi_metadata" in data.model_fields_set and article.issue_id)):
        from app.automatic_issues import automatic_issue
        requested=db.get(JournalIssue,data.issue_id) if data.issue_id else (db.get(JournalIssue,article.issue_id) if article.issue_id and "volume_id" not in data.model_fields_set and "issue_id" not in data.model_fields_set else None)
        if data.issue_id and (not requested or requested.journal_id!=journal.id): raise HTTPException(404,"Issue not found in this journal")
        identifier=data.volume_id or (requested.volume_id if requested else None)
        parent=db.get(JournalVolume,identifier) if identifier else None
        if identifier and (not parent or parent.journal_id!=journal.id): raise HTTPException(404,"Volume not found in this journal")
        target=automatic_issue(db,journal,parent,(article.doi_metadata or {}).get("publication_date")) if parent else None
        if data.issue_id and (not target or data.issue_id!=target.id): raise HTTPException(422,"Issue is detected automatically from the journal frequency and article publication date")
        if article.issue_id!=(target.id if target else None):
            article.issue_id=target.id if target else None
            last=db.scalar(select(func.max(JournalArticle.position)).where(JournalArticle.issue_id==target.id)) if target else None
            article.position=last+1 if last is not None else 0
        return
    if "issue_id" in data.model_fields_set:
        target=db.get(JournalIssue,data.issue_id) if data.issue_id else None
        if data.issue_id and (not target or target.journal_id!=journal.id): raise HTTPException(404,"Issue not found in this journal")
        if target and data.volume_id and target.volume_id!=data.volume_id: raise HTTPException(422,"Selected issue does not belong to the selected volume")
    elif "volume_id" in data.model_fields_set:
        parent=db.get(JournalVolume,data.volume_id) if data.volume_id else None
        if data.volume_id and (not parent or parent.journal_id!=journal.id): raise HTTPException(404,"Volume not found in this journal")
        target=legacy_issue(db,parent) if parent else None
    else: return
    if article.issue_id==(target.id if target else None): return
    article.issue_id=target.id if target else None
    last=db.scalar(select(func.max(JournalArticle.position)).where(JournalArticle.issue_id==target.id)) if target else None
    article.position=last+1 if last is not None else 0


def created_range(column, date_from, date_to):
    if date_from and date_to and date_from > date_to:
        raise HTTPException(422, "Created from must not be later than created to")
    filters = []
    if date_from:
        filters.append(column >= datetime.combine(date_from, time.min, timezone.utc))
    if date_to:
        if date_to == date.max:
            filters.append(column <= datetime.combine(date_to, time.max, timezone.utc))
        else:
            filters.append(column < datetime.combine(date_to + timedelta(days=1), time.min, timezone.utc))
    return filters

@router.get("/articles", response_model=list[ArticleOutput])
def articles(journal_id: int | None = Query(None, gt=0), date_from: date | None = None, date_to: date | None = None,
             volume_id:int|None=Query(None,gt=0),issue_id:int|None=Query(None,gt=0),status_filter:str=Query("",alias="status"),search:str=Query("",max_length=200),
             editor: Editor = Depends(editor_account), db: DBSession = Depends(get_db)):
    filters = [*([EditorJournal.editor_id == editor.id] if editor.role!="super_admin" else []), *created_range(JournalArticle.created_at, date_from, date_to)]
    if journal_id is not None:
        journal_for(db, editor, journal_id)
        filters.append(JournalArticle.journal_id == journal_id)
    if volume_id is not None: filters.append(JournalArticle.issue_id.in_(select(JournalIssue.id).where(JournalIssue.volume_id==volume_id)))
    if issue_id is not None: filters.append(JournalArticle.issue_id==issue_id)
    if status_filter: filters.append(JournalArticle.status==status_filter)
    if search: filters.append(func.lower(JournalArticle.title).contains(search.lower(),autoescape=True))
    rows = db.execute(select(JournalArticle, EditorJournal.name).join(EditorJournal, EditorJournal.id == JournalArticle.journal_id).where(*filters).order_by(JournalArticle.created_at.desc(), JournalArticle.id.desc())).all()
    return [article_output(db, article, name) for article, name in rows]

@router.post("/articles", response_model=ArticleOutput, status_code=201)
def create_article(data: ArticleInput, journal_id: int = Query(gt=0), editor: Editor = Depends(editor_account), db: DBSession = Depends(get_db)):
    journal = journal_for(db, editor, journal_id)
    article = JournalArticle(journal_id=journal.id, issue_id=None, pdf_size=0)
    set_article_data(article, data, creating=True)
    assign_article_issue(db, journal, article, data,automatic=editor.role!="super_admin")
    db.add(article)
    journal.updated_at = now()
    db.commit()
    return article_output(db, article)

@router.patch("/articles/{article_id}", response_model=ArticleOutput)
def edit_article(article_id: int, data: ArticleInput, journal_id: int = Query(gt=0), editor: Editor = Depends(editor_account), db: DBSession = Depends(get_db)):
    journal = journal_for(db, editor, journal_id)
    article = find_article(db, journal.id, article_id)
    from app.doi_service import ACTIVE
    if article.doi or db.scalar(select(ArticleDoiRequest.id).where(ArticleDoiRequest.article_id==article.id,or_(ArticleDoiRequest.status.in_([*ACTIVE,"UNCERTAIN"]),and_(ArticleDoiRequest.status.in_(["FAILED","INVALIDATED"]),ArticleDoiRequest.checkpoint.in_(["PUBLISHING","VERIFYING","ZENODO_PUBLISHED","CORRECTION_PUBLISHING","CORRECTION_VERIFYING"]))))):
        raise HTTPException(409,"Article is queued, unresolved, or DOI-registered. Resolve the DOI request before changing its approved content.")
    set_article_data(article, data)
    assign_article_issue(db, journal, article, data,automatic=editor.role!="super_admin")
    from app.doi_service import event
    for request in db.scalars(select(ArticleDoiRequest).where(ArticleDoiRequest.article_id==article.id,ArticleDoiRequest.status.in_(["REQUESTED","READY_TO_PUBLISH","FAILED"]))):
        event(request,"INVALIDATED","ARTICLE_CHANGED","The saved article changed. Prepare and review it again.")
        request.next_check_at=None;request.publish_approved_by=None
    journal.updated_at = now()
    db.commit()
    return article_output(db, article)

@router.delete("/articles/{article_id}", status_code=204)
def delete_article(article_id: int, journal_id: int = Query(gt=0), editor: Editor = Depends(editor_account), db: DBSession = Depends(get_db)):
    journal = journal_for(db, editor, journal_id)
    from app.doi_service import protect_article
    article=find_article(db,journal.id,article_id)
    protect_article(db,article)
    db.delete(article)
    journal.updated_at = now()
    db.commit()


def pdf_response(article, inline=False):
    if not article.pdf_size or not article.pdf_content:
        raise HTTPException(404, "PDF not found")
    disposition = "inline" if inline else "attachment"
    return Response(article.pdf_content, media_type="application/pdf", headers={"Content-Disposition": f'{disposition}; filename="article-{article.id}.pdf"',
        "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"})

@router.get("/articles/{article_id}/pdf")
def private_pdf(article_id: int, journal_id: int = Query(gt=0), inline: bool = False, editor: Editor = Depends(editor_account), db: DBSession = Depends(get_db)):
    journal = journal_for(db, editor, journal_id)
    return pdf_response(find_article(db, journal.id, article_id), inline=inline)

class ArticleStatusUpdate(BaseModel):
    status: Literal["Published","UnPublished"]
    model_config=ConfigDict(extra="forbid")

@router.get("/articles/{article_id}",response_model=ArticleOutput)
def article_detail(article_id:int,editor:Editor=Depends(editor_account),db:DBSession=Depends(get_db)):
    article=db.scalar(select(JournalArticle).join(EditorJournal,EditorJournal.id==JournalArticle.journal_id).where(JournalArticle.id==article_id,*([EditorJournal.editor_id==editor.id] if editor.role!="super_admin" else [])))
    if not article: raise HTTPException(404,"Article not found")
    return article_output(db,article)

@router.patch("/articles/{article_id}/status",response_model=ArticleOutput)
def article_status(article_id:int,data:ArticleStatusUpdate,editor:Editor=Depends(editor_account),db:DBSession=Depends(get_db)):
    article=db.scalar(select(JournalArticle).join(EditorJournal,EditorJournal.id==JournalArticle.journal_id).where(JournalArticle.id==article_id,*([EditorJournal.editor_id==editor.id] if editor.role!="super_admin" else [])))
    if not article: raise HTTPException(404,"Article not found")
    journal=journal_for(db,editor,article.journal_id)
    from app.doi_service import ACTIVE,event
    article=db.scalar(select(JournalArticle).where(JournalArticle.id==article_id).with_for_update().execution_options(populate_existing=True))
    pending=db.scalars(select(ArticleDoiRequest).where(ArticleDoiRequest.article_id==article.id)).all()
    if any(row.manual_check or row.lease_until and row.lease_until.replace(tzinfo=None)>now().replace(tzinfo=None) or row.status in {*ACTIVE,"UNCERTAIN"} or row.status in {"FAILED","INVALIDATED"} and row.checkpoint in {"PUBLISHING","VERIFYING","ZENODO_PUBLISHED","CORRECTION_PUBLISHING","CORRECTION_VERIFYING"} for row in pending):
        raise HTTPException(409,"Wait until the DOI operation has completed before changing article visibility")
    if data.status=="Published": require_payment_before_publication(article)
    if data.status=="Published" and not article.pdf_size: raise HTTPException(422,"Add a PDF before publishing this article")
    target=data.status
    lifecycle=article.workflow_status!="Legacy"
    if lifecycle and data.status=="UnPublished":
        if article.status!="Published": raise HTTPException(409,"Only a published article can be unpublished")
        target="Approved"
    if lifecycle and data.status=="Published" and article.status not in {"Approved","Published"}: raise HTTPException(409,"Confirm payment before publishing")
    if article.status!=target:
        if lifecycle:
            from app.article_workflow import event as workflow_event
            workflow_event(article,target,editor.id,"Website publication status changed")
        article.status=target;article.is_published=data.status=="Published";article.updated_at=now();journal.updated_at=now()
        for row in pending:
            if row.status in {"REQUESTED","READY_TO_PUBLISH"}:
                event(row,"INVALIDATED","ARTICLE_STATUS_CHANGED","Article publication status changed. Prepare and review it again.")
                row.publish_approved_by=None;row.next_check_at=None
        db.commit()
    return article_output(db,article)
