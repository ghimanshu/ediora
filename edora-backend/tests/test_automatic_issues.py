from datetime import date,timedelta
from copy import deepcopy
import pytest
from sqlalchemy import select
from test_api import setup,client,SessionLocal
from test_zenodo import prepared
from app.models import JournalVolume,JournalIssue,JournalArticle,EditorJournal,ArticleDoiRequest
from app.automatic_issues import period

@pytest.mark.parametrize('value,day,expected',[('Monthly',date(2026,2,20),(2,date(2026,2,1),date(2026,2,28))),('Monthly',date(2028,2,20),(2,date(2028,2,1),date(2028,2,29))),('Quarterly',date(2026,5,4),(2,date(2026,4,1),date(2026,6,30))),('Biannually',date(2026,7,1),(2,date(2026,7,1),date(2026,12,31))),('Annually',date(2026,9,1),(1,date(2026,1,1),date(2026,12,31)))])
def test_calendar_periods(value,day,expected): assert period(value,day)==expected


def test_editor_article_assigns_issue_by_date_and_reuses_period(client,prepared):
    editor,admin,journal,article,body=prepared
    with SessionLocal() as db:
        row=db.get(JournalIssue,article['issue_id']);assert row.period_start and row.source_frequency=='Quarterly'
    payload={**body,'title':'May article','doi_metadata':{**body['doi_metadata'],'publication_date':'2026-05-15'}}
    response=client.post(f'/api/v1/editor/articles?journal_id={journal["id"]}',headers=editor,json=payload)
    assert response.status_code==201,response.text
    assert response.json()['issue_number']=='2'
    repeated=client.post(f'/api/v1/editor/articles?journal_id={journal["id"]}',headers=editor,json={**payload,'title':'Same period'})
    assert repeated.json()['issue_id']==response.json()['issue_id']
    issues=client.get(f'/api/v1/editor/issues?volume_id={article["volume_id"]}',headers=editor).json()
    target=next(row for row in issues if row['id']==response.json()['issue_id'])
    assert target['period_start']=='2026-04-01' and target['period_end']=='2026-06-30' and target['automatic']
    missing={**payload,'doi_metadata':{**payload['doi_metadata'],'publication_date':None}}
    assert client.post(f'/api/v1/editor/articles?journal_id={journal["id"]}',headers=editor,json=missing).status_code==422
    manual={"title":"Manual issue","number":"9","volume_id":article['volume_id']}
    assert client.post(f'/api/v1/editor/issues?journal_id={journal["id"]}',headers=editor,json=manual).status_code==403
    assert client.patch(f'/api/v1/editor/issues/{article["issue_id"]}?journal_id={journal["id"]}',headers=editor,json=manual).status_code==403
    assert client.delete(f'/api/v1/editor/issues/{article["issue_id"]}?journal_id={journal["id"]}',headers=editor).status_code==403


def test_activation_requires_exact_confirmation_and_archives_only_same_journal(client,prepared):
    editor,admin,journal,article,body=prepared
    path=f'/api/v1/editor/volumes?journal_id={journal["id"]}'
    payload={'title':'New active','volume':'2','status':'Published'}
    from test_journal_publishing import new_draft
    other=new_draft(client,editor)
    foreign=client.post(f'/api/v1/editor/volumes?journal_id={other["id"]}',headers=editor,json={'title':'Other journal current','volume':'1','status':'Published'})
    assert foreign.status_code==201,foreign.text
    foreign_id=foreign.json()['id']
    request=client.post(f'/api/v1/editor/articles/{article["id"]}/doi-request',headers=editor,json={})
    assert request.status_code==201,request.text

    assert client.post(path,headers=editor,json=payload).status_code==409
    with SessionLocal() as db: assert not db.get(JournalVolume,article['volume_id']).is_archived
    assert client.post(path,headers=editor,json={**payload,'confirm_archive_active':True,'expected_active_volume_ids':[]}).status_code==409
    response=client.post(path,headers=editor,json={**payload,'confirm_archive_active':True,'expected_active_volume_ids':[article['volume_id']]})
    assert response.status_code==201,response.text
    new_id=response.json()['id']
    with SessionLocal() as db:
        old=db.get(JournalVolume,article['volume_id']);assert old.is_archived and old.is_published
        assert not db.get(JournalVolume,foreign_id).is_archived
        assert db.get(ArticleDoiRequest,request.json()['id']).status=='INVALIDATED'
        assert db.get(JournalArticle,article['id']).issue_id==article['issue_id']
        active=db.scalars(select(JournalVolume).where(JournalVolume.journal_id==journal['id'],JournalVolume.is_published.is_(True),JournalVolume.is_archived.is_(False))).all()
        assert [row.id for row in active]==[new_id]
    old_status=f'/api/v1/admin/volumes/{article["volume_id"]}/status'
    assert client.patch(old_status,headers=admin,json={'status':'Published'}).status_code==409
    confirmed=client.patch(old_status,headers=admin,json={'status':'Published','confirm_archive_active':True,'expected_active_volume_ids':[new_id]})
    assert confirmed.status_code==200 and confirmed.json()['status']=='Published'
    archived=client.patch(f'/api/v1/editor/volumes/{article["volume_id"]}/status',headers=editor,json={'status':'Archived'})
    assert archived.status_code==200 and archived.json()['status']=='Archived'


def test_past_automatic_issues_are_in_archives(client,prepared):
    editor,admin,journal,article,body=prepared
    old={**body,'title':'Previous year','doi_metadata':{**body['doi_metadata'],'publication_date':'2020-02-10'}}
    response=client.post(f'/api/v1/editor/articles?journal_id={journal["id"]}',headers=editor,json=old)
    assert response.status_code==201,response.text
    base=f'/api/v1/public/journals/{journal["editor_code"]}/{journal["slug"]}'
    tree=client.get(base+'/archive-tree').json()
    assert any(issue['id']==response.json()['issue_id'] for volume in tree['volumes'] for issue in volume['issues'])
