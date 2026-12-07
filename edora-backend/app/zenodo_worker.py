"""Durable Zenodo stages. Database transactions never span provider requests."""
import hashlib
import logging
import re
import secrets
import time
import uuid
from datetime import timedelta, datetime, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import urlsplit
import httpx
from fastapi import HTTPException
from sqlalchemy import select, or_
from app.database import SessionLocal
from app.config import settings
from app.models import ArticleDoiRequest, JournalArticle, EditorJournal, Editor, now
from app.doi_service import ACTIVE, event, validate_snapshot, queue_mail
from app.doi_pdf import prepare_pdf
from app.notifications import notify, notify_admins
from app import routes
from app.email_templates import render_email

logger=logging.getLogger(__name__)
ORIGINS={"production":"https://zenodo.org","sandbox":"https://sandbox.zenodo.org"}

class ProviderError(Exception):
    def __init__(self,code,http_status=None,details="",retry_after=None):
        self.code=code;self.http_status=http_status;self.details=details;self.retry_after=retry_after

class LeaseLost(Exception): pass

from app.doi_audit import sanitize, record as record_activity

class Zenodo:
    def __init__(self,environment,transport=None,before=None,after=None,started=None):
        self.origin=ORIGINS[environment];self.before=before;self.after=after;self.started=started
        self.client=httpx.Client(timeout=settings.zenodo_http_timeout_seconds,follow_redirects=False,transport=transport,
            headers={"Authorization":"Bearer "+settings.zenodo_token.get_secret_value(),"User-Agent":settings.zenodo_user_agent})
    def close(self): self.client.close()
    def url(self,path):
        target=path if path.startswith("https://") else self.origin+path
        parsed=urlsplit(target)
        if parsed.scheme!="https" or parsed.netloc!=urlsplit(self.origin).netloc or not parsed.path.startswith("/api/") or parsed.query or parsed.fragment:
            raise ProviderError("UNTRUSTED_PROVIDER_URL")
        return target
    def call(self,method,path,**kwargs):
        if self.before: self.before()
        target=self.url(path);stamp=time.monotonic()
        request_data=kwargs.get("json",kwargs.get("content"))
        context={"correlation_id":uuid.uuid4().hex,"request":sanitize(request_data),"provider_host":urlsplit(target).netloc,"authentication":"bearer","content_type":"application/json" if "json" in kwargs else kwargs.get("headers",{}).get("Content-Type")}
        if self.started: self.started(method,urlsplit(target).path,context)
        try: response=self.client.request(method,target,**kwargs)
        except httpx.HTTPError as exc:
            context.update(duration_ms=round((time.monotonic()-stamp)*1000),error_code="NETWORK_ERROR",exception_type=type(exc).__name__)
            if self.after: self.after(method,urlsplit(target).path,None,{"error":"NETWORK_ERROR"},context)
            raise ProviderError("NETWORK_ERROR")
        context.update(duration_ms=round((time.monotonic()-stamp)*1000),response_headers={k:response.headers[k] for k in ["content-type","retry-after","x-request-id","x-ratelimit-remaining","x-ratelimit-reset"] if k in response.headers})
        if self.after:
            try: payload=sanitize(response.json())
            except ValueError: payload={"content_type":response.headers.get("Content-Type",""),"text":sanitize(response.text)}
            self.after(method,urlsplit(target).path,response.status_code,payload,context)
        if response.status_code>=300:
            delay=None
            header=response.headers.get("Retry-After","")
            try: delay=max(0,int(header))
            except ValueError:
                try: delay=max(0,int((parsedate_to_datetime(header)-datetime.now(timezone.utc)).total_seconds()))
                except (ValueError,TypeError,OverflowError): pass
            try: details=str(sanitize(response.json().get("errors",response.json().get("message",""))))[:900]
            except (ValueError,AttributeError): details=""
            if response.status_code==403:
                details=(details+" " if details else "")+"Zenodo denied this operation. Check the matching production/sandbox account token, deposit:write and deposit:actions scopes, and account restrictions."
            raise ProviderError("ZENODO_HTTP_ERROR",response.status_code,details,delay)
        return response
    def pdf_matches(self,path,expected_hash,max_bytes):
        if self.before: self.before()
        target=self.url(path);stamp=time.monotonic();digest=hashlib.sha256();size=0;status=None;matches=False
        context={"correlation_id":uuid.uuid4().hex,"provider_host":urlsplit(target).netloc,"binary":True,"expected_sha256":expected_hash,"expected_bytes":max_bytes}
        if self.started: self.started("GET",urlsplit(target).path,context)
        try:
            with self.client.stream("GET",target) as response:
                status=response.status_code
                if status>=300: raise ProviderError("ZENODO_HTTP_ERROR",status)
                for chunk in response.iter_bytes():
                    size+=len(chunk)
                    if size>max_bytes: break
                    digest.update(chunk)
                matches=size==max_bytes and digest.hexdigest()==expected_hash
            return matches
        except httpx.HTTPError as exc:
            context.update(error_code="NETWORK_ERROR",exception_type=type(exc).__name__)
            raise ProviderError("NETWORK_ERROR")
        finally:
            context["duration_ms"]=round((time.monotonic()-stamp)*1000)
            if self.after: self.after("GET",urlsplit(target).path,status,{"bytes":size,"sha256":digest.hexdigest(),"matches_expected":matches},context)
    def json(self,method,path,**kwargs):
        response=self.call(method,path,**kwargs)
        try: data=response.json()
        except ValueError: raise ProviderError("INVALID_PROVIDER_JSON",response.status_code)
        if not isinstance(data,dict): raise ProviderError("INVALID_PROVIDER_JSON",response.status_code)
        return data,response.status_code
    def resolve(self,doi):
        # Resolver requests never include the Zenodo account credential.
        if self.before: self.before()
        stamp=time.monotonic();path="https://doi.org/"+doi;status=None
        context={"correlation_id":uuid.uuid4().hex,"provider_host":"doi.org","authentication":"none"}
        if self.started: self.started("GET",path,context)
        result={}
        try:
            with httpx.Client(timeout=settings.zenodo_http_timeout_seconds,follow_redirects=False) as client:
                response=client.get(path,headers={"User-Agent":settings.zenodo_user_agent})
            status=response.status_code;result={"location":response.headers.get("location","")}
            if status not in {200,301,302,303,307,308}: raise ProviderError("RESOLVER_PENDING",status)
            if response.is_redirect:
                location=urlsplit(response.headers.get("location",""))
                if location.scheme!="https" or location.netloc!=urlsplit(self.origin).netloc: raise ProviderError("RESOLVER_TARGET_MISMATCH")
        except httpx.HTTPError:
            result={"error":"RESOLVER_PENDING"};raise ProviderError("RESOLVER_PENDING")
        finally:
            context["duration_ms"]=round((time.monotonic()-stamp)*1000)
            if self.after: self.after("GET",path,status,result,context)

# Provider-specific operations are isolated here; registrations retain their provider.
PROVIDERS={"zenodo":Zenodo}

def transition(row,status):
    event(row,status);row.failures=0

def match_draft(row,data):
    metadata=data.get("metadata",{})
    if metadata.get("notes")!=row.metadata_snapshot["notes"] or metadata.get("title")!=row.metadata_snapshot["title"]: raise ProviderError("REMOTE_RECORD_MISMATCH")
    for key,value in row.metadata_snapshot.items():
        if key=="prereserve_doi" or value in ("",[],None): continue
        remote=metadata.get(key)
        if key=="license" and isinstance(remote,dict): remote=remote.get("id")
        if key=="creators":
            if len(remote or [])!=len(value) or any(any(actual.get(k)!=v for k,v in expected.items()) for actual,expected in zip(remote or [],value)):
                raise ProviderError("REMOTE_CREATORS_MISMATCH")
        elif remote!=value: raise ProviderError("REMOTE_METADATA_MISMATCH")

def published(data):
    if data.get("state")=="error": raise ProviderError("PROVIDER_PUBLICATION_ERROR")
    return data.get("submitted") is True and data.get("state")=="done"

def check_file(row,data,provider):
    bucket=data.get("links",{}).get("bucket") or row.bucket_url
    provider.url(bucket)
    if row.prepared_pdf and hashlib.sha256(row.prepared_pdf).hexdigest()!=row.prepared_sha256: raise ProviderError("INVALID_PREPARED_PDF_CHECKSUM")
    if not row.prepared_pdf or not any(f.get("filename")==row.pdf_filename for f in data.get("files",[])):
        raise ProviderError("REMOTE_FILE_MISSING")
    if not provider.pdf_matches(bucket+"/"+row.pdf_filename,row.prepared_sha256,len(row.prepared_pdf)): raise ProviderError("REMOTE_PDF_MISMATCH")

def verified(row,data,provider):
    match_draft(row,data)
    if not published(data): raise ProviderError("PUBLICATION_PENDING")
    doi=data.get("doi") or data.get("metadata",{}).get("doi")
    if not isinstance(doi,str) or not re.fullmatch(r"10\.\d{4,9}/[^\s<>]+",doi): raise ProviderError("MISSING_REGISTERED_DOI")
    if doi!=row.reserved_doi: raise ProviderError("REMOTE_DOI_MISMATCH")
    record_id=data.get("record_id")
    if not isinstance(record_id,int) or isinstance(record_id,bool) or record_id<=0: raise ProviderError("MISSING_RECORD_ID")
    links=data.get("links",{})
    record_url=data.get("record_url") or links.get("record_html")
    doi_url=data.get("doi_url") or links.get("doi")
    if not isinstance(record_url,str) or urlsplit(record_url).scheme!="https" or urlsplit(record_url).netloc!=urlsplit(provider.origin).netloc or urlsplit(record_url).query or urlsplit(record_url).fragment or not re.fullmatch(r"/records?/[1-9][0-9]*",urlsplit(record_url).path):
        raise ProviderError("UNTRUSTED_RECORD_URL")
    if doi_url!="https://doi.org/"+doi: raise ProviderError("UNTRUSTED_DOI_URL")
    row.doi=doi;row.doi_url=doi_url;row.record_id=record_id;row.record_url=record_url
    record,status=provider.json("GET",f"/api/records/{record_id}")
    record_doi=record.get("doi") or record.get("pids",{}).get("doi",{}).get("identifier")
    if record_doi!=doi or record.get("metadata",{}).get("title")!=row.metadata_snapshot["title"]: raise ProviderError("PUBLIC_RECORD_MISMATCH")
    check_file(row,data,provider)
    if settings.zenodo_verify_resolver and row.environment=="production": provider.resolve(doi)
    row.verification_method="resolver_and_zenodo" if settings.zenodo_verify_resolver and row.environment=="production" else "zenodo_api"
    row.doi_verified_at=now();row.last_http_status=status

def complete(db,row):
    article=db.get(JournalArticle,row.article_id);journal=db.get(EditorJournal,article.journal_id);owner=db.get(Editor,journal.editor_id)
    if row.environment=="production":
        if article.doi and article.doi!=row.doi: raise ProviderError("ARTICLE_ALREADY_HAS_DIFFERENT_DOI")
        if db.scalar(select(JournalArticle.id).where(JournalArticle.doi==row.doi,JournalArticle.id!=article.id)): raise ProviderError("REMOTE_DOI_ALREADY_ASSIGNED")
        article.doi=row.doi;article.doi_record_url=row.record_url;article.pdf_content=row.prepared_pdf
        article.pdf_size=len(row.prepared_pdf);article.pdf_filename=row.pdf_filename;article.updated_at=now();journal.updated_at=now()
    transition(row,"REGISTERED" if row.environment=="production" else "SANDBOX_COMPLETE")
    if row.operation=="metadata_correction":
        article.title=row.metadata_snapshot["title"]
        article.authors=[creator["name"] for creator in row.metadata_snapshot["creators"]]
        article.doi_metadata=row.correction_payload["article_metadata"]
        article.abstract=row.correction_payload.get("abstract",article.abstract)
        article.updated_at=now()
    label="DOI metadata corrected" if row.operation=="metadata_correction" else ("DOI registered" if row.environment=="production" else "DOI sandbox test completed")
    body=f'Article: {article.title}. '+(row.doi_url if row.environment=="production" else "This is a test record, not a production DOI.")
    notify(db,owner,label,body,"/dashboard/articles");notify_admins(db,label,body,"/admin/doi-requests")
    recipients=list(db.scalars(select(Editor.email).where(Editor.role=="super_admin",Editor.is_active.is_(True))).all())
    if row.environment=="production" and row.operation!="metadata_correction": recipients.append(owner.email)
    queue_mail(db,recipients,label,body,template_name="doi_corrected" if row.operation=="metadata_correction" else "doi_registered" if row.environment=="production" else "doi_sandbox_completed",template_context={"journal_id":article.journal_id,"article_title":article.title,"doi_url":row.doi_url,"record_url":row.record_url,"review_url":settings.frontend_url+"/admin/doi-requests"})
    return owner.email,label,body

def process_one(transport=None):
    stamp=now()
    with SessionLocal() as db:
        row=db.scalar(select(ArticleDoiRequest).where(ArticleDoiRequest.environment==settings.zenodo_environment,
            or_(ArticleDoiRequest.status.in_(ACTIVE),ArticleDoiRequest.manual_check.is_(True)),
            or_(ArticleDoiRequest.next_check_at.is_(None),ArticleDoiRequest.next_check_at<=stamp),
            or_(ArticleDoiRequest.lease_until.is_(None),ArticleDoiRequest.lease_until<=stamp)
        ).order_by(ArticleDoiRequest.id).with_for_update(skip_locked=True).limit(1))
        if not row: return False
        if row.status=="CREATING":
            event(row,"UNCERTAIN","CREATE_OUTCOME_UNKNOWN","Creation was interrupted. Reconcile the existing draft; do not create another deposit.")
            row.next_check_at=None;row.lease_until=None;row.lease_token="";db.commit();return True
        if row.status=="PUBLISHING": transition(row,"VERIFYING")
        if row.status=="CORRECTION_PUBLISHING": transition(row,"CORRECTION_VERIFYING")
        token=secrets.token_hex(16);row.lease_token=token;row.lease_until=stamp+timedelta(minutes=10)
        row.attempts+=1;request_id=row.id;db.commit()
        # Load deferred immutable bytes before detaching; no SQL transaction during HTTP.
        row.pdf_snapshot;row.prepared_pdf
        parent=db.get(ArticleDoiRequest,row.parent_request_id) if row.parent_request_id else None
        parent_id=parent.deposition_id if parent else None
        parent_notes=parent.metadata_snapshot.get("notes") if parent else None
        db.expunge(row)
    def save(finish=False,complete_record=False):
        nonlocal mail
        with SessionLocal() as db:
            current=db.scalar(select(ArticleDoiRequest).where(ArticleDoiRequest.id==request_id).with_for_update())
            if current.lease_token!=token: raise LeaseLost()
            for entry in row.history[len(current.history or []):]:
                if entry.get("code")!="PROVIDER_RESPONSE": record_activity(db,current,"WORKER_EVENT",entry)
            for column in ArticleDoiRequest.__table__.columns:
                if column.name!="id": setattr(current,column.name,getattr(row,column.name))
            if current.status=="READY_TO_PUBLISH" and current.prepared_at:
                # Completion of preparation is a separate, durable notification.
                if not any(item.get("code")=="PREPARATION_NOTIFIED" and item.get("hash")==current.prepared_sha256 for item in current.history):
                    article=db.get(JournalArticle,current.article_id);journal=db.get(EditorJournal,article.journal_id);owner=db.get(Editor,journal.editor_id)
                    subject="DOI prepared for admin review";body=f'Article: {article.title}. Request #{current.id}. The reserved DOI is not active yet.'
                    notify(db,owner,subject,body,"/dashboard/articles");notify_admins(db,subject,body,"/admin/doi-requests")
                    queue_mail(db,db.scalars(select(Editor.email).where(Editor.role=="super_admin",Editor.is_active.is_(True))).all(),subject,body,template_name="doi_prepared",template_context={"journal_id":article.journal_id,"article_title":article.title,"request_id":current.id,"reserved_doi":current.reserved_doi,"review_url":settings.frontend_url+"/admin/doi-requests"})
                    current.history=[*current.history,{"status":current.status,"code":"PREPARATION_NOTIFIED","hash":current.prepared_sha256,"at":now().isoformat()}]
                    row.history=current.history
            if complete_record:
                mail=complete(db,current)
                row.status=current.status;row.checkpoint=current.checkpoint;row.history=current.history
            if finish:
                current.lease_token="";current.lease_until=None
                if current.status in {"FAILED","UNCERTAIN","INVALIDATED"} and not manual:
                    notify_admins(db,"DOI registration needs attention",f"Request #{row.id}: {row.error_code}","/admin/doi-requests")
            db.commit()
    def heartbeat():
        with SessionLocal() as db:
            current=db.scalar(select(ArticleDoiRequest).where(ArticleDoiRequest.id==request_id).with_for_update())
            if current.lease_token!=token: raise LeaseLost()
            row.lease_until=now()+timedelta(minutes=10);current.lease_until=row.lease_until;db.commit()
    mail=None;manual=row.manual_check;was_complete=row.status in {"REGISTERED","SANDBOX_COMPLETE"};completion=False;delay=None
    def append_trace(operation,details,correlation_id=""):
        with SessionLocal() as db:
            current=db.scalar(select(ArticleDoiRequest).where(ArticleDoiRequest.id==request_id).with_for_update())
            if current.lease_token!=token: raise LeaseLost()
            record_activity(db,current,operation,details,correlation_id=correlation_id);db.commit()
    def started(method,path,context):
        append_trace("HTTP_REQUEST",{"method":method,"path":path,**context},context["correlation_id"])
    def audit(method,path,status,payload,context=None):
        context=context or {}
        append_trace("HTTP_RESPONSE",{"method":method,"path":path,"http_status":status,"response":payload,**context},context.get("correlation_id",""))
        row.history=[*row.history,{"status":row.status,"code":"PROVIDER_RESPONSE","at":now().isoformat(),"method":method,"path":path,"http_status":status}]
        if isinstance(payload,dict) and not context.get("binary"): row.provider_response=payload
        row.last_http_status=status;save()
    provider=PROVIDERS[row.provider](row.environment,transport,heartbeat,audit,started)
    path=f"/api/deposit/depositions/{row.deposition_id}"
    def fetch():
        data,code=provider.json("GET",path);row.provider_response=sanitize(data);row.last_http_status=code;return data
    try:
        if not settings.zenodo_token.get_secret_value(): raise ProviderError("TOKEN_NOT_CONFIGURED")
        if manual:
            data=fetch();match_draft(row,data);row.manual_check=False
            if published(data):
                row.published_at=row.published_at or now();verified(row,data,provider)
                completion=not was_complete
            row.error_code="";row.error_message="Provider state checked through authenticated Zenodo APIs."
        elif row.status=="QUEUED":
            with SessionLocal() as db: validate_snapshot(db,row)
            try:
                license_data,_=provider.json("GET","/api/vocabularies/licenses/"+row.metadata_snapshot["license"])
            except ProviderError as exc:
                if exc.http_status==404:
                    raise ProviderError("INVALID_LICENSE_ID",404,"License ID not found in the Zenodo license vocabulary. Correct the saved article license before preparing again.")
                raise
            if license_data.get("id")!=row.metadata_snapshot["license"]:
                raise ProviderError("INVALID_LICENSE_ID",details="Zenodo returned a different license identifier; check the saved article license.")
            event(row,"CREATING");save()
            if parent_id:
                parent_data,code=provider.json("POST",f"/api/deposit/depositions/{parent_id}/actions/newversion")
                latest=parent_data.get("links",{}).get("latest_draft","")
                provider.url(latest)
                if not re.fullmatch(r"/api/deposit/depositions/[1-9][0-9]*",urlsplit(latest).path): raise ProviderError("UNTRUSTED_PROVIDER_URL")
                # Persist the exact returned new-version ID before fetching its contents.
                row.deposition_id=int(urlsplit(latest).path.rsplit("/",1)[1]);transition(row,"CREATED");save()
                data,code=provider.json("GET",latest)
            else:
                data,code=provider.json("POST","/api/deposit/depositions",json={"metadata":row.metadata_snapshot})
            deposit_id=data.get("id")
            if not isinstance(deposit_id,int) or isinstance(deposit_id,bool) or deposit_id<=0: raise ProviderError("MISSING_DEPOSITION_ID")
            row.deposition_id=deposit_id;row.bucket_url=data.get("links",{}).get("bucket","")
            row.provider_response=sanitize(data);row.last_http_status=code;transition(row,"CREATED");save()
        elif row.status in {"CREATED","METADATA"}:
            with SessionLocal() as db: validate_snapshot(db,row)
            data=fetch()
            if published(data): transition(row,"VERIFYING")
            else:
                # Tracking marker must match even when replacing metadata after an explicit retry.
                if data.get("metadata",{}).get("notes") not in {row.metadata_snapshot["notes"],parent_notes} or not data.get("metadata",{}).get("notes"): raise ProviderError("REMOTE_RECORD_MISMATCH")
                data,code=provider.json("PUT",path,json={"metadata":row.metadata_snapshot})
                match_draft(row,data);row.last_http_status=code;row.provider_response=sanitize(data)
                reservation=data.get("metadata",{}).get("prereserve_doi",{})
                doi=reservation.get("doi") if isinstance(reservation,dict) else None
                if not isinstance(doi,str) or not re.fullmatch(r"10\.\d{4,9}/[^\s<>]+",doi): raise ProviderError("MISSING_RESERVED_DOI")
                if row.reserved_doi and row.reserved_doi!=doi: raise ProviderError("REMOTE_DOI_MISMATCH")
                row.reserved_doi=doi;row.bucket_url=data.get("links",{}).get("bucket") or row.bucket_url
                provider.url(row.bucket_url)
                transition(row,"DOI_RESERVED");save()
        elif row.status=="DOI_RESERVED":
            with SessionLocal() as db: validate_snapshot(db,row)
            if hashlib.sha256(row.pdf_snapshot).hexdigest()!=row.pdf_sha256: raise ProviderError("INVALID_SOURCE_PDF_CHECKSUM")
            try: row.prepared_pdf=prepare_pdf(row.pdf_snapshot,row.metadata_snapshot,row.reserved_doi)
            except Exception: raise ProviderError("INVALID_SOURCE_PDF",details="Upload a readable, unencrypted PDF and prepare again.")
            row.prepared_sha256=hashlib.sha256(row.prepared_pdf).hexdigest()
            transition(row,"UPLOADING");save()
        elif row.status=="UPLOADING":
            with SessionLocal() as db: validate_snapshot(db,row)
            data=fetch();match_draft(row,data)
            if published(data): transition(row,"VERIFYING")
            else:
                provider.url(row.bucket_url)
                existing=next((f for f in data.get("files",[]) if f.get("filename")==row.pdf_filename),None)
                same=existing and provider.pdf_matches(row.bucket_url+"/"+row.pdf_filename,row.prepared_sha256,len(row.prepared_pdf))
                if not same:
                    response=provider.call("PUT",row.bucket_url+"/"+row.pdf_filename,content=row.prepared_pdf,headers={"Content-Type":"application/octet-stream"})
                    row.last_http_status=response.status_code
                    try: row.file_details=sanitize(response.json())
                    except ValueError: raise ProviderError("INVALID_PROVIDER_JSON",response.status_code)
                data=fetch();match_draft(row,data);check_file(row,data,provider)
                row.prepared_at=now();transition(row,"READY_TO_PUBLISH")
        elif row.status=="PUBLISH_QUEUED":
            with SessionLocal() as db: validate_snapshot(db,row)
            if not row.publish_approved_by or not row.prepared_at: raise ProviderError("PUBLICATION_NOT_APPROVED")
            data=fetch();match_draft(row,data);check_file(row,data,provider)
            if not published(data):
                event(row,"PUBLISHING");save()
                response=provider.call("POST",path+"/actions/publish");row.last_http_status=response.status_code
            transition(row,"VERIFYING")
        elif row.status=="VERIFYING":
            data=fetch();match_draft(row,data)
            if published(data):
                row.published_at=row.published_at or now();transition(row,"ZENODO_PUBLISHED")
            else: raise ProviderError("PUBLICATION_PENDING")
        elif row.status in {"CORRECTION_QUEUED","CORRECTION_EDITING"}:
            data=fetch()
            if data.get("metadata",{}).get("notes")!=row.metadata_snapshot["notes"]: raise ProviderError("REMOTE_RECORD_MISMATCH")
            if published(data):
                event(row,"CORRECTION_EDITING");save()
                provider.json("POST",path+"/actions/edit")
            transition(row,"CORRECTION_METADATA")
        elif row.status=="CORRECTION_METADATA":
            data=fetch()
            if data.get("metadata",{}).get("notes")!=row.metadata_snapshot["notes"]: raise ProviderError("REMOTE_RECORD_MISMATCH")
            desired=row.correction_payload["metadata"]
            data,code=provider.json("PUT",path,json={"metadata":desired})
            row.metadata_snapshot=desired;match_draft(row,data);row.provider_response=sanitize(data)
            check_file(row,data,provider)
            event(row,"CORRECTION_PUBLISHING");save()
            provider.call("POST",path+"/actions/publish")
            transition(row,"CORRECTION_VERIFYING")
        elif row.status=="CORRECTION_VERIFYING":
            data=fetch();verified(row,data,provider);completion=True
        elif row.status=="ZENODO_PUBLISHED":
            data=fetch();verified(row,data,provider);completion=True
    except LeaseLost:
        provider.close();return True
    except HTTPException as exc:
        event(row,"INVALIDATED","ARTICLE_CHANGED",str(exc.detail))
    except ProviderError as exc:
        row.last_http_status=exc.http_status;row.failures+=1
        row.history=[*row.history,{"status":row.status,"code":exc.code,"at":now().isoformat(),"http_status":exc.http_status,"error":exc.details}]

        delay=max(settings.zenodo_poll_interval_seconds,min(settings.zenodo_max_backoff_seconds,settings.zenodo_poll_interval_seconds*2**min(row.failures-1,10)))
        if exc.retry_after is not None: delay=max(delay,min(exc.retry_after,86400))
        row.error_code=exc.code;row.error_message=exc.details or "Provider request could not be verified. Review the saved checkpoint."
        if manual and was_complete: pass
        elif row.status=="CREATING":
            definite=exc.http_status is not None and 400<=exc.http_status<500 and exc.http_status!=429
            event(row,"FAILED" if definite else "UNCERTAIN",exc.code,row.error_message)
        elif row.status in {"PUBLISHING","CORRECTION_PUBLISHING"}:
            transition(row,"CORRECTION_VERIFYING" if row.operation=="metadata_correction" else "VERIFYING");row.error_code=exc.code;row.error_message="Publication outcome uncertain; verifying the same deposition without repeating publication."
        elif exc.code.startswith(("REMOTE_","PUBLIC_RECORD_","UNTRUSTED_","MISSING_","INVALID_","PROVIDER_PUBLICATION_")) or exc.http_status in {400,401,403,415,422} or (exc.http_status==404 and row.status not in {"VERIFYING","ZENODO_PUBLISHED","CORRECTION_VERIFYING"}) or row.failures>=settings.zenodo_max_retries:
            event(row,"FAILED",exc.code,row.error_message)
    except Exception:
        logger.error("DOI worker interrupted for request %s",request_id)
        try: append_trace("WORKER_INTERRUPTED",{"message":"Processing stopped; durable checkpoint retained for recovery."})
        except Exception: pass
        # Keep durable create/publish intent if the local persistence step failed.
        provider.close();raise
    finally:
        provider.close()
    row.manual_check=False;row.last_checked_at=now()
    row.next_check_at=now()+timedelta(seconds=delay or settings.zenodo_poll_interval_seconds) if row.status in ACTIVE else None
    if completion: row.next_check_at=None
    try: save(finish=True,complete_record=completion)
    except LeaseLost: return True
    return True

def deliver_email():
    """At-least-once email delivery; claim and send outside the database transaction."""
    from app.models import DoiEmailOutbox
    with SessionLocal() as db:
        email=db.scalar(select(DoiEmailOutbox).where(DoiEmailOutbox.sent_at.is_(None),DoiEmailOutbox.next_attempt_at<=now()).order_by(DoiEmailOutbox.id).with_for_update(skip_locked=True).limit(1))
        if not email: return False
        recipient_account=db.scalar(select(Editor).where(Editor.email==email.recipient))
        if recipient_account and recipient_account.role=="editor" and not (email.template_name=="doi_registered" or (not email.template_name and email.subject=="DOI registered")):
            # Cancel older queued workflow mail as well as filtering newly queued recipients.
            db.delete(email);db.commit();return True
        email.attempts+=1;email.next_attempt_at=now()+timedelta(minutes=5)
        identifier=email.id;recipient=email.recipient;subject=email.subject;body=email.body;template_name=email.template_name;template_context=email.template_context;db.commit()
    try:
        subject,body=render_email(template_name or "legacy_doi",template_context if template_name else {"subject":subject,"body":body},journal_id=template_context.get("journal_id"))
        routes.send_email(recipient,subject,body)
    except Exception: return True
    with SessionLocal() as db:
        email=db.get(DoiEmailOutbox,identifier);email.sent_at=now();db.commit()
    return True

def main():
    while True:
        try:
            delivered=deliver_email()
            if not process_one() and not delivered: time.sleep(settings.zenodo_worker_tick_seconds)
        except Exception:
            logger.error("DOI queue cycle interrupted; durable intent retained for recovery")
            time.sleep(settings.zenodo_worker_tick_seconds)

if __name__=="__main__": main()
