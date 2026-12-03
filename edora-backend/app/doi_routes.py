from datetime import timedelta
from fastapi.responses import Response
from fastapi import APIRouter, Depends, HTTPException, Query, BackgroundTasks
from sqlalchemy import select, func
from sqlalchemy.orm import Session as DBSession
from app.database import get_db
from app.models import DoiActivity, ArticleDoiRequest, JournalArticle, EditorJournal, Editor, now
from app.routes import current_admin
from app.journal_routes import editor_account
from app.config import settings
from app.doi_schemas import InitiateDoi, ReconcileDoi, PublishDoi, CorrectDoi
from app.doi_service import metadata_for, create_request, public_summary, event, ACTIVE, TERMINAL, validate_snapshot, refresh_snapshot
from app.notifications import notify, notify_admins
from app import routes
from app.doi_audit import record as record_activity

router=APIRouter(prefix="/api/v1")

def send_alerts(recipients,subject,body):
    for email in recipients:
        try: routes.send_email(email,subject,body)
        except Exception: pass # Durable in-app notifications remain available.

def alert_request(db,row,tasks):
    article=db.get(JournalArticle,row.article_id);journal=db.get(EditorJournal,article.journal_id);owner=db.get(Editor,journal.editor_id)
    admins=db.scalars(select(Editor).where(Editor.role=="super_admin",Editor.is_active.is_(True))).all()
    tasks.add_task(send_alerts,[admin.email for admin in admins],"DOI registration requested",f'Article: {article.title}. Request #{row.id}. Review: {settings.frontend_url}/admin/doi-requests')
    tasks.add_task(send_alerts,[owner.email],"DOI request received",f'Your article "{article.title}" has a DOI request awaiting admin review. {settings.frontend_url}/dashboard/articles')

def own_article(db,editor,article_id):
    article=db.scalar(select(JournalArticle).join(EditorJournal,EditorJournal.id==JournalArticle.journal_id).where(JournalArticle.id==article_id,EditorJournal.editor_id==editor.id))
    if not article: raise HTTPException(404,"Article not found")
    return article

def get_request(db,request_id):
    candidate=db.get(ArticleDoiRequest,request_id)
    if not candidate: raise HTTPException(404,"DOI request not found")
    db.scalar(select(JournalArticle).where(JournalArticle.id==candidate.article_id).with_for_update())
    row=db.scalar(select(ArticleDoiRequest).where(ArticleDoiRequest.id==request_id).with_for_update().execution_options(populate_existing=True))
    if not row: raise HTTPException(404,"DOI request not found")
    if row.environment!=settings.zenodo_environment: raise HTTPException(409,"Use the matching Zenodo environment")
    if row.lease_until and row.lease_until.replace(tzinfo=None)>now().replace(tzinfo=None): raise HTTPException(409,"The background worker is already processing this request")
    return row

def admin_output(db,row):
    article=db.get(JournalArticle,row.article_id);journal=db.get(EditorJournal,article.journal_id);owner=db.get(Editor,journal.editor_id)
    return {"id":row.id,"article_id":article.id,"article_title":row.metadata_snapshot.get("title",article.title),"journal_name":journal.name,
        "editor_name":f"{owner.first_name} {owner.last_name}","editor_email":owner.email,"environment":row.environment,"status":row.status,
        "deposition_id":row.deposition_id,"doi":row.doi,"doi_url":row.doi_url or ("https://doi.org/"+row.doi if row.doi else None),"record_url":row.record_url,
        "last_http_status":row.last_http_status,"error_code":row.error_code,"error_message":row.error_message,"attempts":row.attempts,
        "next_check_at":row.next_check_at,"last_checked_at":row.last_checked_at,"created_at":row.created_at,"history":row.history,
        "metadata":row.metadata_snapshot,"provider":row.provider,"registration_agency":row.registration_agency,
        "article_version":row.article_version,"operation":row.operation,"source_fingerprint":row.source_fingerprint,"reserved_doi":row.reserved_doi,
        "prepared_sha256":row.prepared_sha256,"prepared_at":row.prepared_at,"prepared_by":row.prepared_by,
        "publish_approved_by":row.publish_approved_by,"published_at":row.published_at,"doi_verified_at":row.doi_verified_at,
        "verification_method":row.verification_method,"checkpoint":row.checkpoint,"record_id":row.record_id,
        "file_details":row.file_details,"provider_response":row.provider_response,"pdf_filename":row.pdf_filename,
        "prepared_size":len(row.prepared_pdf) if row.prepared_pdf else 0,"poll_interval_seconds":settings.zenodo_poll_interval_seconds}

@router.get("/editor/articles/{article_id}/doi-request")
def editor_request(article_id:int,editor:Editor=Depends(editor_account),db:DBSession=Depends(get_db)):
    own_article(db,editor,article_id)
    row=db.scalar(select(ArticleDoiRequest).where(ArticleDoiRequest.article_id==article_id,ArticleDoiRequest.environment==settings.zenodo_environment))
    return public_summary(row) if row else None

@router.post("/editor/articles/{article_id}/doi-request",status_code=201)
def request_doi(article_id:int,tasks:BackgroundTasks,editor:Editor=Depends(editor_account),db:DBSession=Depends(get_db)):
    row=create_request(db,own_article(db,editor,article_id),editor)
    # Request email is delivered by the durable outbox worker.
    return public_summary(row)

@router.get("/admin/doi-articles")
def doi_articles(search:str=Query("",max_length=200),offset:int=Query(0,ge=0),limit:int=Query(30,ge=1,le=100),admin:Editor=Depends(current_admin),db:DBSession=Depends(get_db)):
    filters=[]
    if search: filters.append(func.lower(JournalArticle.title).contains(search.lower(),autoescape=True))
    rows=db.scalars(select(JournalArticle).where(*filters).order_by(JournalArticle.id.desc()).offset(offset).limit(limit)).all()
    return [{"id":a.id,"title":a.title,"journal_name":db.get(EditorJournal,a.journal_id).name,"status":a.status,"doi":a.doi} for a in rows]

@router.post("/admin/doi-articles/{article_id}/request",status_code=201)
def admin_request(article_id:int,tasks:BackgroundTasks,admin:Editor=Depends(current_admin),db:DBSession=Depends(get_db)):
    article=db.get(JournalArticle,article_id)
    if not article: raise HTTPException(404,"Article not found")
    row=create_request(db,article,admin)
    # Request email is delivered by the durable outbox worker.
    return admin_output(db,row)

@router.get("/admin/doi-requests")
def requests(status:str=Query("",max_length=30),offset:int=Query(0,ge=0),limit:int=Query(30,ge=1,le=100),admin:Editor=Depends(current_admin),db:DBSession=Depends(get_db)):
    filters=[ArticleDoiRequest.status==status] if status else []
    rows=db.scalars(select(ArticleDoiRequest).where(*filters).order_by(ArticleDoiRequest.id.desc()).offset(offset).limit(limit)).all()
    return {"items":[admin_output(db,row) for row in rows],"total":db.scalar(select(func.count()).select_from(ArticleDoiRequest).where(*filters)),
        "environment":settings.zenodo_environment,"configured":bool(settings.zenodo_token.get_secret_value()),"poll_interval_seconds":settings.zenodo_poll_interval_seconds}

@router.post("/admin/doi-requests/{request_id}/prepare",status_code=202)
@router.post("/admin/doi-requests/{request_id}/initiate",status_code=202)
def initiate(request_id:int,data:InitiateDoi,admin:Editor=Depends(current_admin),db:DBSession=Depends(get_db)):
    row=get_request(db,request_id)
    if not data.confirm_publish: raise HTTPException(422,"Confirm preparation of the saved article on Zenodo")
    if row.status not in {"REQUESTED","INVALIDATED"}: raise HTTPException(409,"This request was already initiated; use resume for failed requests")
    if row.environment!=settings.zenodo_environment: raise HTTPException(409,"Switch to the matching Zenodo environment before processing this request")
    if not settings.zenodo_token.get_secret_value(): raise HTTPException(503,"ZENODO_TOKEN is not configured")
    if row.published_at or row.checkpoint in {"PUBLISHING","VERIFYING","ZENODO_PUBLISHED","CORRECTION_PUBLISHING","CORRECTION_VERIFYING"}:
        raise HTTPException(409,"Publication may already have succeeded. Check the saved record before preparing again.")
    if not row.deposition_id and any(item.get("status")=="CREATING" for item in row.history or []) and row.last_http_status not in {400,401,403,404,422}:
        raise HTTPException(409,"Creation outcome is unknown. Reconcile the existing remote draft first.")
    refresh_snapshot(db,row)
    row.prepared_by=admin.id
    event(row,"CREATED" if row.deposition_id else "QUEUED");row.next_check_at=now();record_activity(db,row,"ADMIN_INITIATE",actor_id=admin.id);db.commit()
    return admin_output(db,row)

@router.post("/admin/doi-requests/{request_id}/check",status_code=202)
def check(request_id:int,admin:Editor=Depends(current_admin),db:DBSession=Depends(get_db)):
    row=get_request(db,request_id)
    if row.status=="CANCELLED": raise HTTPException(409,"Request is cancelled")
    if not row.deposition_id: raise HTTPException(409,"No saved Zenodo draft yet; initiate or reconcile this request first")
    if row.lease_until and row.lease_until.replace(tzinfo=None)>now().replace(tzinfo=None): raise HTTPException(409,"A status check is already running")
    # Queue an authenticated read; never repeat a publish/create as a side effect of this button.
    row.manual_check=True;row.next_check_at=now();record_activity(db,row,"ADMIN_CHECK",actor_id=admin.id);db.commit()
    return admin_output(db,row)

@router.post("/admin/doi-requests/{request_id}/retry",status_code=202)
def retry(request_id:int,admin:Editor=Depends(current_admin),db:DBSession=Depends(get_db)):
    row=get_request(db,request_id)
    if row.status!="FAILED": raise HTTPException(409,"Only failed jobs can be resumed")
    if not row.deposition_id and any(item.get("status")=="CREATING" for item in (row.history or [])) and row.last_http_status not in {400,401,403,404,422}:
        raise HTTPException(409,"Reconcile the remote draft ID before resuming")
    if row.operation=="metadata_correction":
        event(row,"CORRECTION_VERIFYING" if row.checkpoint in {"CORRECTION_PUBLISHING","CORRECTION_VERIFYING"} else "CORRECTION_QUEUED")
    elif row.published_at or row.checkpoint in {"PUBLISHING","VERIFYING","ZENODO_PUBLISHED"}:
        event(row,"VERIFYING")
    else:
        refresh_snapshot(db,row)
        row.prepared_by=admin.id
        event(row,"CREATED" if row.deposition_id else "QUEUED")
    row.failures=0;row.next_check_at=now();record_activity(db,row,"ADMIN_RETRY",actor_id=admin.id);db.commit()
    return admin_output(db,row)

@router.post("/admin/doi-requests/{request_id}/reconcile",status_code=202)
def reconcile(request_id:int,data:ReconcileDoi,admin:Editor=Depends(current_admin),db:DBSession=Depends(get_db)):
    row=get_request(db,request_id)
    if row.status not in {"UNCERTAIN","FAILED"}: raise HTTPException(409,"Only unresolved jobs require reconciliation")
    row.deposition_id=data.deposition_id;row.bucket_url="";row.failures=0
    event(row,"CREATED");row.next_check_at=now();record_activity(db,row,"ADMIN_RECONCILE",actor_id=admin.id);db.commit()
    return admin_output(db,row)


@router.get("/admin/doi-requests/{request_id}/pdf")
def request_pdf(request_id:int,source:bool=False,admin:Editor=Depends(current_admin),db:DBSession=Depends(get_db)):
    row=db.get(ArticleDoiRequest,request_id)
    if not row: raise HTTPException(404,"DOI request not found")
    record_activity(db,row,"PDF_VIEWED",{"source":source,"sha256":row.pdf_sha256 if source else row.prepared_sha256 or row.pdf_sha256},actor_id=admin.id);db.commit()
    return Response(row.pdf_snapshot if source else row.prepared_pdf or row.pdf_snapshot,media_type="application/pdf",headers={"Content-Disposition":'inline; filename="approved-article.pdf"',"Cache-Control":"no-store","X-Content-Type-Options":"nosniff"})


@router.post("/admin/doi-requests/{request_id}/publish",status_code=202)
def publish(request_id:int,data:PublishDoi,admin:Editor=Depends(current_admin),db:DBSession=Depends(get_db)):
    row=get_request(db,request_id)
    if row.status!="READY_TO_PUBLISH": raise HTTPException(409,"Prepare and review this article first")
    if not data.confirm_publish: raise HTTPException(422,"Confirm public publication of the prepared PDF")
    validate_snapshot(db,row)
    if not row.prepared_pdf or data.prepared_sha256!=row.prepared_sha256 or data.source_fingerprint!=row.source_fingerprint:
        raise HTTPException(409,"The prepared version changed; reload and review the PDF again")
    row.publish_approved_by=admin.id
    event(row,"PUBLISH_QUEUED");row.next_check_at=now();record_activity(db,row,"ADMIN_PUBLISH",actor_id=admin.id);db.commit()
    return admin_output(db,row)


@router.post("/editor/articles/{article_id}/new-version",status_code=201)
def new_version(article_id:int,editor:Editor=Depends(editor_account),db:DBSession=Depends(get_db)):
    original=own_article(db,editor,article_id)
    original=db.scalar(select(JournalArticle).where(JournalArticle.id==original.id).with_for_update())
    parent=db.scalar(select(ArticleDoiRequest).where(ArticleDoiRequest.article_id==original.id,ArticleDoiRequest.environment==settings.zenodo_environment,ArticleDoiRequest.status.in_(["REGISTERED","SANDBOX_COMPLETE"])))
    if not parent: raise HTTPException(409,"Complete DOI registration before creating a scholarly version")
    if db.scalar(select(JournalArticle.id).where(JournalArticle.source_article_id==original.id)):
        raise HTTPException(409,"A next version already exists; edit that version instead")
    article=JournalArticle(journal_id=original.journal_id,issue_id=original.issue_id,title=original.title,
        authors=original.authors,abstract=original.abstract,how_to_cite=original.how_to_cite,status="UnPublished",is_published=False,
        doi_metadata={**original.doi_metadata,"rights_confirmed":False},pdf_size=0,
        source_article_id=original.id,article_version=original.article_version+1)
    db.add(article);db.flush();db.commit()
    return {"id":article.id,"article_version":article.article_version,"journal_id":article.journal_id}

@router.post("/admin/doi-requests/{request_id}/correct",status_code=202)
def correct(request_id:int,data:CorrectDoi,admin:Editor=Depends(current_admin),db:DBSession=Depends(get_db)):
    from types import SimpleNamespace
    from app.doi_service import queue_mail
    row=get_request(db,request_id)
    if row.status not in {"REGISTERED","SANDBOX_COMPLETE"}: raise HTTPException(409,"Only verified records can receive metadata corrections")
    if not data.confirm_publish: raise HTTPException(422,"Confirm publication of this metadata correction")
    article=db.get(JournalArticle,row.article_id)
    proposal=SimpleNamespace(**{column.name:getattr(article,column.name) for column in JournalArticle.__table__.columns});proposal.doi=None;proposal.title=data.title;proposal.abstract=data.abstract
    proposal.authors=[creator.name for creator in data.metadata.creators];proposal.doi_metadata=data.metadata.model_dump(mode="json")
    metadata=metadata_for(db,proposal)
    metadata["notes"]=row.metadata_snapshot["notes"]
    row.correction_payload={"metadata":metadata,"article_metadata":data.metadata.model_dump(mode="json"),"reason":data.reason,"approved_by":admin.id,"abstract":data.abstract}
    row.history=[*row.history,{"status":"CORRECTION_APPROVED","at":now().isoformat(),"actor":admin.id,"reason":data.reason,"previous_metadata":row.metadata_snapshot,"corrected_metadata":metadata}]
    row.doi_verified_at=None;row.operation="metadata_correction";event(row,"CORRECTION_QUEUED");row.next_check_at=now();record_activity(db,row,"ADMIN_CORRECT",actor_id=admin.id);db.commit()
    return admin_output(db,row)


@router.get("/admin/doi-requests/{request_id}/activities")
def activities(request_id:int,offset:int=Query(0,ge=0),limit:int=Query(20,ge=1,le=100),admin:Editor=Depends(current_admin),db:DBSession=Depends(get_db)):
    row=db.get(ArticleDoiRequest,request_id)
    if not row: raise HTTPException(404,"DOI request not found")
    filters=[DoiActivity.article_id==row.article_id]
    entries=db.scalars(select(DoiActivity).where(*filters).order_by(DoiActivity.id.desc()).offset(offset).limit(limit)).all()
    return {"article_id":row.article_id,"total":db.scalar(select(func.count()).select_from(DoiActivity).where(*filters)),
        "items":[{"id":entry.id,"request_id":entry.request_id,"article_id":entry.article_id,"actor_id":entry.actor_id,"operation":entry.operation,"correlation_id":entry.correlation_id,"details":entry.details,"created_at":entry.created_at} for entry in entries]}


@router.get("/admin/doi-requests/{request_id}")
def request_detail(request_id:int,admin:Editor=Depends(current_admin),db:DBSession=Depends(get_db)):
    row=db.get(ArticleDoiRequest,request_id)
    if not row: raise HTTPException(404,"DOI request not found")
    return {**admin_output(db,row),"current_environment":settings.zenodo_environment,"configured":bool(settings.zenodo_token.get_secret_value())}
