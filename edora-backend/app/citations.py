"""Build CSL-JSON from saved publication metadata; never use manual citation text."""
from datetime import date,datetime
from app.models import EditorJournal,JournalIssue,JournalVolume

def citation_metadata(db,article,journal=None,issue=None):
    journal=journal or db.get(EditorJournal,article.journal_id)
    issue=issue or (db.get(JournalIssue,article.issue_id) if article.issue_id else None)
    volume=db.get(JournalVolume,issue.volume_id) if issue else None
    meta=article.doi_metadata or {}
    names=article.authors or []
    authors=[]
    for name in names:
        name=name.strip()
        if ',' in name:
            family,given=name.split(',',1);authors.append({'family':family.strip(),'given':given.strip()})
        elif ' ' in name:
            given,family=name.rsplit(' ',1);authors.append({'family':family,'given':given})
        else: authors.append({'literal':name})
    result={'id':str(article.id),'type':'article-journal','title':article.title,'author':authors,'container-title':journal.name}
    if volume: result['volume']=volume.volume
    if issue: result['issue']=issue.number
    if meta.get('journal_pages'): result['page']=meta['journal_pages']
    if article.doi: result['DOI']=article.doi
    stamp=meta.get('publication_date') or (issue.published_at if issue else None)
    if stamp:
        try:
            day=stamp if isinstance(stamp,(datetime,date)) else date.fromisoformat(str(stamp)[:10])
            result['issued']={'date-parts':[[day.year,day.month,day.day]]}
        except ValueError: pass
    return result
