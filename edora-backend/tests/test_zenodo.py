import json
from datetime import datetime, timedelta, timezone
import pytest
import httpx
from pydantic import SecretStr
from sqlalchemy import select
from test_api import complete_journal_info, setup, client, authenticate, auth_headers, SessionLocal
from app.config import settings
from app.models import ArticleDoiRequest, JournalArticle, Notification, Editor
from app.seed_admin import seed_admin
from app.zenodo_worker import process_one, Zenodo, ProviderError

from io import BytesIO
from reportlab.pdfgen import canvas
_buffer=BytesIO();_canvas=canvas.Canvas(_buffer);_canvas.drawString(40,700,"Approved research manuscript");_canvas.save()
PDF=_buffer.getvalue()

@pytest.fixture
def prepared(client,setup,monkeypatch):
    monkeypatch.setattr(settings,'zenodo_environment','sandbox')
    monkeypatch.setattr(settings,'zenodo_token',SecretStr('test-zenodo-token'))
    monkeypatch.setattr(settings,'super_admin_email','doi-admin@example.com')
    monkeypatch.setattr(settings,'super_admin_password','admin-password-1234')
    seed_admin()
    admin=auth_headers(client,client.post('/api/v1/auth/login',json={'email':settings.super_admin_email,'password':settings.super_admin_password}).json()['access_token'])
    editor=auth_headers(client,authenticate(client,setup))
    template=client.get('/api/v1/templates',headers=editor).json()[0]['id']
    journal=client.post('/api/v1/editor/journal',headers=editor,json={'name':'DOI journal','template_id':template,'new_pages':[{'title':'Home','slug':'home','content_html':'<p>Home</p>'}]}).json()
    complete_journal_info(client,editor,journal["id"])
    client.patch(f'/api/v1/editor/journal/status?journal_id={journal["id"]}',headers=editor,json={'status':'Published'})
    volume=client.post(f'/api/v1/editor/volumes?journal_id={journal["id"]}',headers=editor,json={'title':'One','volume':'1','status':'Published','published_at':(datetime.now(timezone.utc)-timedelta(days=2)).isoformat()}).json()
    import base64
    body={'title':'Approved research','authors':['Jain, Himanshu'],'abstract':'Approved abstract','status':'Published','volume_id':volume['id'],'pdf_base64':base64.b64encode(PDF).decode(),'doi_metadata':{'publication_date':(datetime.now(timezone.utc)-timedelta(days=1)).date().isoformat(),'license':'cc-by-4.0','creators':[{'name':'Jain, Himanshu','affiliation':'Institute','orcid':''}],'rights_confirmed':True}}
    response=client.post(f'/api/v1/editor/articles?journal_id={journal["id"]}',headers=editor,json=body)
    assert response.status_code==201,response.text
    return editor,admin,journal,response.json(),body

class FakeZenodo:
    def __init__(self,origin='https://sandbox.zenodo.org'):
        self.origin=origin;self.metadata={};self.submitted=False;self.pdf=None;self.calls=[];self.creates=0
    def handler(self,request):
        assert request.headers.get('Authorization')=='Bearer test-zenodo-token'
        path=request.url.path;method=request.method;self.calls.append((method,path))
        if path=='/api/vocabularies/licenses/cc-by-4.0': return httpx.Response(200,json={'id':'cc-by-4.0'})
        if path=='/api/deposit/depositions' and method=='POST':
            self.creates+=1;self.metadata=json.loads(request.content)['metadata'];return httpx.Response(201,json=self.deposit())
        if path=='/api/deposit/depositions/456' and method=='GET': return httpx.Response(200,json=self.deposit())
        if path=='/api/deposit/depositions/456' and method=='PUT':
            self.metadata=json.loads(request.content)['metadata'];return httpx.Response(200,json=self.deposit())
        if path=='/api/files/bucket/article.pdf' and method=='PUT':
            if request.headers.get('Content-Type')!='application/octet-stream': return httpx.Response(415,json={'message':'Expected application/octet-stream'})
            self.pdf=request.content;return httpx.Response(201,json={'size':len(self.pdf)})
        if path=='/api/files/bucket/article.pdf' and method=='GET': return httpx.Response(200,content=self.pdf)
        if path=='/api/deposit/depositions/456/actions/publish' and method=='POST':
            self.submitted=True;return httpx.Response(202,json=self.deposit())
        if path=='/api/records/456': return httpx.Response(200,json={'doi':'10.5072/zenodo.456','metadata':{'title':self.metadata['title']}})
        raise AssertionError('Unexpected provider request: '+method+' '+path)
    def deposit(self):
        return {'id':456,'record_id':456,'submitted':self.submitted,'doi':'10.5072/zenodo.456' if self.submitted else None,'state':'done' if self.submitted else 'unsubmitted','doi_url':'https://doi.org/10.5072/zenodo.456','record_url':self.origin+'/records/456','metadata':{**self.metadata,'prereserve_doi':{'doi':'10.5072/zenodo.456'}},'files':[{'filename':'article.pdf'}] if self.pdf else [],'links':{'bucket':self.origin+'/api/files/bucket'}}

def due(request_id):
    with SessionLocal() as db:
        row=db.get(ArticleDoiRequest,request_id);row.next_check_at=datetime.now(timezone.utc)-timedelta(seconds=1);db.commit()

def start(client,prepared):
    editor,admin,journal,article,body=prepared
    response=client.post(f'/api/v1/editor/articles/{article["id"]}/doi-request',headers=editor,json={})
    assert response.status_code==201,response.text
    request_id=response.json()['id']
    url=f'/api/v1/admin/doi-requests/{request_id}/initiate'
    assert client.post(url,headers=editor,json={'confirm_publish':True}).status_code==403
    assert client.post(url,headers=admin,json={'confirm_publish':False}).status_code==422
    assert client.post(url,headers=admin,json={'confirm_publish':True}).status_code==202
    assert client.post(url,headers=admin,json={'confirm_publish':True}).status_code==409
    return request_id

def prepare_only(request_id,transport):
    for _ in range(4): due(request_id);assert process_one(transport)
    with SessionLocal() as db:
        row=db.get(ArticleDoiRequest,request_id)
        assert row.status=="READY_TO_PUBLISH",(row.status,row.error_code,row.error_message)
        assert row.reserved_doi and row.prepared_at and row.prepared_sha256
    assert not process_one(transport) # preparation must stop before publication

def approve(client,prepared,request_id):
    with SessionLocal() as db:
        row=db.get(ArticleDoiRequest,request_id)
        body={"confirm_publish":True,"prepared_sha256":row.prepared_sha256,"source_fingerprint":row.source_fingerprint}
    assert client.post(f"/api/v1/admin/doi-requests/{request_id}/publish",headers=prepared[0],json=body).status_code==403
    response=client.post(f"/api/v1/admin/doi-requests/{request_id}/publish",headers=prepared[1],json=body)
    assert response.status_code==202,response.text
    assert client.post(f"/api/v1/admin/doi-requests/{request_id}/publish",headers=prepared[1],json=body).status_code==409

def finish(client,prepared,request_id,transport):
    prepare_only(request_id,transport);approve(client,prepared,request_id)
    for _ in range(3): due(request_id);assert process_one(transport)


def test_zenodo_queue_api_flow_and_sandbox_isolation(client,prepared,setup):
    editor,admin,journal,article,body=prepared
    request_id=start(client,prepared)
    assert client.get('/api/v1/admin/doi-requests',headers=editor).status_code==403
    summary=client.get(f'/api/v1/editor/articles/{article["id"]}/doi-request',headers=editor).json()
    assert set(summary)=={'id','status','doi_url'} and summary['status']=='Processing'
    assert client.post(f'/api/v1/editor/articles/{article["id"]}/doi-request',headers=editor,json={}).status_code==409
    assert client.delete(f'/api/v1/editor/articles/{article["id"]}?journal_id={journal["id"]}',headers=editor).status_code==409
    assert client.patch(f'/api/v1/editor/articles/{article["id"]}?journal_id={journal["id"]}',headers=editor,json={k:v for k,v in body.items() if k!='pdf_base64'}).status_code==409
    fake=FakeZenodo();transport=httpx.MockTransport(fake.handler)
    finish(client,prepared,request_id,transport)
    with SessionLocal() as db:
        row=db.get(ArticleDoiRequest,request_id)
        assert row.status=='SANDBOX_COMPLETE'
        assert db.get(JournalArticle,article['id']).doi is None
        assert row.last_http_status==200 and row.next_check_at is None
        assert row.metadata_snapshot['journal_title']=='DOI journal'
    assert fake.creates==1
    assert fake.calls.count(('POST','/api/deposit/depositions/456/actions/publish'))==1
    assert client.get(f'/api/v1/editor/articles/{article["id"]}/doi-request',headers=editor).json()['status']=='Test completed'
    from app.zenodo_worker import deliver_email
    while deliver_email(): pass
    assert any('DOI sandbox test completed' in message[1] for message in setup)

def test_metadata_eligibility_and_owner_isolation(client,prepared):
    editor,admin,journal,article,body=prepared
    with SessionLocal() as db:
        record=db.get(JournalArticle,article['id']);record.doi_metadata={};db.commit()
    response=client.post(f'/api/v1/admin/doi-articles/{article["id"]}/request',headers=admin,json={})
    assert response.status_code==422 and 'publication date' in response.json()['detail']
    assert client.post(f'/api/v1/editor/articles/{article["id"]}/doi-request',json={}).status_code==401
    wrong={**editor,'X-Editor-Code':'wrong123'}
    assert client.post(f'/api/v1/editor/articles/{article["id"]}/doi-request',headers=wrong,json={}).status_code==403
    invalid={**body,'doi_metadata':{**body['doi_metadata'],'creators':[{'name':'Jain, Himanshu','orcid':'0000-0000-0000-0000'}]}}
    assert client.patch(f'/api/v1/editor/articles/{article["id"]}?journal_id={journal["id"]}',headers=editor,json=invalid).status_code==422

def test_create_timeout_and_expired_lease_do_not_duplicate_deposits(client,prepared):
    request_id=start(client,prepared);fake=FakeZenodo()
    def timeout(request):
        if request.method=='POST' and request.url.path=='/api/deposit/depositions': raise httpx.ReadTimeout('timeout')
        return fake.handler(request)
    assert process_one(httpx.MockTransport(timeout))
    with SessionLocal() as db:
        row=db.get(ArticleDoiRequest,request_id);assert row.status=='UNCERTAIN';assert row.deposition_id is None
    assert not process_one(httpx.MockTransport(timeout))
    with SessionLocal() as db:
        row=db.get(ArticleDoiRequest,request_id);row.status='CREATING';row.next_check_at=datetime.now(timezone.utc)-timedelta(seconds=1);row.lease_until=datetime.now(timezone.utc)+timedelta(minutes=1);db.commit()
    assert not process_one(httpx.MockTransport(timeout))
    with SessionLocal() as db:
        row=db.get(ArticleDoiRequest,request_id);row.lease_until=datetime.now(timezone.utc)-timedelta(seconds=1);db.commit()
    assert process_one(httpx.MockTransport(timeout))
    with SessionLocal() as db: assert db.get(ArticleDoiRequest,request_id).status=='UNCERTAIN'

def test_manual_check_is_read_only_and_foreign_urls_are_blocked(client,prepared):
    editor,admin,*_=prepared
    request_id=start(client,prepared);fake=FakeZenodo();transport=httpx.MockTransport(fake.handler)
    process_one(transport)
    assert client.post(f'/api/v1/admin/doi-requests/{request_id}/check',headers=admin,json={}).status_code==202
    before=len(fake.calls)
    assert process_one(transport)
    assert all(method=='GET' for method,path in fake.calls[before:])
    with SessionLocal() as db: assert db.get(ArticleDoiRequest,request_id).status=='CREATED'
    provider=Zenodo('sandbox',transport)
    for url in ['https://evil.example/api/files/x','https://sandbox.zenodo.org.evil.example/api/x','http://sandbox.zenodo.org/api/x','https://sandbox.zenodo.org/api/x?access_token=oops']:
        with pytest.raises(ProviderError): provider.url(url)
    provider.close()

def test_remote_snapshot_mismatch_stops_publication(client,prepared):
    request_id=start(client,prepared);fake=FakeZenodo();transport=httpx.MockTransport(fake.handler)
    prepare_only(request_id,transport);fake.metadata['title']='Wrong article';approve(client,prepared,request_id);due(request_id);process_one(transport)
    with SessionLocal() as db:
        row=db.get(ArticleDoiRequest,request_id);assert row.status=='FAILED' and row.error_code=='REMOTE_RECORD_MISMATCH'
    assert not fake.submitted


def test_production_completion_attaches_doi_and_recheck_is_read_only(client,prepared,monkeypatch):
    editor,admin,journal,article,body=prepared
    monkeypatch.setattr(settings,'zenodo_environment','production')
    request_id=start(client,prepared)
    fake=FakeZenodo('https://zenodo.org');transport=httpx.MockTransport(fake.handler)
    finish(client,prepared,request_id,transport)
    with SessionLocal() as db:
        row=db.get(ArticleDoiRequest,request_id)
        assert row.status=='REGISTERED'
        assert db.get(JournalArticle,article['id']).doi==row.doi
        count=len(db.scalars(select(Notification)).all())
    assert client.get(f'/api/v1/admin/doi-requests/{request_id}/pdf?source=true',headers=admin).content==PDF
    assert client.get(f'/api/v1/admin/doi-requests/{request_id}/pdf',headers=editor).status_code==403
    before=len(fake.calls)
    assert client.post(f'/api/v1/admin/doi-requests/{request_id}/check',headers=admin,json={}).status_code==202
    assert process_one(transport)
    assert all(method=='GET' for method,path in fake.calls[before:])
    with SessionLocal() as db:
        assert len(db.scalars(select(Notification)).all())==count
        assert db.get(ArticleDoiRequest,request_id).status=='REGISTERED'
    output=client.get('/api/v1/editor/articles',headers=editor).json()[0]
    assert output['doi_url'].startswith('https://doi.org/')


def test_publish_timeout_reconciles_without_second_publish(client,prepared):
    request_id=start(client,prepared);fake=FakeZenodo()
    def ambiguous_publish(request):
        response=fake.handler(request)
        if request.url.path.endswith('/actions/publish'): raise httpx.ReadTimeout('publication receipt lost')
        return response
    transport=httpx.MockTransport(ambiguous_publish)
    finish(client,prepared,request_id,transport)
    with SessionLocal() as db: assert db.get(ArticleDoiRequest,request_id).status=='SANDBOX_COMPLETE'
    assert fake.calls.count(('POST','/api/deposit/depositions/456/actions/publish'))==1


def test_changed_remote_pdf_never_publishes(client,prepared):
    request_id=start(client,prepared);fake=FakeZenodo();transport=httpx.MockTransport(fake.handler)
    prepare_only(request_id,transport);approve(client,prepared,request_id)
    fake.pdf=PDF
    due(request_id);assert process_one(transport)
    with SessionLocal() as db:
        row=db.get(ArticleDoiRequest,request_id)
        assert row.status=="FAILED" and row.error_code=="REMOTE_PDF_MISMATCH"
    assert not fake.submitted

def test_delayed_public_record_retries_same_deposition(client,prepared):
    request_id=start(client,prepared);fake=FakeZenodo();missing=[True]
    def handler(request):
        if request.url.path=="/api/records/456" and missing[0]: return httpx.Response(404,json={"message":"propagating"})
        return fake.handler(request)
    transport=httpx.MockTransport(handler)
    finish(client,prepared,request_id,transport)
    with SessionLocal() as db:
        row=db.get(ArticleDoiRequest,request_id)
        assert row.status=="ZENODO_PUBLISHED" and row.next_check_at and row.published_at and not row.doi_verified_at
    missing[0]=False;due(request_id);assert process_one(transport)
    with SessionLocal() as db: assert db.get(ArticleDoiRequest,request_id).status=="SANDBOX_COMPLETE"
    assert fake.creates==1

def test_error_state_not_success(client,prepared):
    request_id=start(client,prepared);fake=FakeZenodo()
    def handler(request):
        response=fake.handler(request)
        if request.method=="GET" and request.url.path=="/api/deposit/depositions/456" and fake.submitted:
            data=response.json();data["state"]="error";return httpx.Response(200,json=data)
        return response
    transport=httpx.MockTransport(handler);prepare_only(request_id,transport);approve(client,prepared,request_id)
    for _ in range(2): due(request_id);process_one(transport)
    with SessionLocal() as db:
        row=db.get(ArticleDoiRequest,request_id)
        assert row.status=="FAILED" and row.error_code=="PROVIDER_PUBLICATION_ERROR"

def test_unrelated_creator_rejected(client,prepared):
    editor,admin,journal,article,body=prepared
    body["doi_metadata"]["creators"]=[{"name":"Unrelated Person"}]
    assert client.patch(f'/api/v1/editor/articles/{article["id"]}?journal_id={journal["id"]}',headers=editor,json=body).status_code==200
    response=client.post(f'/api/v1/editor/articles/{article["id"]}/doi-request',headers=editor,json={})
    assert response.status_code==422 and "match every article author" in response.text

def test_preparation_refreshes_requested_article_and_rights(client,prepared):
    editor,admin,journal,article,body=prepared
    request_id=client.post(f'/api/v1/editor/articles/{article["id"]}/doi-request',headers=editor,json={}).json()["id"]
    body["title"]="Updated title";body["doi_metadata"]["rights_confirmed"]=False
    assert client.patch(f'/api/v1/editor/articles/{article["id"]}?journal_id={journal["id"]}',headers=editor,json=body).status_code==200
    assert client.post(f'/api/v1/admin/doi-requests/{request_id}/prepare',headers=admin,json={"confirm_publish":True}).status_code==422
    body["doi_metadata"]["rights_confirmed"]=True
    assert client.patch(f'/api/v1/editor/articles/{article["id"]}?journal_id={journal["id"]}',headers=editor,json=body).status_code==200
    response=client.post(f'/api/v1/admin/doi-requests/{request_id}/prepare',headers=admin,json={"confirm_publish":True})
    assert response.status_code==202 and response.json()["metadata"]["title"]=="Updated title"

def test_prepared_pdf_contains_doi_and_stale_approval_rejected(client,prepared):
    from pypdf import PdfReader
    request_id=start(client,prepared);fake=FakeZenodo();transport=httpx.MockTransport(fake.handler)
    prepare_only(request_id,transport)
    pdf=client.get(f'/api/v1/admin/doi-requests/{request_id}/pdf',headers=prepared[1])
    reader=PdfReader(BytesIO(pdf.content));assert len(reader.pages)==2
    assert "https://doi.org/10.5072/zenodo.456" in reader.pages[-1].extract_text()
    with SessionLocal() as db:
        row=db.get(ArticleDoiRequest,request_id)
        body={"confirm_publish":True,"prepared_sha256":row.prepared_sha256,"source_fingerprint":row.source_fingerprint}
        article=db.get(JournalArticle,row.article_id);article.title="Changed after preparation";db.commit()
    assert client.post(f'/api/v1/admin/doi-requests/{request_id}/publish',headers=prepared[1],json=body).status_code==409
    assert not fake.submitted

def test_retry_after_and_field_errors_are_retained(client,prepared):
    request_id=start(client,prepared)
    def handler(request): return httpx.Response(429,headers={"Retry-After":"600"},json={"errors":[{"field":"license","message":"try later"}]})
    assert process_one(httpx.MockTransport(handler))
    with SessionLocal() as db:
        row=db.get(ArticleDoiRequest,request_id)
        assert row.status=="QUEUED" and row.attempts==1 and "license" in row.error_message
        assert (row.next_check_at.replace(tzinfo=timezone.utc)-datetime.now(timezone.utc)).total_seconds()>590


def test_metadata_correction_keeps_doi_and_pdf(client,prepared,monkeypatch):
    monkeypatch.setattr(settings,"zenodo_environment","production")
    request_id=start(client,prepared);fake=FakeZenodo("https://zenodo.org");base=fake.handler
    def handler(request):
        if request.url.path.endswith("/actions/edit"):
            fake.submitted=False;return httpx.Response(201,json=fake.deposit())
        return base(request)
    transport=httpx.MockTransport(handler);finish(client,prepared,request_id,transport)
    old_pdf=fake.pdf
    editor,admin,journal,article,body=prepared
    payload={"confirm_publish":True,"title":"Corrected research title","abstract":"Corrected descriptive abstract","metadata":body["doi_metadata"],"reason":"Correct the article descriptive metadata"}
    response=client.post(f"/api/v1/admin/doi-requests/{request_id}/correct",headers=admin,json=payload)
    assert response.status_code==202,response.text
    with SessionLocal() as db: assert db.get(JournalArticle,article["id"]).title=="Approved research"
    for _ in range(3): due(request_id);assert process_one(transport)
    with SessionLocal() as db:
        row=db.get(ArticleDoiRequest,request_id);record=db.get(JournalArticle,article["id"])
        assert row.status=="REGISTERED",(row.status,row.error_code)
        assert record.doi=="10.5072/zenodo.456" and record.title==payload["title"] and record.abstract==payload["abstract"]
        assert row.correction_payload["reason"]==payload["reason"]
        assert any(entry.get("previous_metadata",{}).get("title")=="Approved research" for entry in row.history)
    assert fake.creates==1 and fake.pdf==old_pdf

def test_new_article_version_retains_previous_record(client,prepared):
    request_id=start(client,prepared);fake=FakeZenodo();transport=httpx.MockTransport(fake.handler)
    finish(client,prepared,request_id,transport)
    editor,admin,journal,article,body=prepared
    url=f'/api/v1/editor/articles/{article["id"]}/new-version'
    response=client.post(url,headers=editor,json={});assert response.status_code==201,response.text
    assert response.json()["article_version"]==2
    assert client.post(url,headers=editor,json={}).status_code==409
    with SessionLocal() as db:
        old=db.get(JournalArticle,article["id"]);new=db.get(JournalArticle,response.json()["id"])
        assert old.pdf_content==PDF and new.pdf_size==0 and not new.doi and new.source_article_id==old.id
        assert new.doi_metadata["rights_confirmed"] is False
    new_id=response.json()["id"]
    assert client.patch(f'/api/v1/editor/articles/{new_id}?journal_id={journal["id"]}',headers=editor,json=body).status_code==200
    response=client.post(f'/api/v1/editor/articles/{new_id}/doi-request',headers=editor,json={})
    assert response.status_code==201,response.text
    with SessionLocal() as db:
        row=db.get(ArticleDoiRequest,response.json()["id"])
        assert row.article_version==2 and row.parent_request_id==request_id

def test_retry_corrects_existing_unpublished_deposit(client,prepared):
    request_id=start(client,prepared);fake=FakeZenodo();transport=httpx.MockTransport(fake.handler)
    assert process_one(transport)
    with SessionLocal() as db:
        row=db.get(ArticleDoiRequest,request_id);row.status="FAILED";row.error_code="VALIDATION_ERROR";db.commit()
    editor,admin,journal,article,body=prepared;body["title"]="Corrected before publishing"
    assert client.patch(f'/api/v1/editor/articles/{article["id"]}?journal_id={journal["id"]}',headers=editor,json=body).status_code==200
    # Editing invalidates the snapshot; preparation explicitly refreshes the same draft.
    response=client.post(f'/api/v1/admin/doi-requests/{request_id}/prepare',headers=admin,json={"confirm_publish":True})
    assert response.status_code==202,response.text
    for _ in range(3): due(request_id);assert process_one(transport)
    with SessionLocal() as db:
        row=db.get(ArticleDoiRequest,request_id);assert row.status=="READY_TO_PUBLISH" and row.metadata_snapshot["title"]==body["title"]
    assert fake.metadata["title"]==body["title"] and fake.creates==1 and not fake.submitted

def test_worker_fencing_prevents_stale_worker_writes(client,prepared):
    request_id=start(client,prepared);fake=FakeZenodo()
    def steal(request):
        response=fake.handler(request)
        if request.url.path.startswith("/api/vocabularies/licenses/"):
            with SessionLocal() as db:
                row=db.get(ArticleDoiRequest,request_id);row.lease_token="different-worker";db.commit()
        return response
    assert process_one(httpx.MockTransport(steal))
    assert fake.creates==0
    with SessionLocal() as db: assert db.get(ArticleDoiRequest,request_id).lease_token=="different-worker"


def test_new_version_uses_returned_latest_draft_not_new_deposition(client,prepared):
    request_id=start(client,prepared);original=FakeZenodo();transport=httpx.MockTransport(original.handler)
    finish(client,prepared,request_id,transport)
    editor,admin,journal,article,body=prepared
    new_id=client.post(f'/api/v1/editor/articles/{article["id"]}/new-version',headers=editor,json={}).json()["id"]
    body["title"]="Second scholarly version"
    assert client.patch(f'/api/v1/editor/articles/{new_id}?journal_id={journal["id"]}',headers=editor,json=body).status_code==200
    new_request=client.post(f'/api/v1/editor/articles/{new_id}/doi-request',headers=editor,json={}).json()["id"]
    assert client.post(f'/api/v1/admin/doi-requests/{new_request}/prepare',headers=admin,json={"confirm_publish":True}).status_code==202
    revised=FakeZenodo();revised.metadata=dict(original.metadata);revised.pdf=original.pdf
    calls=[]
    def handler(request):
        calls.append((request.method,request.url.path))
        if request.url.path.endswith("/actions/newversion"):
            data=original.deposit();data["links"]["latest_draft"]="https://sandbox.zenodo.org/api/deposit/depositions/789"
            return httpx.Response(201,json=data)
        if request.url.path.startswith("/api/vocabularies/licenses/"): return original.handler(request)
        new_path=request.url.path.replace("/789","/456").replace("/bucket2","/bucket")
        rewritten=httpx.Request(request.method,"https://sandbox.zenodo.org"+new_path,headers=request.headers,content=request.content)
        response=revised.handler(rewritten)
        if response.headers.get("Content-Type","").startswith("application/json"):
            payload=json.loads(json.dumps(response.json()).replace("zenodo.456","zenodo.789").replace("/records/456","/records/789").replace("/bucket","/bucket2"))
            if "id" in payload: payload["id"]=789
            if "record_id" in payload: payload["record_id"]=789
            return httpx.Response(response.status_code,json=payload)
        return response
    transport=httpx.MockTransport(handler);prepare_only(new_request,transport);approve(client,prepared,new_request)
    for _ in range(3): due(new_request);assert process_one(transport)
    with SessionLocal() as db:
        new=db.get(ArticleDoiRequest,new_request);old=db.get(ArticleDoiRequest,request_id)
        assert new.status=="SANDBOX_COMPLETE" and new.doi=="10.5072/zenodo.789"
        assert old.doi=="10.5072/zenodo.456" and old.prepared_pdf==original.pdf
    assert ("POST","/api/deposit/depositions") not in calls
    assert calls.count(("POST","/api/deposit/depositions/456/actions/newversion"))==1


def test_ambiguous_migrated_request_cannot_be_reprepared(client,prepared):
    request_id=start(client,prepared)
    with SessionLocal() as db:
        row=db.get(ArticleDoiRequest,request_id);row.status="INVALIDATED";row.checkpoint="CREATING"
        row.history=[*row.history,{"status":"CREATING"}];row.last_http_status=None;db.commit()
    response=client.post(f"/api/v1/admin/doi-requests/{request_id}/prepare",headers=prepared[1],json={"confirm_publish":True})
    assert response.status_code==409 and "Reconcile" in response.text

def test_failed_publication_verification_keeps_article_locked(client,prepared):
    request_id=start(client,prepared)
    with SessionLocal() as db:
        row=db.get(ArticleDoiRequest,request_id);row.status="FAILED";row.checkpoint="VERIFYING";db.commit()
    editor,admin,journal,article,body=prepared
    response=client.patch(f'/api/v1/editor/articles/{article["id"]}?journal_id={journal["id"]}',headers=editor,json=body)
    assert response.status_code==409


def test_license_vocabulary_endpoint_and_unknown_license(client,prepared):
    request_id=start(client,prepared);fake=FakeZenodo()
    def handler(request):
        assert not request.url.path.startswith("/api/licenses/")
        if request.url.path=="/api/vocabularies/licenses/cc-by-4.0":
            return httpx.Response(404,json={"message":"not found"})
        return fake.handler(request)
    assert process_one(httpx.MockTransport(handler))
    with SessionLocal() as db:
        row=db.get(ArticleDoiRequest,request_id)
        assert row.status=="FAILED" and row.error_code=="INVALID_LICENSE_ID"
        assert "license vocabulary" in row.error_message and row.deposition_id is None
    assert fake.creates==0


def test_http_activity_traces_link_article_and_redact_credentials(client,prepared):
    from app.models import DoiActivity
    request_id=start(client,prepared);fake=FakeZenodo()
    def handler(request):
        if request.method=="POST": return httpx.Response(403,json={"status":403,"message":"Permission denied.","access_token":"test-zenodo-token"})
        return fake.handler(request)
    assert process_one(httpx.MockTransport(handler))
    response=client.get(f"/api/v1/admin/doi-requests/{request_id}/activities",headers=prepared[1])
    assert response.status_code==200 and response.json()["article_id"]==prepared[3]["id"]
    events=response.json()["items"]
    request=next(item for item in events if item["operation"]=="HTTP_REQUEST" and item["details"].get("method")=="POST")
    result=next(item for item in events if item["operation"]=="HTTP_RESPONSE" and item["details"].get("http_status")==403)
    assert request["correlation_id"]==result["correlation_id"]
    assert result["details"]["duration_ms"]>=0 and result["details"]["response"]["message"]=="Permission denied."
    assert "test-zenodo-token" not in response.text and "access_token" not in response.text
    assert client.get(f"/api/v1/admin/doi-requests/{request_id}/activities",headers=prepared[0]).status_code==403
    with SessionLocal() as db:
        row=db.get(ArticleDoiRequest,request_id)
        assert "deposit:write" in row.error_message and row.status=="FAILED"
        assert db.scalar(select(DoiActivity.id).where(DoiActivity.article_id==row.article_id,DoiActivity.operation=="ADMIN_INITIATE"))

def test_pdf_checks_and_network_failures_are_traced(client,prepared):
    request_id=start(client,prepared);fake=FakeZenodo();transport=httpx.MockTransport(fake.handler)
    prepare_only(request_id,transport)
    response=client.get(f"/api/v1/admin/doi-requests/{request_id}/activities?limit=100",headers=prepared[1])
    events=response.json()["items"]
    binary=next(item for item in events if item["operation"]=="HTTP_RESPONSE" and item["details"].get("binary"))
    assert binary["details"]["response"]["matches_expected"] is True
    assert binary["details"]["response"]["sha256"] and "PDF-" not in response.text
    assert client.post(f"/api/v1/admin/doi-requests/{request_id}/check",headers=prepared[1],json={}).status_code==202
    def timeout(request): raise httpx.ConnectError("do not expose token test-zenodo-token")
    assert process_one(httpx.MockTransport(timeout))
    response=client.get(f"/api/v1/admin/doi-requests/{request_id}/activities",headers=prepared[1])
    assert "NETWORK_ERROR" in response.text and "test-zenodo-token" not in response.text


def test_bucket_upload_uses_octet_stream_and_preserves_pdf_response(client,prepared):
    import hashlib
    request_id=start(client,prepared);fake=FakeZenodo();transport=httpx.MockTransport(fake.handler)
    prepare_only(request_id,transport)
    with SessionLocal() as db:
        row=db.get(ArticleDoiRequest,request_id)
        assert hashlib.sha256(fake.pdf).hexdigest()==row.prepared_sha256
        assert fake.pdf==row.prepared_pdf and fake.pdf.startswith(b"%PDF-")
    trace=client.get(f"/api/v1/admin/doi-requests/{request_id}/activities?limit=100",headers=prepared[1]).json()["items"]
    upload=next(item for item in trace if item["operation"]=="HTTP_RESPONSE" and item["details"].get("method")=="PUT" and "/api/files/" in item["details"].get("path",""))
    assert upload["details"]["content_type"]=="application/octet-stream" and upload["details"]["http_status"]==201
    response=client.get(f"/api/v1/admin/doi-requests/{request_id}/pdf",headers=prepared[1])
    assert response.headers["content-type"]=="application/pdf"


def test_admin_request_workspace_loads_directly_with_active_lease(client,prepared):
    editor,admin,journal,article,body=prepared
    request_id=client.post(f'/api/v1/editor/articles/{article["id"]}/doi-request',headers=editor,json={}).json()["id"]
    with SessionLocal() as db:
        row=db.get(ArticleDoiRequest,request_id);row.lease_until=datetime.now(timezone.utc)+timedelta(minutes=5);db.commit()
    response=client.get(f'/api/v1/admin/doi-requests/{request_id}',headers=admin)
    assert response.status_code==200,response.text
    data=response.json()
    assert data["id"]==request_id and data["article_title"]==article["title"] and data["current_environment"]=="sandbox"
    assert data["configured"] is True and "test-zenodo-token" not in response.text
    assert client.get(f'/api/v1/admin/doi-requests/{request_id}',headers=editor).status_code==403
    assert client.get('/api/v1/admin/doi-requests/9999999',headers=admin).status_code==404


def test_editor_doi_emails_only_for_registered_doi(client,prepared,monkeypatch,setup):
    from app.models import DoiEmailOutbox
    monkeypatch.setattr(settings,"zenodo_environment","production")
    editor,admin,journal,article,body=prepared
    owner_email=client.get("/api/v1/auth/me",headers=editor).json()["email"]
    request_id=start(client,prepared)
    fake=FakeZenodo("https://zenodo.org");transport=httpx.MockTransport(fake.handler)
    prepare_only(request_id,transport)
    with SessionLocal() as db:
        assert not db.scalars(select(DoiEmailOutbox).where(DoiEmailOutbox.recipient==owner_email)).all()
    approve(client,prepared,request_id)
    for _ in range(3): due(request_id);assert process_one(transport)
    with SessionLocal() as db:
        mail=db.scalars(select(DoiEmailOutbox).where(DoiEmailOutbox.recipient==owner_email)).all()
        assert len(mail)==1 and mail[0].subject=="DOI registered"
        db.add(DoiEmailOutbox(recipient=owner_email,subject="DOI prepared for admin review",body="Old queued workflow message"));db.commit()
    from app.zenodo_worker import deliver_email
    while deliver_email(): pass
    assert [subject for email,subject,body in setup if email==owner_email and subject.startswith("DOI")]==["DOI registered"]
    with SessionLocal() as db:
        assert not db.scalars(select(DoiEmailOutbox).where(DoiEmailOutbox.recipient==owner_email,DoiEmailOutbox.subject!="DOI registered")).all()

def test_article_status_switch_and_direct_editor_pages(client,prepared):
    editor,admin,journal,article,body=prepared
    assert client.get(f'/api/v1/editor/articles/{article["id"]}',headers=editor).json()["id"]==article["id"]
    assert client.get(f'/api/v1/editor/volumes/{article["volume_id"]}',headers=editor).status_code==200
    assert client.get('/api/v1/editor/articles/99999999',headers=editor).status_code==404
    assert client.get('/api/v1/editor/volumes/99999999',headers=editor).status_code==404
    url=f'/api/v1/editor/articles/{article["id"]}/status'
    assert client.patch(url,json={"status":"UnPublished"}).status_code==401
    assert client.patch(url,headers={**editor,"X-Editor-Code":"badcode1"},json={"status":"UnPublished"}).status_code==403
    assert client.patch(url,headers=editor,json={"status":"Submitted"}).status_code==422
    with SessionLocal() as db:
        record=db.get(JournalArticle,article["id"]);record.doi="10.5281/zenodo.existing";db.commit()
    response=client.patch(url,headers=editor,json={"status":"UnPublished"})
    assert response.status_code==200 and response.json()["doi_status"]=="Registered"
    assert response.json()["is_published"] is False
    assert client.patch(url,headers=editor,json={"status":"Published"}).json()["is_published"] is True
    with SessionLocal() as db:
        assert db.get(JournalArticle,article["id"]).doi=="10.5281/zenodo.existing"
        assert db.get(JournalArticle,article["id"]).pdf_content==PDF

def test_article_status_switch_blocks_active_doi_and_invalidates_preparation(client,prepared):
    request_id=start(client,prepared);editor,admin,journal,article,body=prepared
    url=f'/api/v1/editor/articles/{article["id"]}/status'
    assert client.patch(url,headers=editor,json={"status":"UnPublished"}).status_code==409
    fake=FakeZenodo();transport=httpx.MockTransport(fake.handler);prepare_only(request_id,transport)
    response=client.patch(url,headers=editor,json={"status":"UnPublished"})
    assert response.status_code==200
    with SessionLocal() as db: assert db.get(ArticleDoiRequest,request_id).status=="INVALIDATED"


def test_editor_detail_and_status_routes_reject_other_editors_articles(client,prepared):
    from app.models import EditorJournal,JournalIssue,JournalVolume
    editor,admin,journal,article,body=prepared
    with SessionLocal() as db:
        original=db.get(EditorJournal,journal["id"]);owner=db.get(Editor,original.editor_id)
        other=Editor(**{column.name:getattr(owner,column.name) for column in Editor.__table__.columns if column.name not in {"id","email","public_code"}},email="another-editor@example.com",public_code="other123")
        db.add(other);db.flush()
        foreign_journal=EditorJournal(**{column.name:getattr(original,column.name) for column in EditorJournal.__table__.columns if column.name not in {"id","editor_id","slug"}},editor_id=other.id,slug="private-journal")
        db.add(foreign_journal);db.flush()
        parent=JournalVolume(journal_id=foreign_journal.id,title="Private parent",volume="1");db.add(parent);db.flush()
        foreign_volume=JournalIssue(volume_id=parent.id,journal_id=foreign_journal.id,title="Private volume",volume="1",number="1")
        db.add(foreign_volume);db.flush()
        foreign_article=JournalArticle(journal_id=foreign_journal.id,issue_id=foreign_volume.id,title="Private article",authors=["Someone Else"],pdf_content=PDF,pdf_size=len(PDF),status="UnPublished")
        db.add(foreign_article);db.commit();article_id=foreign_article.id;volume_id=foreign_volume.id
    assert client.get(f"/api/v1/editor/articles/{article_id}",headers=editor).status_code==404
    assert client.get(f"/api/v1/editor/volumes/{volume_id}",headers=editor).status_code==404
    assert client.get(f"/api/v1/editor/issues/{volume_id}",headers=editor).status_code==404
    assert client.get(f"/api/v1/admin/issues/{volume_id}",headers=admin).status_code==200
    assert client.patch(f"/api/v1/editor/articles/{article_id}/status",headers=editor,json={"status":"Published"}).status_code==404
