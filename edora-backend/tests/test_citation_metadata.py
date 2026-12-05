from datetime import date
from test_api import setup,client,SessionLocal
from test_zenodo import prepared
from app.models import JournalArticle,JournalIssue,JournalVolume
from app.citations import citation_metadata


def test_citations_use_saved_article_and_publication_data_not_editor_text(client,prepared):
    editor,admin,journal,article,*_=prepared
    with SessionLocal() as db:
        row=db.get(JournalArticle,article['id']);row.authors=['Jain, Himanshu','Rema Jain'];row.how_to_cite='MANUAL TEXT MUST NOT FORMAT CITATIONS';row.doi_metadata={**row.doi_metadata,'journal_pages':'12-25','publication_date':'2026-03-15'}
        db.commit();data=citation_metadata(db,row)
        assert data['author']==[{'family':'Jain','given':'Himanshu'},{'family':'Jain','given':'Rema'}]
        assert data['container-title']==journal['name'] and data['page']=='12-25'
        assert data['issued']['date-parts']==[[2026,3,15]]
        assert 'MANUAL TEXT' not in str(data)
    base=f'/api/v1/public/journals/{journal["editor_code"]}/{journal["slug"]}'
    public=client.get(base+'/current').json()['issue']['articles'][0]['citation_metadata']
    assert public==data
    detail=client.get(base+f'/articles/{article["id"]}').json()['article']['citation_metadata']
    assert detail==data
    assert client.get(f'/api/v1/editor/articles/{article["id"]}',headers=editor).json()['citation_metadata']==data
