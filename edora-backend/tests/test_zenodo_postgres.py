"""Opt-in PostgreSQL tests use a disposable, randomly named database only."""
import os
import uuid
import threading
from datetime import timedelta
import pytest
import httpx
import psycopg
from psycopg import sql
from sqlalchemy import create_engine,select,text
from sqlalchemy.orm import sessionmaker,Session
from alembic import command
from alembic.config import Config
from test_api import setup,client,SessionLocal
from test_zenodo import prepared,start,FakeZenodo
from app import database,zenodo_worker as worker
from app.models import WebsiteTemplate,Editor,EditorJournal,JournalVolume,JournalIssue,JournalArticle,ArticleDoiRequest,now

pytestmark=pytest.mark.skipif(not os.getenv("DOI_TEST_POSTGRES_URL"),reason="Set DOI_TEST_POSTGRES_URL to run isolated PostgreSQL tests")

@pytest.fixture
def postgres_queue(client,prepared,monkeypatch):
    request_id=start(client,prepared)
    admin_url=os.environ["DOI_TEST_POSTGRES_URL"]
    database_name="journalsetu_doi_test_"+uuid.uuid4().hex
    with psycopg.connect(admin_url,autocommit=True) as admin:
        admin.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(database_name)))
    parts=psycopg.conninfo.conninfo_to_dict(admin_url);parts["dbname"]=database_name
    engine=create_engine("postgresql+psycopg://",connect_args=parts)
    sessions=sessionmaker(engine,expire_on_commit=False)
    try:
        monkeypatch.setattr(database,"engine",engine)
        command.upgrade(Config("alembic.ini"),"head")
        with SessionLocal() as source,sessions() as target:
            # Alembic seeds templates; replace these only in the disposable database.
            target.execute(text("DELETE FROM website_templates"));target.commit()
            for model in [WebsiteTemplate,Editor,EditorJournal,JournalVolume,JournalIssue,JournalArticle,ArticleDoiRequest]:
                for row in source.scalars(select(model)):
                    target.add(model(**{column.name:getattr(row,column.name) for column in model.__table__.columns}))
                target.flush()
            target.commit()
        monkeypatch.setattr(worker,"SessionLocal",sessions)
        yield request_id,sessions,engine
    finally:
        engine.dispose()
        assert database_name.startswith("journalsetu_doi_test_") and len(database_name)==53
        with psycopg.connect(admin_url,autocommit=True) as admin:
            admin.execute(sql.SQL("DROP DATABASE {} WITH (FORCE)").format(sql.Identifier(database_name)))

def due(sessions,request_id):
    with sessions() as db:
        row=db.get(ArticleDoiRequest,request_id);row.next_check_at=now()-timedelta(seconds=1);db.commit()

def test_postgres_two_workers_and_no_network_transaction(postgres_queue):
    request_id,sessions,engine=postgres_queue;fake=FakeZenodo()
    entered=threading.Event();release=threading.Event();errors=[]
    def handler(request):
        if request.url.path.startswith("/api/vocabularies/licenses/"):
            entered.set();assert release.wait(10)
        return fake.handler(request)
    transport=httpx.MockTransport(handler)
    def run():
        try: worker.process_one(transport)
        except Exception as exc: errors.append(exc)
    thread=threading.Thread(target=run);thread.start();assert entered.wait(10)
    try:
        assert worker.process_one(transport) is False
        with engine.connect() as connection:
            assert connection.scalar(text("SELECT count(*) FROM pg_stat_activity WHERE datname=current_database() AND state='idle in transaction'"))==0
    finally: release.set();thread.join(10)
    assert not thread.is_alive() and not errors and fake.creates==1

def test_postgres_publish_success_local_commit_failure_recovers(postgres_queue,monkeypatch):
    request_id,sessions,engine=postgres_queue;fake=FakeZenodo();transport=httpx.MockTransport(fake.handler)
    for _ in range(4): due(sessions,request_id);assert worker.process_one(transport)
    with sessions() as db:
        row=db.get(ArticleDoiRequest,request_id);assert row.status=="READY_TO_PUBLISH"
        row.publish_approved_by=row.prepared_by;row.status="PUBLISH_QUEUED";row.next_check_at=now();db.commit()
    fail=[True]
    class FailingSession(Session):
        def commit(self):
            if fail[0] and fake.submitted and any(isinstance(item,ArticleDoiRequest) and item.status=="PUBLISHING" for item in self.identity_map.values()):
                fail[0]=False;raise RuntimeError("simulated commit failure after provider success")
            return super().commit()
    monkeypatch.setattr(worker,"SessionLocal",sessionmaker(engine,class_=FailingSession,expire_on_commit=False))
    with pytest.raises(RuntimeError): worker.process_one(transport)
    with sessions() as db:
        row=db.get(ArticleDoiRequest,request_id);assert row.status=="PUBLISHING"
        row.lease_until=now()-timedelta(seconds=1);row.next_check_at=now();db.commit()
    monkeypatch.setattr(worker,"SessionLocal",sessions)
    for _ in range(2): due(sessions,request_id);assert worker.process_one(transport)
    with sessions() as db: assert db.get(ArticleDoiRequest,request_id).status=="SANDBOX_COMPLETE"
    assert fake.calls.count(("POST","/api/deposit/depositions/456/actions/publish"))==1
