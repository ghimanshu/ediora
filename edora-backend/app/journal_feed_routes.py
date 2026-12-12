from app.journal_identity import journal_layout, journal_identity
from datetime import datetime, timezone
from urllib.parse import urlsplit, urlencode
from fastapi import APIRouter, Depends, HTTPException, Path, Query
from pydantic import BaseModel
from sqlalchemy import select, func, or_, and_
from sqlalchemy.orm import Session as DBSession
from app.database import get_db
from app.config import settings
from app.citations import citation_metadata
from app.journal_schemas import PublicJournalInfo
from app.article_volume_routes import pdf_response
from app.models import Editor, EditorJournal, JournalIssue, JournalVolume, JournalArticle

router = APIRouter(prefix="/api/v1/public/journals")

class ArticleOutput(BaseModel):
    citation_metadata:dict = {}
    pages: str = ""
    doi_url: str | None = None
    how_to_cite: str
    id: int
    title: str
    authors: list[str]
    abstract: str
    article_url: str | None

class IssueOutput(BaseModel):
    id: int
    title: str
    volume_id: int
    volume_title: str
    volume: str
    number: str
    published_at: datetime
    articles: list[ArticleOutput]

class CurrentFeed(BaseModel):
    editor_code: str
    journal_slug: str
    issue: IssueOutput | None

class ArchivesFeed(BaseModel):
    editor_code: str
    journal_slug: str
    items: list[IssueOutput]
    total: int
    offset: int
    limit: int


def public_journal_id(db, editor_code, journal_slug):
    journal_id = db.scalar(select(EditorJournal.id).join(Editor, Editor.id == EditorJournal.editor_id).where(
        Editor.public_code == editor_code, Editor.role == "editor", Editor.is_active.is_(True), Editor.is_verified.is_(True),
        EditorJournal.slug == journal_slug, EditorJournal.status == "Published"))
    if journal_id is None:
        raise HTTPException(404, "Published journal not found")
    return journal_id

def issue_conditions(journal_id):
    stamp=datetime.now(timezone.utc)
    parent=select(JournalVolume.id).where(JournalVolume.id==JournalIssue.volume_id,JournalVolume.is_published.is_(True),or_(JournalVolume.published_at.is_(None),JournalVolume.published_at<=stamp)).correlate(JournalIssue).exists()
    return (JournalIssue.journal_id==journal_id,JournalIssue.is_published.is_(True),JournalIssue.published_at.is_not(None),JournalIssue.published_at<=stamp,parent)

def archived_condition():
    return or_(and_(JournalIssue.period_end.is_not(None),JournalIssue.period_end<datetime.now(timezone.utc).date()),JournalIssue.is_archived.is_(True),select(JournalVolume.id).where(JournalVolume.id==JournalIssue.volume_id,JournalVolume.is_archived.is_(True)).correlate(JournalIssue).exists())


def serialize_issues(db, issues):
    if not issues:
        return []
    articles = db.scalars(select(JournalArticle).where(JournalArticle.issue_id.in_([issue.id for issue in issues]),
                          JournalArticle.is_published.is_(True)).order_by(JournalArticle.position, JournalArticle.id)).all()
    grouped = {issue.id: [] for issue in issues}
    owner_journal = db.get(EditorJournal, issues[0].journal_id)
    owner = db.get(Editor, owner_journal.editor_id)
    for article in articles:
        try:
            parsed = urlsplit(article.article_url)
            safe_url = article.article_url if parsed.scheme in {"http", "https"} and parsed.netloc and not parsed.username and not parsed.password else None
        except ValueError:
            safe_url = None
        if article.pdf_size:
            safe_url = settings.frontend_url.rstrip("/") + "/api/journal/article-pdf?" + urlencode({"editor_code": owner.public_code, "journal_slug": owner_journal.slug, "article_id": article.id})
        grouped[article.issue_id].append({"citation_metadata":citation_metadata(db,article,owner_journal),"pages":(article.doi_metadata or {}).get("journal_pages", ""),"doi_url":"https://doi.org/"+article.doi if article.doi else None,"id": article.id, "title": article.title, "authors": article.authors,
                                         "how_to_cite": article.how_to_cite, "abstract": article.abstract, "article_url": safe_url})
    return [{"id": issue.id, "volume_id":issue.volume_id,"volume_title":db.get(JournalVolume,issue.volume_id).title, "title": issue.title, "volume": db.get(JournalVolume,issue.volume_id).volume, "number": issue.number,
             "published_at": issue.published_at, "articles": grouped[issue.id]} for issue in issues]

@router.get("/{editor_code}/{journal_slug}/current", response_model=CurrentFeed)
def current(editor_code: str = Path(pattern=r"^[a-z0-9]{8}$"),
            journal_slug: str = Path(min_length=1, max_length=150, pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$"), db: DBSession = Depends(get_db)):
    journal_id = public_journal_id(db, editor_code, journal_slug)
    issue = db.scalar(select(JournalIssue).join(JournalVolume,JournalVolume.id==JournalIssue.volume_id).where(*issue_conditions(journal_id), ~archived_condition()).order_by(JournalVolume.published_at.desc().nullslast(), JournalVolume.id.desc(), JournalIssue.period_start.desc().nullslast(), JournalIssue.published_at.desc(), JournalIssue.id.desc()).limit(1))
    return {"editor_code": editor_code, "journal_slug": journal_slug, "issue": serialize_issues(db, [issue])[0] if issue else None}

@router.get("/{editor_code}/{journal_slug}/archives", response_model=ArchivesFeed)
def archives(editor_code: str = Path(pattern=r"^[a-z0-9]{8}$"),
             journal_slug: str = Path(min_length=1, max_length=150, pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$"),
             offset: int = Query(0, ge=0), limit: int = Query(10, ge=1, le=100), db: DBSession = Depends(get_db)):
    journal_id = public_journal_id(db, editor_code, journal_slug)
    filters = [*issue_conditions(journal_id), archived_condition()]
    total = db.scalar(select(func.count()).select_from(JournalIssue).where(*filters))
    issues = db.scalars(select(JournalIssue).where(*filters).order_by(JournalIssue.published_at.desc(), JournalIssue.id.desc()).offset(offset).limit(limit)).all()
    return {"editor_code": editor_code, "journal_slug": journal_slug, "items": serialize_issues(db, issues), "total": total, "offset": offset, "limit": limit}


@router.get("/{editor_code}/{journal_slug}/articles/{article_id}/pdf")
def public_article_pdf(article_id: int, editor_code: str = Path(pattern=r"^[a-z0-9]{8}$"),
                       journal_slug: str = Path(min_length=1, max_length=150, pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$"), db: DBSession = Depends(get_db)):
    journal_id = public_journal_id(db, editor_code, journal_slug)
    article = db.scalar(select(JournalArticle).join(JournalIssue, JournalIssue.id == JournalArticle.issue_id).where(
        JournalArticle.id == article_id, JournalArticle.journal_id == journal_id, JournalArticle.is_published.is_(True), *issue_conditions(journal_id)))
    if not article:
        raise HTTPException(404, "Published article PDF not found")
    return pdf_response(article, inline=True)

@router.get("/{editor_code}/{journal_slug}/info")
def journal_info(editor_code: str = Path(pattern=r"^[a-z0-9]{8}$"),journal_slug: str = Path(min_length=1,max_length=150,pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$"),db: DBSession=Depends(get_db)):
    journal_id=public_journal_id(db,editor_code,journal_slug)
    journal=db.get(EditorJournal,journal_id)
    editor=db.get(Editor,journal.editor_id)
    from app.author_matrix import author_matrix
    return {"author_matrix": author_matrix(db,journal.id), "show_author_matrix": journal_layout(journal).get("show_author_matrix",False), "editor_code":editor_code,"journal_slug":journal_slug,"journal_info":PublicJournalInfo.model_validate(journal_identity(journal)).model_dump(),"editor_email":editor.email,"updated_at":journal.updated_at}


@router.get("/{editor_code}/{journal_slug}/archive-tree")
def archive_tree(editor_code: str = Path(pattern=r"^[a-z0-9]{8}$"),journal_slug: str = Path(min_length=1,max_length=150,pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$"),db: DBSession=Depends(get_db)):
    journal_id=public_journal_id(db,editor_code,journal_slug)
    issues=db.scalars(select(JournalIssue).join(JournalVolume,JournalVolume.id==JournalIssue.volume_id).where(*issue_conditions(journal_id),archived_condition()).order_by(JournalVolume.published_at.desc().nullslast(),JournalVolume.id.desc(),JournalIssue.published_at.desc(),JournalIssue.id.desc())).all()
    volumes={}
    for issue in serialize_issues(db,issues):
        parent=volumes.setdefault(issue["volume_id"],{"id":issue["volume_id"],"title":issue["volume_title"],"volume":issue["volume"],"issues":[]})
        parent["issues"].append(issue)
    return {"editor_code":editor_code,"journal_slug":journal_slug,"volumes":list(volumes.values())}

@router.get("/{editor_code}/{journal_slug}/publication-tree")
def publication_tree(editor_code: str = Path(pattern=r"^[a-z0-9]{8}$"), journal_slug: str = Path(min_length=1,max_length=150,pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$"), db: DBSession = Depends(get_db)):
    journal_id = public_journal_id(db, editor_code, journal_slug)
    issues = db.scalars(select(JournalIssue).join(JournalVolume, JournalVolume.id == JournalIssue.volume_id).where(*issue_conditions(journal_id)).order_by(JournalVolume.published_at.desc().nullslast(), JournalVolume.id.desc(), JournalIssue.published_at.desc(), JournalIssue.id.desc())).all()
    volumes = {}
    for issue in serialize_issues(db, issues):
        volume = volumes.setdefault(issue["volume_id"], {"id": issue["volume_id"], "title": issue["volume_title"], "volume": issue["volume"], "issues": []})
        volume["issues"].append(issue)
    return {"editor_code": editor_code, "journal_slug": journal_slug, "volumes": list(volumes.values())}


@router.get("/{editor_code}/{journal_slug}/articles/{article_id}")
def public_article_detail(article_id:int,editor_code: str = Path(pattern=r"^[a-z0-9]{8}$"),journal_slug: str = Path(min_length=1,max_length=150,pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$"),db: DBSession=Depends(get_db)):
    journal_id=public_journal_id(db,editor_code,journal_slug)
    article=db.scalar(select(JournalArticle).join(JournalIssue,JournalIssue.id==JournalArticle.issue_id).where(JournalArticle.id==article_id,JournalArticle.journal_id==journal_id,JournalArticle.is_published.is_(True),*issue_conditions(journal_id)))
    if not article: raise HTTPException(404,"Published article not found")
    issue=db.get(JournalIssue,article.issue_id)
    data=serialize_issues(db,[issue])[0]
    result=next(item for item in data.pop("articles") if item["id"]==article.id)
    return {"editor_code":editor_code,"journal_slug":journal_slug,"article":result,"issue":data}
