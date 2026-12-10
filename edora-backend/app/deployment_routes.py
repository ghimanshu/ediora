"""Deployment requests are immutable snapshots, never an automatic deployment."""
from datetime import datetime, timezone
from typing import Literal
from urllib.parse import urlsplit
from html import escape
from io import BytesIO
from zipfile import ZipFile, ZIP_DEFLATED
import logging
import mimetypes
import re
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from fastapi.responses import Response
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import select, func
from sqlalchemy.orm import Session as DBSession
from app.database import get_db
from app.models import JournalVolume, JournalDeployment, EditorJournal, EditorJournalPage, Editor, JournalIssue, JournalArticle, JournalEmailOutbox, now
from app.journal_routes import own_journal, editor_account, journal_output
from app.routes import current_admin
from app import routes
from app.website_export import build_website_zip
from app.journal_feed_routes import issue_conditions, serialize_issues, archived_condition
from app.config import settings
from app.notifications import notify
from app.email_templates import render_email
from app.journal_identity import journal_identity
from app.journal_schemas import JournalOutput

logger = logging.getLogger(__name__)

router=APIRouter(prefix="/api/v1")
class Confirmation(BaseModel):
    expected_updated_at: datetime
    expected_page_count: int = Field(ge=0,le=105)
    model_config=ConfigDict(extra="forbid")


def summary(row):
    return {"id":row.id,"version":row.version,"page_count":row.page_count,"requested_at":row.requested_at,"status":row.status,"deployed_at":row.deployed_at.replace(tzinfo=timezone.utc) if row.deployed_at and row.deployed_at.tzinfo is None else row.deployed_at,"live_url":row.live_url,"preview_path":f"/api/admin/deployments/{row.id}/site/index.html"}

def frozen_zip(db,journal,pages,editor):
    data=build_website_zip(journal,pages,editor.public_code,settings.frontend_url,editor.email)
    issues=db.scalars(select(JournalIssue).join(JournalVolume,JournalVolume.id==JournalIssue.volume_id).where(*issue_conditions(journal.id)).order_by(JournalVolume.published_at.desc().nullslast(),JournalVolume.id.desc(),JournalIssue.period_start.desc().nullslast(),JournalIssue.published_at.desc(),JournalIssue.id.desc())).all()
    archive_ids=set(db.scalars(select(JournalIssue.id).where(JournalIssue.journal_id==journal.id,archived_condition())).all())
    current=next((issue for issue in issues if issue.id not in archive_ids),None)
    archived=[issue for issue in issues if issue.id in archive_ids]
    extra={}
    def feed(selected):
        blocks=[]
        for issue in serialize_issues(db,selected):
            articles=[]
            for article in issue["articles"]:
                record=db.get(JournalArticle,article["id"])
                link=article["article_url"]
                if record.pdf_size:
                    link=f"articles/{record.id}.pdf"
                    extra[link]=record.pdf_content
                pdf=f'<a href="{escape(link,quote=True)}" target="_blank" rel="noopener noreferrer">PDF</a>' if link else ""
                doi_link=('<p><a href="'+escape(article['doi_url'],quote=True)+'">'+escape(article['doi_url'])+'</a></p>') if article.get('doi_url') else ''
                articles.append('<article class="journal-article-row"><div><h3>'+escape(article["title"])+ '</h3><p>'+escape(", ".join(article["authors"]))+'</p><p>'+escape(article["how_to_cite"] or "")+'</p>'+doi_link+'</div>'+pdf+'</article>')
            blocks.append('<section><h2>'+escape(issue["title"])+ ' <small>Vol. '+escape(issue["volume"])+ ' No. '+escape(issue["number"])+ '</small></h2><h3>Articles</h3>'+"".join(articles)+'</section>')
        return "".join(blocks) or '<p>No published volumes available in this version.</p>'
    feeds={"current":feed([current] if current else []),"archives":feed(archived)}
    from app.models import JournalAnnouncement
    stamp=now().date()
    announcements=db.scalars(select(JournalAnnouncement).where(JournalAnnouncement.journal_id==journal.id,JournalAnnouncement.start_date<=stamp,JournalAnnouncement.end_date>=stamp).order_by(JournalAnnouncement.start_date.desc(),JournalAnnouncement.id.desc())).all()
    announcement_html="".join('<article class="journal-announcement"><h2>'+escape(item.title)+'</h2><p>'+str(item.start_date)+' - '+str(item.end_date)+'</p>'+item.content_html+'</article>' for item in announcements) or '<p>No active announcements in this version.</p>'

    out=BytesIO()
    with ZipFile(BytesIO(data)) as source,ZipFile(out,"w",ZIP_DEFLATED) as target:
        root=journal.slug+"/"
        count=0
        for name in source.namelist():
            payload=source.read(name)
            if name.endswith('.js'): continue
            if name.endswith('.html'):
                if b'data-journal-feed="article"' in payload: continue
                count+=1
                html=payload.decode()
                html=re.sub(r'<script\b[^>]*>.*?</script>', '',html,flags=re.S)
                for kind,content in feeds.items():
                    html=re.sub(r'<section class="journal-live-feed" data-journal-feed="'+kind+r'"[^>]*>.*?</section>',lambda match:content,html,flags=re.S)
                html=re.sub(r'<section data-journal-announcements>.*?</section>',lambda match:announcement_html,html,flags=re.S)
                html=re.sub(r'<section data-journal-submission>.*?</section>','<p>Submission form is disabled in this saved deployment preview.</p>',html,flags=re.S)
                payload=html.encode()
            target.writestr(name[len(root):],payload)
        for name,payload in extra.items(): target.writestr(name,payload)
    return out.getvalue(),count

def notify_admin(email, journal_name, version, count, editor_name, journal_id, request_id, journal_description=""):
    try:
        routes.send_email(email,*render_email("deployment_requested",{"journal_description":journal_description,"journal_name":journal_name,"version":version,"page_count":count,"editor_name":editor_name,"review_url":f"{settings.frontend_url}/admin/editor-journals/{journal_id}"},journal_id=journal_id))
    except Exception:
        logger.warning("Deployment request %s saved; admin email delivery failed", request_id)

def notify_requester(email, journal_name, version, count, journal_id, journal_description=""):
    try:
        routes.send_email(email,*render_email("deployment_received",{"journal_description":journal_description,"journal_name":journal_name,"version":version,"page_count":count,"journal_url":f"{settings.frontend_url}/dashboard/journal/{journal_id}"},journal_id=journal_id))
    except Exception:
        logger.warning("Deployment requester email delivery failed for journal %s", journal_id)

@router.get("/editor/journal/deployments")
def editor_history(journal_id:int=Query(gt=0),editor:Editor=Depends(editor_account),db:DBSession=Depends(get_db)):
    journal=own_journal(db,editor.id,journal_id)
    return [summary(row) for row in db.scalars(select(JournalDeployment).where(JournalDeployment.journal_id==journal.id).order_by(JournalDeployment.version.desc()))]

@router.post("/editor/journal/deployments",status_code=201)
def request_deployment(data:Confirmation,background_tasks:BackgroundTasks,journal_id:int=Query(gt=0),editor:Editor=Depends(editor_account),db:DBSession=Depends(get_db)):
    journal=own_journal(db,editor.id,journal_id)
    if journal.status!="Published": raise HTTPException(409,"Publish the journal before requesting deployment")
    from app.journal_schemas import require_publishable_journal
    require_publishable_journal(journal)
    from app.editor_board import lock_journal_level,ensure_board_page
    lock_journal_level(journal);ensure_board_page(db,journal);db.flush()
    # Compare the displayed revision after locking the journal; never snapshot unseen edits.
    if journal.updated_at.replace(tzinfo=None)!=data.expected_updated_at.astimezone(timezone.utc).replace(tzinfo=None):
        raise HTTPException(409,"Journal changed; refresh and confirm the latest version")
    pages=db.scalars(select(EditorJournalPage).where(EditorJournalPage.journal_id==journal.id).order_by(EditorJournalPage.position)).all()
    try:
        archive,count=frozen_zip(db,journal,pages,editor)
    except ValueError as exc:
        raise HTTPException(422, str(exc))
    if count!=data.expected_page_count: raise HTTPException(409,"Page count changed; refresh and confirm again")
    version=(db.scalar(select(func.max(JournalDeployment.version)).where(JournalDeployment.journal_id==journal.id)) or 0)+1
    snapshot=JournalOutput.model_validate(journal_output(db,journal)).model_dump(mode="json")
    row=JournalDeployment(journal_id=journal.id,version=version,page_count=count,snapshot=snapshot,website_zip=archive)
    db.add(row)
    admins=db.scalars(select(Editor).where(Editor.role=="super_admin",Editor.is_active.is_(True))).all()
    for admin in admins:
        notify(db, admin, f"Deployment requested: {journal.name} V{version}", f"{editor.first_name} {editor.last_name} ({editor.email}) requested deployment with {count} live pages.", f"/admin/editor-journals/{journal.id}")
    notify(db, editor, f"Deployment request received: {journal.name} V{version}", f"Your request for V{version}, with {count} live pages, has been sent to the admin for review.", f"/dashboard/journal/{journal.id}")
    db.commit();db.refresh(row)
    # The stored request is the durable admin notification; mail is an additional alert.
    admins=db.scalars(select(Editor).where(Editor.role=="super_admin",Editor.is_active.is_(True))).all()
    for admin in admins:
        background_tasks.add_task(notify_admin, admin.email, journal.name, version, count,
                                  f"{editor.first_name} {editor.last_name} ({editor.email})", journal.id, row.id, journal_description=journal_identity(journal)["description"])
    background_tasks.add_task(notify_requester, editor.email, journal.name, version, count, journal.id, journal_description=journal_identity(journal)["description"])
    return summary(row)

@router.get("/admin/editor-journals/{journal_id}/deployments")
def admin_history(journal_id:int,admin:Editor=Depends(current_admin),db:DBSession=Depends(get_db)):
    if not db.get(EditorJournal,journal_id): raise HTTPException(404,"Journal not found")
    return [summary(row) for row in db.scalars(select(JournalDeployment).where(JournalDeployment.journal_id==journal_id).order_by(JournalDeployment.version.desc()))]

@router.get("/admin/deployments/{deployment_id}/site/{file_path:path}")
def preview_version(deployment_id:int,file_path:str,admin:Editor=Depends(current_admin),db:DBSession=Depends(get_db)):
    row=db.get(JournalDeployment,deployment_id)
    if not row: raise HTTPException(404,"Version not found")
    if not file_path or any(part in {"..","."} for part in file_path.split("/")): raise HTTPException(404,"File not found")
    with ZipFile(BytesIO(row.website_zip)) as archive:
        if file_path not in archive.namelist(): raise HTTPException(404,"File not found")
        payload=archive.read(file_path)
    content_type=mimetypes.guess_type(file_path)[0] or "application/octet-stream"
    return Response(payload,media_type=content_type,headers={"Cache-Control":"no-store","X-Content-Type-Options":"nosniff","Content-Security-Policy":"default-src 'none'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'self'; sandbox allow-same-origin allow-popups"})


class DeploymentStatusUpdate(BaseModel):
    status:Literal["Deployed"]
    live_url:str=Field(default="",max_length=1000)
    model_config=ConfigDict(extra="forbid",str_strip_whitespace=True)

    @field_validator("live_url")
    @classmethod
    def valid_live_url(cls,value):
        if not value: return value
        try:
            parsed=urlsplit(value)
            if parsed.scheme not in {"http","https"} or not parsed.hostname or parsed.username or parsed.password: raise ValueError("Enter an HTTP or HTTPS website URL")
            parsed.port
        except ValueError: raise ValueError("Enter a valid HTTP or HTTPS website URL")
        return value


@router.patch("/admin/deployments/{deployment_id}/status")
def mark_deployed(deployment_id:int,data:DeploymentStatusUpdate,admin:Editor=Depends(current_admin),db:DBSession=Depends(get_db)):
    row=db.scalar(select(JournalDeployment).where(JournalDeployment.id==deployment_id).with_for_update())
    if not row: raise HTTPException(404,"Deployment request not found")
    # A repeated click must not send duplicate notifications or change the completion audit.
    if row.status=="Deployed": return summary(row)
    journal=db.get(EditorJournal,row.journal_id)
    editor=db.get(Editor,journal.editor_id)
    row.status="Deployed";row.deployed_at=now();row.deployed_by=admin.id;row.live_url=data.live_url
    body=f"Your journal {journal.name} V{row.version} is deployed and live."
    if row.live_url: body+=" Website: "+row.live_url
    notify(db,editor,f"Journal deployed: {journal.name} V{row.version}",body,f"/dashboard/journal/{journal.id}")
    identity=journal_identity(journal)
    queued=set()
    for member in (journal.journal_info or {}).get("editorial_board",[]):
        recipient=str(member.get("official_email") or member.get("email") or "").strip().lower()
        if not recipient or recipient in queued: continue
        queued.add(recipient)
        name=(str(member.get("first_name") or "")+" "+str(member.get("last_name") or "")).strip() or member.get("name","")
        db.add(JournalEmailOutbox(journal_id=journal.id,recipient=recipient,template="journal_published",context={
            "member_name":name,"member_role":member.get("role","Editorial Board Member"),
            "journal_name":journal.name,"journal_description":identity["description"],
            "version":row.version,"page_count":row.page_count,
            "publication_details":f"Live website: {row.live_url}" if row.live_url else "The administrator did not provide a live website URL.",
        }))
    db.commit()
    return summary(row)
