from copy import deepcopy
import pytest
from test_api import setup,client,SessionLocal,PUBLISHING_INFO
from test_zenodo import prepared
from app.models import EditorJournal


def new_draft(client,editor):
    template=client.get('/api/v1/templates',headers=editor).json()[0]['id']
    response=client.post('/api/v1/editor/journal',headers=editor,json={'name':'Required information','template_id':template,'new_pages':[{'title':'Home','slug':'home','content_html':'<p>Home</p>'}]})
    assert response.status_code==201,response.text
    return response.json()


def test_missing_details_block_every_publish_path_and_leave_draft(client,prepared):
    editor,admin,*_=prepared
    journal=new_draft(client,editor)
    url=f'/api/v1/editor/journal/status?journal_id={journal["id"]}'
    for path,headers in [(url,editor),(f'/api/v1/admin/editor-journals/{journal["id"]}/status',admin)]:
        response=client.patch(path,headers=headers,json={'status':'Published'})
        assert response.status_code==422,response.text
        for label in ['Journal level','Editor board','Frequency','Language','Review process','Access','Copyright']: assert label in response.json()['detail']
    assert client.get(f'/api/v1/editor/journal?journal_id={journal["id"]}',headers=editor).json()['status']=='Draft'
    info_url=f'/api/v1/editor/journal/info?journal_id={journal["id"]}'
    for field in ['journal_level','editorial_board','frequency','languages','review_process','access','copyright']:
        data=deepcopy(PUBLISHING_INFO);data[field]=[] if field in {'languages','editorial_board'} else ''
        saved=client.patch(info_url,headers=editor,json=data)
        assert saved.status_code==200,saved.text
        response=client.patch(url,headers=editor,json={'status':'Published'})
        assert response.status_code==422,(field,response.text)


def test_board_roles_contacts_multilanguage_and_published_edits(client,prepared):
    editor,admin,*_=prepared
    journal=new_draft(client,editor)
    info_url=f'/api/v1/editor/journal/info?journal_id={journal["id"]}'
    data=deepcopy(PUBLISHING_INFO)
    data['languages']=['English','Hindi']
    data['editorial_board']=[{'role':role,'first_name':'Member','last_name':str(index),'official_email':f'member{index}@example.com','institution':'University','country':'IN' if index==0 else 'GB'} for index,role in enumerate(['Editor-in-Chief','Managing Editor','Associate Editor','Editorial Board Member'])]
    saved=client.patch(info_url,headers=editor,json=data)
    assert saved.status_code==200,saved.text
    assert saved.json()['journal_info']['language']=='English, Hindi'
    assert saved.json()['journal_info']['editor_in_chief']=='Member 0'
    assert all(member['phone']=='' for member in saved.json()['journal_info']['editorial_board'])
    response=client.patch(f'/api/v1/editor/journal/status?journal_id={journal["id"]}',headers=editor,json={'status':'Published'})
    assert response.status_code==200,response.text
    assert client.patch(info_url,headers=editor,json={**data,'copyright':''}).status_code==422
    assert client.get(f'/api/v1/editor/journal?journal_id={journal["id"]}',headers=editor).json()['journal_info']['copyright']=='CC-BY 4.0'
    base=f'/api/v1/public/journals/{journal["editor_code"]}/{journal["slug"]}'
    for path in [base,base+'/info']:
        public=client.get(path)
        assert public.status_code==200,public.text
        members=public.json()['journal_info']['editorial_board']
        assert len(members)==4 and members[0]['name']=='Member 0'
        assert all('email' not in member and 'phone' not in member for member in members)
    from io import BytesIO
    from zipfile import ZipFile
    exported=client.get(f'/api/v1/admin/editor-journals/{journal["id"]}/export',headers=admin)
    assert exported.status_code==200,exported.text
    with ZipFile(BytesIO(exported.content)) as archive:
        home=archive.read(journal['slug']+'/index.html').decode()
        for value in ['International','English, Hindi','Open','Member 0']: assert value in home
        assert 'member0@example.com' not in home
    assert client.patch(f'/api/v1/admin/editor-journals/{journal["id"]}/status',headers=admin,json={'status':'NotPublished'}).status_code==200
    assert client.patch(f'/api/v1/admin/editor-journals/{journal["id"]}/status',headers=admin,json={'status':'Published'}).status_code==200


@pytest.mark.parametrize('member',[{'name':'','email':'member@example.com'},{'name':'Member','email':''},{'name':'Member','email':'not-an-email'},{'name':'Member','email':'member@example.com','role':'Invalid'}])
def test_each_board_member_requires_name_valid_email_and_role(client,prepared,member):
    editor,admin,journal,*_=prepared
    response=client.patch(f'/api/v1/editor/journal/info?journal_id={journal["id"]}',headers=editor,json={**PUBLISHING_INFO,'editorial_board':[member]})
    assert response.status_code==422,response.text


def test_single_selection_fields_and_unique_languages(client,prepared):
    editor,admin,journal,*_=prepared
    url=f'/api/v1/editor/journal/info?journal_id={journal["id"]}'
    for field,values in [('frequency',['Monthly','Annually']),('review_process',['Single Blind','Double Blind']),('access',['Open','Gold']),('journal_level',['National','International']),('languages',['English','english'])]:
        response=client.patch(url,headers=editor,json={**PUBLISHING_INFO,field:values})
        assert response.status_code==422,(field,response.text)


def test_legacy_published_journal_must_complete_info_before_deploying(client,prepared):
    editor,admin,journal,*_=prepared
    with SessionLocal() as db:
        record=db.get(EditorJournal,journal['id']);record.journal_info={};db.commit()
    current=client.get(f'/api/v1/editor/journal?journal_id={journal["id"]}',headers=editor).json()
    response=client.post(f'/api/v1/editor/journal/deployments?journal_id={journal["id"]}',headers=editor,json={'expected_updated_at':current['updated_at'],'expected_page_count':4})
    assert response.status_code==422 and 'Complete Journal Info' in response.json()['detail']
