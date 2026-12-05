from datetime import timedelta
from copy import deepcopy
from test_api import setup,client,SessionLocal
from test_zenodo import prepared
from test_journal_publishing import new_draft
from app.models import Editor,Session,now
from app.security import digest
from app.announcement_routes import today


def body(journal_id,offset=0):
    return {'journal_id':journal_id,'title':'Call for Papers','start_date':str(today()+timedelta(days=offset)),'end_date':str(today()+timedelta(days=offset)),'content_html':'<p><strong>Submit research</strong></p><script>alert(1)</script><a href="javascript:alert(1)">unsafe</a>'}


def test_announcement_crud_permissions_and_html(client,prepared):
    editor,admin,journal,*_=prepared
    url='/api/v1/editor/announcements'
    assert client.post(url,json=body(journal['id'])).status_code==401
    assert client.post(url,headers={**editor,'X-Editor-Code':'wrong123'},json=body(journal['id'])).status_code==403
    created=client.post(url,headers=editor,json=body(journal['id']))
    assert created.status_code==201,created.text
    row=created.json();assert row['status']=='Active'
    assert '<strong>' in row['content_html'] and '<script>' not in row['content_html'] and 'javascript:' not in row['content_html']
    with SessionLocal() as db:
        owner=Editor(first_name='Other',last_name='Editor',email='other@example.com',phone='',gender='Other',password_hash='not-used',is_active=True,is_verified=True)
        db.add(owner);db.flush();db.add(Session(editor_id=owner.id,token_hash=digest('other-token'),expires_at=now()+timedelta(days=1)));db.commit();code=owner.public_code
    other={'Authorization':'Bearer other-token','X-Editor-Code':code}
    assert client.get(url,headers=other).json()==[]
    assert client.get(url+f'/{row["id"]}',headers=other).status_code==404
    assert client.patch(url+f'/{row["id"]}',headers=other,json=body(journal['id'])).status_code==404
    assert client.delete(url+f'/{row["id"]}',headers=other).status_code==404
    assert client.get('/api/v1/admin/announcements',headers=editor).status_code==403
    admin_created=client.post('/api/v1/admin/announcements',headers=admin,json={**body(journal['id']),'title':'Admin announcement'})
    assert admin_created.status_code==201,admin_created.text
    assert len(client.get(url,headers=editor).json())==2
    edited=client.patch('/api/v1/admin/announcements/'+str(row['id']),headers=admin,json={**body(journal['id']),'title':'Updated call'})
    assert edited.status_code==200,edited.text
    assert client.get(url+f'/{row["id"]}',headers=editor).json()['title']=='Updated call'
    pages=client.get(f'/api/v1/editor/journal?journal_id={journal["id"]}',headers=editor).json()['pages']
    assert len([p for p in pages if p['slug']=='announcements'])==1
    from io import BytesIO
    from zipfile import ZipFile
    exported=client.get(f'/api/v1/admin/editor-journals/{journal["id"]}/export',headers=admin)
    assert exported.status_code==200,exported.text
    with ZipFile(BytesIO(exported.content)) as archive:
        root=journal['slug']+'/'
        assert b'data-journal-announcements' in archive.read(root+'announcements.html')
        assert b'journal-announcements.js' in archive.read(root+'announcements.html')
        assert root+'assets/citeproc.js' in archive.namelist()
        assert root+'assets/citation-styles.js' in archive.namelist()
        assert root+'assets/CITATION_LICENSE.txt' in archive.namelist()
    current=client.get(f'/api/v1/editor/journal?journal_id={journal["id"]}',headers=editor).json()
    deployment=client.post(f'/api/v1/editor/journal/deployments?journal_id={journal["id"]}',headers=editor,json={'expected_updated_at':current['updated_at'],'expected_page_count':6})
    assert deployment.status_code==201,deployment.text
    preview=deployment.json()['preview_path'].replace('/api/','/api/v1/',1).replace('index.html','announcements.html')
    frozen=client.get(preview,headers=admin)
    assert frozen.status_code==200 and 'Updated call' in frozen.text and '<script' not in frozen.text


    assert client.delete(url+f'/{row["id"]}',headers=editor).status_code==204


def test_announcement_dates_visibility_scope_and_move_guard(client,prepared):
    editor,admin,journal,*_=prepared
    url='/api/v1/editor/announcements'
    invalid=body(journal['id']);invalid['end_date']=str(today()-timedelta(days=1))
    assert client.post(url,headers=editor,json=invalid).status_code==422
    for offset in [-1,0,1]:
        response=client.post(url,headers=editor,json={**body(journal['id'],offset),'title':f'Announcement {offset}'})
        assert response.status_code==201,response.text
    base=f'/api/v1/public/journals/{journal["editor_code"]}/{journal["slug"]}/announcements'
    response=client.get(base)
    assert response.status_code==200,response.text
    assert [item['title'] for item in response.json()['items']]==['Announcement 0']
    assert len(client.get(url+'?status=Scheduled',headers=editor).json())==1
    assert len(client.get(url+'?status=Expired',headers=editor).json())==1
    another=new_draft(client,editor)
    row=client.get(url,headers=editor).json()[0]
    assert client.patch(url+f'/{row["id"]}',headers=editor,json=body(another['id'])).status_code==409
    assert client.get(base.replace(journal['slug'],'missing-journal')).status_code==404
    assert client.get(base.replace(journal['editor_code'],'bad-code')).status_code==422
