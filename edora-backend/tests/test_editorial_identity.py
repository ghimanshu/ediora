from copy import deepcopy
from io import BytesIO
from zipfile import ZipFile
from test_api import setup,client,SessionLocal,PUBLISHING_INFO
from test_zenodo import prepared
from test_journal_publishing import new_draft
from app.models import EditorJournal


def test_international_countries_are_real_and_distinct(client,prepared):
    editor,admin,*_=prepared
    journal=new_draft(client,editor);info=f'/api/v1/editor/journal/info?journal_id={journal["id"]}';status=f'/api/v1/editor/journal/status?journal_id={journal["id"]}'
    data=deepcopy(PUBLISHING_INFO)
    data['editorial_board'][0]['country']='UK';data['editorial_board'][1]['country']='United Kingdom'
    saved=client.patch(info,headers=editor,json=data)
    assert saved.status_code==200,saved.text
    assert {m['country'] for m in saved.json()['journal_info']['editorial_board']}=={'GB'}
    failed=client.patch(status,headers=editor,json={'status':'Published'})
    assert failed.status_code==422 and 'two different countries' in failed.json()['detail']
    data['editorial_board'][1]['country']='Atlantis'
    assert client.patch(info,headers=editor,json=data).status_code==422
    data['journal_level']='National';data['editorial_board'][1]['country']='GB'
    assert client.patch(info,headers=editor,json=data).status_code==200
    assert client.patch(status,headers=editor,json={'status':'Published'}).status_code==200


def test_journal_level_and_existing_board_members_stay_locked_after_publication(client,prepared):
    editor,admin,*_=prepared
    journal=new_draft(client,editor);info=f'/api/v1/editor/journal/info?journal_id={journal["id"]}';status=f'/api/v1/editor/journal/status?journal_id={journal["id"]}'
    saved=client.patch(info,headers=editor,json=PUBLISHING_INFO).json()
    assert saved['editorial_locked_at'] is None
    published=client.patch(status,headers=editor,json={'status':'Published'}).json()
    assert published['editorial_locked_at']
    data=published['journal_info']
    original=deepcopy(data['editorial_board'])
    changed=deepcopy(data);changed['editorial_board'][0]['first_name']='Changed'
    assert client.patch(info,headers=editor,json=changed).status_code==409
    removed=deepcopy(data);removed['editorial_board'].pop()
    assert client.patch(info,headers=editor,json=removed).status_code==409
    reordered=deepcopy(data);reordered['editorial_board'].reverse()
    assert client.patch(info,headers=editor,json=reordered).status_code==409
    assert client.patch(info,headers=editor,json={**data,'journal_level':'National'}).status_code==409
    added=deepcopy(data)
    added['editorial_board'].append({'role':'Editorial Board Member','first_name':'New','last_name':'Member','official_email':'new@example.com','institution':'New University','country':'US','phone':''})
    response=client.patch(info,headers=editor,json=added)
    assert response.status_code==200,response.text
    data=response.json()['journal_info']
    assert len(data['editorial_board'])==3
    assert data['editorial_board'][:2]==original
    board_page=next(page for page in response.json()['pages'] if page['slug']=='editor-board')
    assert 'New Member' in board_page['content_html']
    removed=deepcopy(data)
    removed['editorial_board'].pop()
    assert client.patch(info,headers=editor,json=removed).status_code==409
    updated=client.patch(info,headers=editor,json={**data,'frequency':'Monthly'})
    assert updated.status_code==200,updated.text
    assert client.patch(status,headers=editor,json={'status':'NotPublished'}).status_code==200
    changed_after_unpublish=deepcopy(data)
    changed_after_unpublish['editorial_board'][0]['first_name']='Updated'
    response=client.patch(info,headers=editor,json=changed_after_unpublish)
    assert response.status_code==409,response.text
    assert client.patch(f'/api/v1/admin/editor-journals/{journal["id"]}/status',headers=admin,json={'status':'Published'}).status_code==200
    final=client.get(f'/api/v1/editor/journal?journal_id={journal["id"]}',headers=editor).json()
    assert final['editorial_locked_at']==published['editorial_locked_at']
    board=next(page for page in final['pages'] if page['slug']=='editor-board')
    endpoint=f'/api/v1/editor/journal/pages/{board["id"]}?journal_id={journal["id"]}'
    assert client.patch(endpoint,headers=editor,json={'title':'Changed','slug':'changed','content_html':'<p>Changed</p>'}).status_code==409
    assert client.delete(endpoint,headers=editor).status_code==409
    assert client.patch(endpoint.replace('?','/status?'),headers=editor,json={'is_active':False}).status_code==409


def test_editorial_team_is_renamed_and_generated_in_preview_and_zip(client,prepared):
    editor,admin,*_=prepared
    template=client.get('/api/v1/templates',headers=editor).json()[0]['id']
    journal=client.post('/api/v1/editor/journal',headers=editor,json={'name':'Board preview','template_id':template,'new_pages':[{'title':'Home','slug':'home','content_html':'<p>Home</p>'},{'title':'Editorial Team','slug':'editorial-team','content_html':'<p>Old fictional members</p>'}]}).json()
    saved=client.patch(f'/api/v1/editor/journal/info?journal_id={journal["id"]}',headers=editor,json=PUBLISHING_INFO)
    assert saved.status_code==200,saved.text
    assert len(saved.json()['pages'])==2
    public=client.get(f'/api/v1/public/journals/{journal["editor_code"]}/{journal["slug"]}',headers=editor).json()
    board=next(page for page in public['pages'] if page['slug']=='editorial-team')
    assert board['title']=='Editor Board'
    for text in ['Test Chief','Test University','India','United Kingdom','chief@example.com']: assert text in board['content_html']
    assert 'Old fictional members' not in board['content_html']
    assert client.patch(f'/api/v1/editor/journal/status?journal_id={journal["id"]}',headers=editor,json={'status':'Published'}).status_code==200
    exported=client.get(f'/api/v1/admin/editor-journals/{journal["id"]}/export',headers=admin)
    assert exported.status_code==200,exported.text
    with ZipFile(BytesIO(exported.content)) as archive:
        root=journal['slug']+'/'
        html=archive.read(root+'editorial-team.html').decode()
        for text in ['Editor Board','Test Chief','Test University','India','United Kingdom','chief@example.com','data-editor-board']: assert text in html
        assert 'Old fictional members' not in html
        assert 'Editor Board' in archive.read(root+'index.html').decode()
        assert 'boards.forEach' in archive.read(root+'assets/journal-info.js').decode()


def test_board_allows_more_than_one_hundred_members_and_requires_new_details(client,prepared):
    editor,admin,*_=prepared
    journal=new_draft(client,editor);url=f'/api/v1/editor/journal/info?journal_id={journal["id"]}'
    data=deepcopy(PUBLISHING_INFO)
    base=data['editorial_board'][0]
    data['editorial_board']=[{**base,'first_name':f'Editor {i}','role':'Editorial Board Member','official_email':f'editor{i}@example.com','country':'IN' if i%2 else 'GB'} for i in range(101)]
    saved=client.patch(url,headers=editor,json=data)
    assert saved.status_code==200,saved.text
    assert len(saved.json()['journal_info']['editorial_board'])==101
    for field in ['first_name','last_name','institution','country']:
        incomplete=deepcopy(data);incomplete['editorial_board'][0][field]=''
        response=client.patch(url,headers=editor,json=incomplete)
        assert response.status_code==200,response.text
        failed=client.patch(f'/api/v1/editor/journal/status?journal_id={journal["id"]}',headers=editor,json={'status':'Published'})
        assert failed.status_code==422 and 'Every editor' in failed.json()['detail']
