import hashlib
import secrets
import json
import re
import unicodedata
from html import escape
from datetime import datetime, timezone
from fastapi import HTTPException
from sqlalchemy import select
from app.models import ArticleDoiRequest, EditorJournal, JournalIssue, JournalVolume, Editor, now
from app.doi_schemas import DoiMetadata
from app.config import settings
from app.notifications import notify, notify_admins

ACTIVE={"QUEUED","CREATING","CREATED","UPLOADING","METADATA","DOI_RESERVED","PUBLISH_QUEUED","ZENODO_PUBLISHED","PUBLISHING","VERIFYING","CORRECTION_QUEUED","CORRECTION_EDITING","CORRECTION_METADATA","CORRECTION_PUBLISHING","CORRECTION_VERIFYING"}
TERMINAL={"REGISTERED","SANDBOX_COMPLETE","CANCELLED"}

def event(row,status,code="",message=""):
    row.status=status;row.error_code=code;row.error_message=message
    if status not in {"FAILED","UNCERTAIN","INVALIDATED"}: row.checkpoint=status
    row.updated_at=now()
    row.history=[*(row.history or []),{"status":status,"code":code,"at":now().isoformat()}]
    from sqlalchemy.orm import object_session
    from app.doi_audit import record
    session=object_session(row)
    if session is not None and row.id: record(session,row,"STATUS_CHANGE",{"status":status,"code":code,"message":message})

def editor_status(row):
    if not row: return "Not requested"
    if row.status=="REGISTERED": return "Registered"
    if row.status=="SANDBOX_COMPLETE": return "Test completed"
    if row.status=="READY_TO_PUBLISH": return "Prepared; awaiting admin publication approval"
    if row.status=="INVALIDATED": return "Article changed; preparation required"
    if row.status=="ZENODO_PUBLISHED": return "Published on Zenodo; verifying DOI"
    if row.status=="REQUESTED": return "Requested"
    if row.status in {"FAILED","UNCERTAIN"}: return "Needs admin attention"
    if row.status=="CANCELLED": return "Cancelled"
    return "Processing"

def public_summary(row):
    return {"id":row.id,"status":editor_status(row),"doi_url":"https://doi.org/"+row.doi if row.status=="REGISTERED" else None}

def metadata_for(db,article):
    journal=db.get(EditorJournal,article.journal_id)
    issue=db.get(JournalIssue,article.issue_id) if article.issue_id else None
    volume=db.get(JournalVolume,issue.volume_id) if issue else None
    info=DoiMetadata.model_validate(article.doi_metadata or {})
    errors=[]
    eligible=article.status=="Published" or (article.workflow_status=="Approved" and article.status=="Approved" and article.payment_verified_at is not None)
    if journal.status!="Published" or not eligible: errors.append("Publish the journal and approve payment for the article before requesting DOI")
    if not issue or not volume or not volume.is_published or not issue.is_published or not issue.published_at or issue.published_at.replace(tzinfo=None)>now().replace(tzinfo=None) or volume.published_at and volume.published_at.replace(tzinfo=None)>now().replace(tzinfo=None): errors.append("Assign a published or archived volume and issue with an effective publication date")
    if not article.pdf_size: errors.append("Upload the final PDF")
    if not article.abstract.strip(): errors.append("Add an abstract")
    if not info.publication_date: errors.append("Enter the article publication date")
    elif info.publication_date>datetime.now(timezone.utc).date(): errors.append("Publication date cannot be in the future")
    if not info.license: errors.append("Select a Zenodo license identifier")
    if len(info.creators)!=len(article.authors): errors.append("Provide a DOI creator for every author in the same order")
    def author_key(value):
        return sorted(re.findall(r"[^\W_]+",unicodedata.normalize("NFKC",value).casefold()))
    if len(info.creators)==len(article.authors) and any(author_key(c.name)!=author_key(a) for c,a in zip(info.creators,article.authors)):
        errors.append("DOI creators must match every article author in the same order; use full author names")
    if not info.rights_confirmed: errors.append("Confirm permission to deposit the final PDF under this license")
    if article.doi: errors.append("This article already has a registered DOI")
    if errors: raise HTTPException(422,"; ".join(errors))
    result={"upload_type":"publication","publication_type":"article","title":article.title,
        "description":"<p>"+escape(article.abstract).replace("\n","<br>")+"</p>","publication_date":info.publication_date.isoformat(),
        "creators":[{k:v for k,v in creator.model_dump().items() if v} for creator in info.creators],"access_right":"open",
        "license":info.license,"prereserve_doi":True,"journal_title":journal.name,
        "journal_volume":volume.volume,"journal_issue":issue.number,"journal_pages":info.journal_pages,"keywords":info.keywords}
    return result

def create_request(db,article,account):
    # Lock the parent article to serialize concurrent requests for this environment.
    from app.models import JournalArticle
    article=db.scalar(select(JournalArticle).where(JournalArticle.id==article.id).with_for_update())
    existing=db.scalar(select(ArticleDoiRequest).where(ArticleDoiRequest.article_id==article.id,ArticleDoiRequest.environment==settings.zenodo_environment))
    if existing: raise HTTPException(409,"A DOI request already exists for this article and environment")
    metadata=metadata_for(db,article)
    tracking=secrets.token_hex(16)
    metadata["notes"]="JournalSetu DOI request "+tracking
    row=ArticleDoiRequest(article_id=article.id,requested_by=account.id,environment=settings.zenodo_environment,
        metadata_snapshot=metadata,pdf_snapshot=article.pdf_content,pdf_sha256=hashlib.sha256(article.pdf_content).hexdigest(),tracking_key=tracking,article_version=article.article_version)
    if article.source_article_id:
        parent=db.scalar(select(ArticleDoiRequest).where(ArticleDoiRequest.article_id==article.source_article_id,ArticleDoiRequest.environment==settings.zenodo_environment,ArticleDoiRequest.status.in_(["REGISTERED","SANDBOX_COMPLETE"])))
        if not parent: raise HTTPException(409,"The preceding version must have a completed DOI registration in this environment")
        row.parent_request_id=parent.id
    row.source_fingerprint=fingerprint(metadata,article.pdf_content)
    event(row,"REQUESTED")
    db.add(row);db.flush()
    from app.doi_audit import record
    record(db,row,"REQUEST_CREATED",{"metadata":metadata,"source_pdf_sha256":row.pdf_sha256},actor_id=account.id)
    journal=db.get(EditorJournal,article.journal_id);owner=db.get(Editor,journal.editor_id)
    body=f'DOI registration requested for "{article.title}" in {journal.name}. Reference #{row.id}.'
    notify_admins(db,"DOI registration requested",body,"/admin/doi-requests")
    notify(db,owner,"DOI request received",body,"/dashboard/articles")
    queue_mail(db,db.scalars(select(Editor.email).where(Editor.role=="super_admin",Editor.is_active.is_(True))).all(),"DOI registration requested",body,template_name="doi_requested",template_context={"journal_id":journal.id,"article_title":article.title,"journal_name":journal.name,"request_id":row.id,"review_url":settings.frontend_url+"/admin/doi-requests"})
    db.commit()
    return row

def protect_article(db,article):
    if db.scalar(select(ArticleDoiRequest.id).where(ArticleDoiRequest.article_id==article.id,ArticleDoiRequest.status!="CANCELLED")):
        raise HTTPException(409,"This article has a DOI request. Preserve its registered or pending research record.")


def fingerprint(metadata,pdf):
    content={k:v for k,v in metadata.items() if k!="notes"}
    return hashlib.sha256(json.dumps(content,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()+hashlib.sha256(pdf).digest()).hexdigest()

def validate_snapshot(db,row):
    from app.models import JournalArticle
    article=db.scalar(select(JournalArticle).where(JournalArticle.id==row.article_id).with_for_update())
    metadata=metadata_for(db,article)
    if fingerprint(metadata,article.pdf_content)!=row.source_fingerprint:
        raise HTTPException(409,"Article or publication metadata changed. Prepare the current saved article again.")
    return article

def refresh_snapshot(db,row):
    from app.models import JournalArticle
    article=db.scalar(select(JournalArticle).where(JournalArticle.id==row.article_id).with_for_update())
    metadata=metadata_for(db,article)
    row.metadata_snapshot={**metadata,"notes":"JournalSetu DOI request "+row.tracking_key}
    row.pdf_snapshot=article.pdf_content
    row.pdf_sha256=hashlib.sha256(article.pdf_content).hexdigest()
    row.source_fingerprint=fingerprint(metadata,article.pdf_content)
    row.prepared_pdf=None;row.prepared_sha256="";row.prepared_at=None;row.publish_approved_by=None


def queue_mail(db,recipients,subject,body,*,template_name="",template_context=None):
    from app.models import DoiEmailOutbox
    template_context=dict(template_context or {})
    if template_context.get("journal_id"):
        from app.journal_identity import journal_identity
        journal=db.get(EditorJournal,template_context["journal_id"])
        if journal: template_context.update(journal_name=journal.name,journal_description=journal_identity(journal)["description"])
    for recipient in set(recipients): db.add(DoiEmailOutbox(recipient=recipient,subject=subject,body=body,template_name=template_name,template_context=template_context or {}))


def protect_related_publication(db,journal_id):
    from app.models import JournalArticle
    if db.scalar(select(ArticleDoiRequest.id).join(JournalArticle,JournalArticle.id==ArticleDoiRequest.article_id).where(JournalArticle.journal_id==journal_id,ArticleDoiRequest.status.in_([*ACTIVE,"UNCERTAIN"]))):
        raise HTTPException(409,"A DOI operation is processing this journal. Wait for completion before changing its publication metadata or volume assignments.")
