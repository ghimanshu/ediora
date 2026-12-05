from datetime import datetime,timezone,timedelta
from copy import deepcopy
import pytest
from sqlalchemy import select,create_engine,MetaData,DateTime,JSON,Boolean,Integer,LargeBinary
from alembic import command
from alembic.config import Config
from test_api import client,setup,SessionLocal
from test_zenodo import prepared,PDF
from app.models import Editor,EditorJournal,JournalVolume,JournalIssue,JournalArticle,ArticleDoiRequest

def test_multiple_issues_articles_admin_and_editor_workflow(client,prepared):
    editor,admin,journal,article,body=prepared
    parent=client.post(f'/api/v1/editor/volumes?journal_id={journal["id"]}',headers=editor,json={"title":"Volume Seven","volume":"7","status":"Published","confirm_archive_active":True,"expected_active_volume_ids":[article["volume_id"]]})
    assert parent.status_code==201,parent.text
    parent=parent.json();assert parent["issue_count"]==0
    issues=[]
    for number in ["1","2"]:
        response=client.post(f'/api/v1/admin/issues?journal_id={journal["id"]}',headers=admin,json={"title":"Issue "+number,"number":number,"volume_id":parent["id"],"status":"Published"})
        assert response.status_code==201,response.text
        issues.append(response.json())
    assert client.get(f'/api/v1/editor/volumes/{parent["id"]}',headers=editor).json()["issue_count"]==2
    new_body={**body,"title":"Article in issue two","volume_id":parent["id"],"issue_id":issues[1]["id"]}
    created=client.post(f'/api/v1/admin/articles?journal_id={journal["id"]}',headers=admin,json=new_body)
    assert created.status_code==201,created.text
    created=created.json();assert created["issue_id"]==issues[1]["id"] and created["volume_id"]==parent["id"]
    assert client.get(f'/api/v1/admin/articles/{created["id"]}',headers=admin).status_code==200
    assert client.get(f'/api/v1/admin/issues?volume_id={parent["id"]}',headers=admin).json()[1]["volume_id"]==parent["id"]
    assert client.get(f'/api/v1/editor/articles?issue_id={issues[0]["id"]}',headers=editor).json()==[]
    assert [a["id"] for a in client.get(f'/api/v1/editor/articles?volume_id={parent["id"]}',headers=editor).json()]==[created["id"]]
    assert client.delete(f'/api/v1/editor/volumes/{parent["id"]}?journal_id={journal["id"]}',headers=editor).status_code==409
    request=client.post(f'/api/v1/editor/articles/{created["id"]}/doi-request',headers=editor,json={})
    assert request.status_code==201,request.text
    with SessionLocal() as db:
        doi=db.get(ArticleDoiRequest,request.json()["id"])
        assert doi.metadata_snapshot["journal_volume"]=="7" and doi.metadata_snapshot["journal_issue"]=="2"
    assert client.delete(f'/api/v1/admin/issues/{issues[1]["id"]}?journal_id={journal["id"]}',headers=admin).status_code==409

def test_issue_selection_cannot_cross_journals_or_duplicate_articles(client,prepared):
    editor,admin,journal,article,body=prepared
    template=client.get('/api/v1/templates',headers=editor).json()[0]['id']
    another=client.post('/api/v1/editor/journal',headers=editor,json={'name':'Another journal','template_id':template,'new_pages':[{'title':'Home','slug':'home','content_html':'<p>Home</p>'}]}).json()
    parent=client.post(f'/api/v1/editor/volumes?journal_id={another["id"]}',headers=editor,json={"title":"Private volume","volume":"4"}).json()
    invalid=client.post(f'/api/v1/editor/issues?journal_id={journal["id"]}',headers=editor,json={"title":"Wrong issue","number":"1","volume_id":parent["id"]})
    assert invalid.status_code==403
    issue=client.post(f'/api/v1/admin/issues?journal_id={another["id"]}',headers=admin,json={"title":"Issue","number":"1","volume_id":parent["id"]}).json()
    assert client.patch(f'/api/v1/editor/articles/{article["id"]}?journal_id={journal["id"]}',headers=editor,json={**body,"issue_id":issue["id"]}).status_code==404
    assert client.patch(f'/api/v1/admin/issues/{issue["id"]}?journal_id={another["id"]}',headers=admin,json={"title":"Issue","number":"1","volume_id":parent["id"],"article_ids":[article["id"]]}).status_code==404
    original=client.get('/api/v1/editor/issues',headers=editor).json()
    old=next(i for i in original if i['id']==article['issue_id'])
    duplicate=client.post(f'/api/v1/editor/issues?journal_id={journal["id"]}',headers=editor,json={"title":"Duplicate placement","number":"9","volume_id":old["volume_id"],"article_ids":[article["id"]]})
    assert duplicate.status_code==403
    assert client.get('/api/v1/admin/issues',headers=editor).status_code==403

def test_archived_parent_and_hidden_volume_affect_public_feeds(client,prepared):
    editor,admin,journal,article,body=prepared
    code=client.get('/api/v1/auth/me',headers=editor).json()['public_code']
    base=f'/api/v1/public/journals/{code}/{journal["slug"]}'
    parent_id=article['volume_id']
    assert client.get(base+'/current').json()['issue']['id']==article['issue_id']
    response=client.patch(f'/api/v1/editor/volumes/{parent_id}?journal_id={journal["id"]}',headers=editor,json={'title':'Archived volume','volume':'1','status':'Archived'})
    assert response.status_code==200,response.text
    assert client.get(base+'/current').json()['issue'] is None
    assert client.get(base+'/archives').json()['items'][0]['id']==article['issue_id']
    assert client.patch(f'/api/v1/editor/volumes/{parent_id}?journal_id={journal["id"]}',headers=editor,json={'title':'Hidden volume','volume':'1','status':'UnPublished'}).status_code==200
    assert client.get(base+'/archives').json()['items']==[]
    assert client.get(base+f'/articles/{article["id"]}/pdf').status_code==404

def migrate_and_assert(engine,monkeypatch):
    from app import database
    with monkeypatch.context() as context:
        context.setattr(database,'engine',engine)
        command.upgrade(Config('alembic.ini'),'0028')
        metadata=MetaData();metadata.reflect(engine)
        def insert(connection,name,values):
            table=metadata.tables[name];data={}
            for column in table.columns:
                if column.name in values: data[column.name]=values[column.name]
                elif column.primary_key or column.nullable or column.server_default is not None: continue
                elif isinstance(column.type,DateTime): data[column.name]=datetime.now(timezone.utc)
                elif isinstance(column.type,JSON): data[column.name]=[] if column.name in {'authors','history','menu_order'} else {}
                elif isinstance(column.type,Boolean): data[column.name]=False
                elif isinstance(column.type,Integer): data[column.name]=0
                elif isinstance(column.type,LargeBinary): data[column.name]=b''
                else: data[column.name]=''
            return connection.execute(table.insert().values(**data)).inserted_primary_key[0]
        with engine.begin() as connection:
            owner=insert(connection,'editors',{'email':'migration@example.com','public_code':'migrate1','role':'editor'})
            journal=insert(connection,'editor_journals',{'editor_id':owner,'name':'Migration journal','slug':'migration','status':'Published'})
            first=insert(connection,'journal_issues',{'journal_id':journal,'title':'First legacy issue','volume':'5','number':'1','is_published':True})
            second=insert(connection,'journal_issues',{'journal_id':journal,'title':'Second legacy issue','volume':'5','number':'2','is_published':True})
            article=insert(connection,'journal_articles',{'journal_id':journal,'issue_id':second,'title':'Preserved','authors':['Author'],'pdf_content':PDF,'pdf_size':len(PDF),'doi':'10.5281/preserved','status':'Published'})
        command.upgrade(Config('alembic.ini'),'head')
        metadata=MetaData();metadata.reflect(engine)
        with engine.connect() as connection:
            issues=connection.execute(select(metadata.tables['journal_issues']).order_by(metadata.tables['journal_issues'].c.id)).mappings().all()
            assert [i['id'] for i in issues]==[first,second]
            assert issues[0]['volume_id']==issues[1]['volume_id']
            assert len(connection.execute(select(metadata.tables['journal_volumes'])).all())==1
            saved=connection.execute(select(metadata.tables['journal_articles']).where(metadata.tables['journal_articles'].c.id==article)).mappings().one()
            assert saved['issue_id']==second and saved['pdf_content']==PDF and saved['doi']=='10.5281/preserved'
            if engine.dialect.name=='postgresql':
                from sqlalchemy.exc import IntegrityError
                with connection.begin_nested():
                    foreign=insert(connection,'editor_journals',{'editor_id':owner,'name':'Other journal','slug':'other-migration','status':'Published'})
                    with pytest.raises(IntegrityError),connection.begin_nested():
                        insert(connection,'journal_issues',{'journal_id':foreign,'volume_id':issues[0]['volume_id'],'title':'Invalid cross-journal issue','number':'9'})
    engine.dispose()


def test_hierarchy_migration_preserves_article_pdf_doi_and_issue_ids(tmp_path,monkeypatch):
    migrate_and_assert(create_engine('sqlite:///'+str(tmp_path/'migration.db')),monkeypatch)

@pytest.mark.skipif(not __import__('os').getenv('DOI_TEST_POSTGRES_URL'),reason='Disposable PostgreSQL migration test requires DOI_TEST_POSTGRES_URL')
def test_postgres_upgrade_preserves_existing_publications(monkeypatch):
    import os,uuid,psycopg
    from psycopg import sql
    admin_url=os.environ['DOI_TEST_POSTGRES_URL'];name='journalsetu_hierarchy_test_'+uuid.uuid4().hex
    with psycopg.connect(admin_url,autocommit=True) as db: db.execute(sql.SQL('CREATE DATABASE {}').format(sql.Identifier(name)))
    args=psycopg.conninfo.conninfo_to_dict(admin_url);args['dbname']=name
    engine=create_engine('postgresql+psycopg://',connect_args=args)
    try: migrate_and_assert(engine,monkeypatch)
    finally:
        engine.dispose()
        assert name.startswith('journalsetu_hierarchy_test_')
        with psycopg.connect(admin_url,autocommit=True) as db: db.execute(sql.SQL('DROP DATABASE {} WITH (FORCE)').format(sql.Identifier(name)))


@pytest.mark.parametrize("kind",["volumes","issues"])
def test_publication_switch_preserves_archived_and_membership(client,prepared,kind):
    editor,admin,journal,article,body=prepared
    identifier=article["volume_id" if kind=="volumes" else "issue_id"]
    model=JournalVolume if kind=="volumes" else JournalIssue
    with SessionLocal() as db:
        row=db.get(model,identifier);row.is_archived=True;row.is_published=True;db.commit()
    url=f"/api/v1/editor/{kind}/{identifier}/status"
    assert client.patch(url,json={"status":"UnPublished"}).status_code==401
    if kind=="issues":
        assert client.patch(url,headers=editor,json={"status":"UnPublished"}).status_code==403
        assert client.patch(f"/api/v1/admin/issues/{identifier}/status",headers=admin,json={"status":"Published"}).status_code==409
        return
    assert client.patch(url,headers=editor,json={"status":"Invalid"}).status_code==422
    off=client.patch(url,headers=editor,json={"status":"UnPublished"})
    assert off.status_code==200,off.text
    assert off.json()["status"]=="UnPublished" and off.json()["is_archived"]
    on=client.patch(f"/api/v1/admin/{kind}/{identifier}/status",headers=admin,json={"status":"Published"})
    assert on.status_code==200,on.text
    assert on.json()["status"]=="Published"
    with SessionLocal() as db:
        assert db.get(JournalArticle,article["id"]).issue_id==article["issue_id"]


def test_admin_journal_list_publication_switch(client,prepared):
    editor,admin,journal,article,body=prepared
    url=f"/api/v1/admin/editor-journals/{journal['id']}/status"
    assert client.patch(url,headers=editor,json={"status":"NotPublished"}).status_code==403
    for status in ["NotPublished","Published"]:
        response=client.patch(url,headers=admin,json={"status":status})
        assert response.status_code==200,response.text
        assert response.json()["status"]==status


def test_export_archive_tree_and_article_detail_are_scoped_and_published(client,prepared):
    from io import BytesIO
    from zipfile import ZipFile
    editor,admin,journal,article,body=prepared
    code=client.get('/api/v1/auth/me',headers=editor).json()['public_code']
    base=f'/api/v1/public/journals/{code}/{journal["slug"]}'
    with SessionLocal() as db:
        record=db.get(JournalArticle,article['id']);record.doi_metadata={**(record.doi_metadata or {}),'journal_pages':'12-19'}
        db.get(JournalIssue,article['issue_id']).is_archived=True;db.commit()
    tree=client.get(base+'/archive-tree')
    assert tree.status_code==200,tree.text
    volume=tree.json()['volumes'][0]
    assert volume['id']==article['volume_id']
    assert volume['issues'][0]['articles'][0]['pages']=='12-19'
    detail=client.get(base+f'/articles/{article["id"]}')
    assert detail.status_code==200,detail.text
    assert detail.json()['issue']['id']==article['issue_id']
    assert detail.json()['article']['id']==article['id']
    assert client.get(base.replace(journal['slug'],'wrong-journal')+f'/articles/{article["id"]}').status_code==404
    exported=client.get(f'/api/v1/admin/editor-journals/{journal["id"]}/export',headers=admin)
    assert exported.status_code==200,exported.text
    with ZipFile(BytesIO(exported.content)) as archive:
        root=journal['slug']+'/'
        assert b'data-journal-feed="article"' in archive.read(root+'article.html')
        assert b'article_page' in archive.read(root+'assets/journal-config.js')
        assert b'href="article.html"' not in archive.read(root+'index.html')
    with SessionLocal() as db:
        db.get(JournalArticle,article['id']).is_published=False;db.commit()
    assert client.get(base+f'/articles/{article["id"]}').status_code==404
    assert client.get(base+'/archive-tree').json()['volumes'][0]['issues'][0]['articles']==[]
    with SessionLocal() as db:
        db.get(JournalVolume,article['volume_id']).is_published=False;db.commit()
    assert client.get(base+'/archive-tree').json()['volumes']==[]


def test_current_feed_selects_current_volume_issue_and_all_published_articles(client,prepared):
    editor,admin,journal,article,body=prepared
    stamp=datetime.now(timezone.utc)
    parent=client.post(f'/api/v1/editor/volumes?journal_id={journal["id"]}',headers=editor,json={"title":"Current volume","volume":"2","status":"Published","published_at":stamp.isoformat(),"confirm_archive_active":True,"expected_active_volume_ids":[article["volume_id"]]}).json()
    issue=client.post(f'/api/v1/admin/issues?journal_id={journal["id"]}',headers=admin,json={"title":"Issue two","volume_id":parent['id'],"number":"2","status":"Published","published_at":(stamp-timedelta(days=1)).isoformat()}).json()
    identifiers=[]
    for title in ['First article','Second article']:
        created=client.post(f'/api/v1/admin/articles?journal_id={journal["id"]}',headers=admin,json={**body,'title':title,'volume_id':parent['id'],'issue_id':issue['id']})
        assert created.status_code==201,created.text
        identifiers.append(created.json()['id'])
    with SessionLocal() as db:
        db.get(JournalVolume,article['volume_id']).published_at=stamp-timedelta(days=2)
        db.get(JournalIssue,article['issue_id']).published_at=stamp
        db.commit()
    code=client.get('/api/v1/auth/me',headers=editor).json()['public_code']
    result=client.get(f'/api/v1/public/journals/{code}/{journal["slug"]}/current')
    assert result.status_code==200,result.text
    assert result.json()['issue']['id']==issue['id']
    assert [a['id'] for a in result.json()['issue']['articles']]==identifiers
