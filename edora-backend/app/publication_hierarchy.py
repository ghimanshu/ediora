"""Journal -> Volume -> Issue -> Article management shared by editor and admin."""
from datetime import date
from typing import Literal
from fastapi import APIRouter,Depends,HTTPException,Query
from pydantic import BaseModel,ConfigDict,Field,StrictBool,AwareDatetime,model_validator,field_validator
from sqlalchemy import select,func
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import Editor,EditorJournal,JournalVolume,JournalIssue,JournalArticle,now
from app.journal_routes import editor_account,own_journal
from app.routes import current_admin
from app.doi_service import protect_related_publication,protect_article

router=APIRouter(prefix="/api/v1")

def journal_for(db,account,journal_id):
    if account.role=="super_admin":
        journal=db.scalar(select(EditorJournal).where(EditorJournal.id==journal_id).with_for_update())
        if not journal: raise HTTPException(404,"Journal not found")
        return journal
    return own_journal(db,account.id,journal_id)

def accessible(db,account,model,identifier):
    query=select(model).join(EditorJournal,EditorJournal.id==model.journal_id).where(model.id==identifier)
    if account.role!="super_admin": query=query.where(EditorJournal.editor_id==account.id)
    row=db.scalar(query)
    if not row: raise HTTPException(404,"Publication not found")
    return row

class PublicationFields(BaseModel):
    title:str=Field(min_length=1,max_length=200)
    status:Literal["Published","UnPublished","Archived"]|None=None
    is_published:bool=False
    is_archived:bool=False
    published_at:AwareDatetime|None=None
    model_config=ConfigDict(extra="forbid",str_strip_whitespace=True)
    @model_validator(mode="after")
    def normalize_status(self):
        if self.status is not None: self.is_published=self.status!="UnPublished";self.is_archived=self.status=="Archived"
        if not self.is_published: self.is_archived=False
        return self

class VolumeInput(PublicationFields):
    confirm_archive_active:StrictBool=False
    expected_active_volume_ids:list[int]=Field(default_factory=list,max_length=1000)
    volume:str=Field(min_length=1,max_length=40)
    # Compatibility for earlier clients; new screens manage article selection on issues only.
    number:str|None=Field(default=None,max_length=40)
    article_ids:list[int]|None=Field(default=None,max_length=1000)

class IssueInput(PublicationFields):
    volume_id:int=Field(gt=0,strict=True)
    number:str=Field(min_length=1,max_length=40)
    article_ids:list[int]=Field(default_factory=list,max_length=1000)
    @field_validator("article_ids")
    @classmethod
    def unique_articles(cls,values):
        if len(values)!=len(set(values)) or any(v<=0 for v in values): raise ValueError("Select each valid article once")
        return values

def status(row): return "UnPublished" if not row.is_published else "Archived" if row.is_archived else "Published"

def volume_output(db,row):
    issues=db.scalars(select(JournalIssue).where(JournalIssue.volume_id==row.id).order_by(JournalIssue.id)).all()
    articles=db.scalars(select(JournalArticle.id).where(JournalArticle.issue_id.in_([i.id for i in issues])).order_by(JournalArticle.position,JournalArticle.id)).all() if issues else []
    return {"id":row.id,"journal_id":row.journal_id,"journal_name":db.get(EditorJournal,row.journal_id).name,"title":row.title,"volume":row.volume,"status":status(row),"is_published":row.is_published,"is_archived":row.is_archived,"published_at":row.published_at,"created_at":row.created_at,"issue_count":len(issues),"issue_ids":[i.id for i in issues],"article_count":len(articles),"article_ids":articles,"number":issues[0].number if len(issues)==1 else ""}

def issue_output(db,row):
    parent=db.get(JournalVolume,row.volume_id)
    articles=db.scalars(select(JournalArticle.id).where(JournalArticle.issue_id==row.id).order_by(JournalArticle.position,JournalArticle.id)).all()
    from datetime import datetime,timezone
    effective_status=status(row)
    if row.is_published and (parent.is_archived or (row.period_end and row.period_end<datetime.now(timezone.utc).date())): effective_status="Archived"
    return {"id":row.id,"journal_id":row.journal_id,"journal_name":db.get(EditorJournal,row.journal_id).name,"volume_id":parent.id,"volume_title":parent.title,"volume":parent.volume,"title":row.title,"number":row.number,"status":effective_status,"is_published":row.is_published,"is_archived":row.is_archived,"published_at":row.published_at,"created_at":row.created_at,"article_ids":articles,"article_count":len(articles),"period_start":row.period_start,"period_end":row.period_end,"source_frequency":row.source_frequency,"automatic":row.period_start is not None}

def apply_fields(row,data):
    row.title=data.title;row.is_published=data.is_published;row.is_archived=data.is_archived
    row.published_at=(data.published_at or row.published_at or now()) if data.is_published else data.published_at

def legacy_issue(db,parent):
    issues=db.scalars(select(JournalIssue).where(JournalIssue.volume_id==parent.id)).all()
    if len(issues)>1: raise HTTPException(422,"This volume has multiple issues. Select an issue explicitly.")
    if issues: return issues[0]
    issue=JournalIssue(journal_id=parent.journal_id,volume_id=parent.id,title=parent.title,volume=parent.volume,number="1",is_published=parent.is_published,is_archived=parent.is_archived,published_at=parent.published_at)
    db.add(issue);db.flush();return issue

def assign_articles(db,journal,issue,ids):
    if len(ids)!=len(set(ids)) or any(i<=0 for i in ids): raise HTTPException(422,"Select each valid article once")
    selected=db.scalars(select(JournalArticle).where(JournalArticle.journal_id==journal.id,JournalArticle.id.in_(ids))).all()
    if len(selected)!=len(ids): raise HTTPException(404,"One or more articles do not belong to this journal")
    if any(a.issue_id is not None and a.issue_id!=issue.id for a in selected): raise HTTPException(409,"An article already belongs to another issue. Remove it there first.")
    current=db.scalars(select(JournalArticle).where(JournalArticle.issue_id==issue.id)).all()
    for article in current:
        if article.id not in ids: protect_article(db,article);article.issue_id=None;article.position=0
    by_id={a.id:a for a in selected}
    for position,identifier in enumerate(ids):
        article=by_id[identifier]
        if article.issue_id!=issue.id: protect_article(db,article)
        article.issue_id=issue.id;article.position=position

def invalidate_preparations(db,issue_ids):
    from app.models import ArticleDoiRequest
    from app.doi_service import event
    if not issue_ids: return
    rows=db.scalars(select(ArticleDoiRequest).join(JournalArticle,JournalArticle.id==ArticleDoiRequest.article_id).where(JournalArticle.issue_id.in_(issue_ids),ArticleDoiRequest.status.in_(["REQUESTED","READY_TO_PUBLISH","FAILED"]))).all()
    for row in rows:
        if row.published_at or row.checkpoint in {"PUBLISHING","VERIFYING","ZENODO_PUBLISHED"}: continue
        event(row,"INVALIDATED","PUBLICATION_HIERARCHY_CHANGED","Volume or issue details changed. Prepare and review the article again.")
        row.publish_approved_by=None;row.next_check_at=None

def save_volume(db,account,data,journal_id,identifier=None):
    journal=journal_for(db,account,journal_id);protect_related_publication(db,journal.id)
    row=accessible(db,account,JournalVolume,identifier) if identifier else JournalVolume(journal_id=journal.id)
    if row.journal_id!=journal.id: raise HTTPException(404,"Volume not found in this journal")
    if data.article_ids is not None:
        if len(data.article_ids)!=len(set(data.article_ids)) or any(identifier<=0 for identifier in data.article_ids): raise HTTPException(422,"Select each valid article once")
        count=db.scalar(select(func.count()).select_from(JournalArticle).where(JournalArticle.journal_id==journal.id,JournalArticle.id.in_(data.article_ids)))
        if count!=len(data.article_ids): raise HTTPException(404,"Article not found in this journal")

    if data.is_published and not data.is_archived:
        from app.automatic_issues import activate_volume
        activate_volume(db,journal,row,data)
    apply_fields(row,data);row.volume=data.volume;db.add(row);db.flush()
    for issue in db.scalars(select(JournalIssue).where(JournalIssue.volume_id==row.id)): issue.volume=row.volume
    if account.role!="super_admin" and data.article_ids is not None:
        from app.automatic_issues import automatic_issue
        selected=db.scalars(select(JournalArticle).where(JournalArticle.id.in_(data.article_ids),JournalArticle.journal_id==journal.id)).all()
        if len(selected)!=len(set(data.article_ids)): raise HTTPException(404,"Article not found in this journal")
        current=db.scalars(select(JournalArticle).join(JournalIssue,JournalIssue.id==JournalArticle.issue_id).where(JournalIssue.volume_id==row.id)).all()
        for article in current:
            if article.id not in data.article_ids: protect_article(db,article);article.issue_id=None;article.position=0
        for article in selected:
            previous=db.get(JournalIssue,article.issue_id) if article.issue_id else None
            if previous and previous.volume_id!=row.id: raise HTTPException(409,"An article already belongs to another volume. Move it from the article edit page.")
            target=automatic_issue(db,journal,row,(article.doi_metadata or {}).get("publication_date"))
            if article.issue_id!=target.id: protect_article(db,article)
            article.issue_id=target.id
    elif account.role=="super_admin" and (data.number is not None or data.article_ids is not None):
        issue=legacy_issue(db,row);issue.title=row.title;issue.volume=row.volume;issue.number=data.number if data.number is not None else issue.number
        apply_fields(issue,data)
        if data.article_ids is not None: assign_articles(db,journal,issue,data.article_ids)
    invalidate_preparations(db,[issue.id for issue in db.scalars(select(JournalIssue).where(JournalIssue.volume_id==row.id))])
    journal.updated_at=now();db.commit();return volume_output(db,row)

def save_issue(db,account,data,journal_id,identifier=None):
    journal=journal_for(db,account,journal_id);protect_related_publication(db,journal.id)
    parent=accessible(db,account,JournalVolume,data.volume_id)
    if parent.journal_id!=journal.id: raise HTTPException(422,"Issue and volume must belong to the same journal")
    row=accessible(db,account,JournalIssue,identifier) if identifier else JournalIssue(journal_id=journal.id,volume_id=parent.id)
    if row.journal_id!=journal.id: raise HTTPException(404,"Issue not found in this journal")
    if row.volume_id!=parent.id: raise HTTPException(409,"An existing issue cannot be moved to another volume")
    if row.period_start is not None: raise HTTPException(409,"Automatic issues are managed by the journal frequency and article publication dates")
    apply_fields(row,data);row.number=data.number;row.volume=parent.volume;db.add(row);db.flush();assign_articles(db,journal,row,data.article_ids)
    invalidate_preparations(db,[row.id])
    journal.updated_at=now();db.commit();return issue_output(db,row)

class PublicationStatusUpdate(BaseModel):
    model_config=ConfigDict(extra="forbid")
    status:Literal["Published","UnPublished"]


class VolumeStatusUpdate(BaseModel):
    model_config=ConfigDict(extra="forbid")
    status:Literal["Published","UnPublished","Archived"]
    confirm_archive_active:StrictBool=False
    expected_active_volume_ids:list[int]=Field(default_factory=list,max_length=1000)


def change_publication_status(db,account,model,identifier,data):
    row=accessible(db,account,model,identifier)
    journal=journal_for(db,account,row.journal_id)
    protect_related_publication(db,journal.id)
    if model is JournalVolume and data.status=="Published":
        from app.automatic_issues import activate_volume
        activate_volume(db,journal,row,data)
        row.is_archived=False
    if model is JournalVolume and data.status=="Archived": row.is_archived=True
    # Retain the archive flag while hidden so switching back on restores Archives.
    row.is_published=data.status!="UnPublished"
    if row.is_published and row.published_at is None: row.published_at=now()
    issue_ids=[row.id] if model is JournalIssue else list(db.scalars(select(JournalIssue.id).where(JournalIssue.volume_id==row.id)))
    invalidate_preparations(db,issue_ids)
    journal.updated_at=now();db.commit()
    return issue_output(db,row) if model is JournalIssue else volume_output(db,row)


def register_scope(scope,dependency):
    prefix="/"+scope
    @router.get(prefix+"/publication-journals")
    def choices(account:Editor=Depends(dependency),db:Session=Depends(get_db)):
        query=select(EditorJournal).order_by(EditorJournal.name)
        if account.role!="super_admin": query=query.where(EditorJournal.editor_id==account.id)
        from app.journal_schemas import JournalInfo
        return [{"id":j.id,"name":j.name,"editor_id":j.editor_id,"editor_name":db.get(Editor,j.editor_id).email,"frequency":JournalInfo.model_validate(j.journal_info or {}).frequency} for j in db.scalars(query)]
    @router.get(prefix+"/volumes")
    def volumes(journal_id:int|None=Query(None,gt=0),date_from:date|None=None,date_to:date|None=None,status_filter:str=Query("",alias="status"),search:str=Query("",max_length=200),account:Editor=Depends(dependency),db:Session=Depends(get_db)):
        from app.article_volume_routes import created_range
        query=select(JournalVolume).join(EditorJournal,EditorJournal.id==JournalVolume.journal_id).where(*created_range(JournalVolume.created_at,date_from,date_to))
        if account.role!="super_admin": query=query.where(EditorJournal.editor_id==account.id)
        if journal_id: journal_for(db,account,journal_id);query=query.where(JournalVolume.journal_id==journal_id)
        if search: query=query.where(func.lower(JournalVolume.title).contains(search.lower(),autoescape=True))
        rows=db.scalars(query.order_by(JournalVolume.created_at.desc(),JournalVolume.id.desc())).all()
        return [volume_output(db,r) for r in rows if not status_filter or status(r)==status_filter]
    @router.get(prefix+"/issues")
    def issues(journal_id:int|None=Query(None,gt=0),volume_id:int|None=Query(None,gt=0),date_from:date|None=None,date_to:date|None=None,status_filter:str=Query("",alias="status"),search:str=Query("",max_length=200),account:Editor=Depends(dependency),db:Session=Depends(get_db)):
        from app.article_volume_routes import created_range
        query=select(JournalIssue).join(EditorJournal,EditorJournal.id==JournalIssue.journal_id).where(*created_range(JournalIssue.created_at,date_from,date_to))
        if account.role!="super_admin": query=query.where(EditorJournal.editor_id==account.id)
        if journal_id: journal_for(db,account,journal_id);query=query.where(JournalIssue.journal_id==journal_id)
        if volume_id: accessible(db,account,JournalVolume,volume_id);query=query.where(JournalIssue.volume_id==volume_id)
        if search: query=query.where(func.lower(JournalIssue.title).contains(search.lower(),autoescape=True))
        rows=db.scalars(query.order_by(JournalIssue.created_at.desc(),JournalIssue.id.desc())).all()
        return [issue_output(db,r) for r in rows if not status_filter or status(r)==status_filter]
    @router.get(prefix+"/volumes/{identifier}")
    def volume_detail(identifier:int,account:Editor=Depends(dependency),db:Session=Depends(get_db)): return volume_output(db,accessible(db,account,JournalVolume,identifier))
    @router.get(prefix+"/issues/{identifier}")
    def issue_detail(identifier:int,account:Editor=Depends(dependency),db:Session=Depends(get_db)): return issue_output(db,accessible(db,account,JournalIssue,identifier))
    @router.post(prefix+"/volumes",status_code=201)
    def create_volume(data:VolumeInput,journal_id:int=Query(gt=0),account:Editor=Depends(dependency),db:Session=Depends(get_db)): return save_volume(db,account,data,journal_id)
    @router.patch(prefix+"/volumes/{identifier}")
    def edit_volume(identifier:int,data:VolumeInput,journal_id:int=Query(gt=0),account:Editor=Depends(dependency),db:Session=Depends(get_db)): return save_volume(db,account,data,journal_id,identifier)
    @router.post(prefix+"/issues",status_code=201)
    def create_issue(data:IssueInput,journal_id:int=Query(gt=0),account:Editor=Depends(dependency),db:Session=Depends(get_db)):
        if account.role!="super_admin": raise HTTPException(403,"Issues are detected automatically from journal frequency")
        return save_issue(db,account,data,journal_id)
    @router.patch(prefix+"/issues/{identifier}")
    def edit_issue(identifier:int,data:IssueInput,journal_id:int=Query(gt=0),account:Editor=Depends(dependency),db:Session=Depends(get_db)):
        if account.role!="super_admin": raise HTTPException(403,"Issues are detected automatically from journal frequency")
        return save_issue(db,account,data,journal_id,identifier)
    @router.patch(prefix+"/volumes/{identifier}/status")
    def volume_status(identifier:int,data:VolumeStatusUpdate,account:Editor=Depends(dependency),db:Session=Depends(get_db)):
        return change_publication_status(db,account,JournalVolume,identifier,data)
    @router.patch(prefix+"/issues/{identifier}/status")
    def issue_status(identifier:int,data:PublicationStatusUpdate,account:Editor=Depends(dependency),db:Session=Depends(get_db)):
        if account.role!="super_admin": raise HTTPException(403,"Issues are detected automatically from journal frequency")
        issue=accessible(db,account,JournalIssue,identifier)
        if issue.period_start is not None: raise HTTPException(409,"Automatic issue status follows its volume and calendar period")
        return change_publication_status(db,account,JournalIssue,identifier,data)
    @router.delete(prefix+"/issues/{identifier}",status_code=204)
    def delete_issue(identifier:int,journal_id:int=Query(gt=0),account:Editor=Depends(dependency),db:Session=Depends(get_db)):
        if account.role!="super_admin": raise HTTPException(403,"Issues are detected automatically from journal frequency")
        journal=journal_for(db,account,journal_id);protect_related_publication(db,journal.id);issue=accessible(db,account,JournalIssue,identifier)
        if issue.journal_id!=journal.id: raise HTTPException(404,"Issue not found")
        for article in db.scalars(select(JournalArticle).where(JournalArticle.issue_id==issue.id)):
            protect_article(db,article);article.issue_id=None;article.position=0
        db.flush();db.delete(issue);journal.updated_at=now();db.commit()
    @router.delete(prefix+"/volumes/{identifier}",status_code=204)
    def delete_volume(identifier:int,journal_id:int=Query(gt=0),account:Editor=Depends(dependency),db:Session=Depends(get_db)):
        journal=journal_for(db,account,journal_id);protect_related_publication(db,journal.id);row=accessible(db,account,JournalVolume,identifier)
        if row.journal_id!=journal.id: raise HTTPException(404,"Volume not found")
        if db.scalar(select(JournalIssue.id).where(JournalIssue.volume_id==row.id)): raise HTTPException(409,"Delete or move this volume's issues before deleting the volume")
        db.delete(row);journal.updated_at=now();db.commit()
register_scope("editor",editor_account)
register_scope("admin",current_admin)
