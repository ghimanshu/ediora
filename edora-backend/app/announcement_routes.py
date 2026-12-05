from datetime import date,datetime,timezone
from fastapi import APIRouter,Depends,HTTPException,Query,Path
from pydantic import BaseModel,ConfigDict,Field,field_validator,model_validator
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import Editor,EditorJournal,EditorJournalPage,JournalAnnouncement,now
from app.journal_routes import editor_account
from app.routes import current_admin
from app.publication_hierarchy import accessible,journal_for
from app.journal_feed_routes import public_journal_id
from app.page_schemas import PageInput
router=APIRouter(prefix="/api/v1")

class AnnouncementInput(BaseModel):
    journal_id:int=Field(gt=0)
    title:str=Field(min_length=1,max_length=200)
    start_date:date
    end_date:date
    content_html:str=Field(max_length=100000)
    model_config=ConfigDict(extra="forbid",str_strip_whitespace=True)
    @field_validator("content_html")
    @classmethod
    def safe_html(cls,value): return PageInput(title="Announcement",slug="announcement",content_html=value).content_html
    @model_validator(mode="after")
    def dates(self):
        if self.end_date<self.start_date: raise ValueError("End date must be on or after start date")
        return self

def today(): return datetime.now(timezone.utc).date()
def output(db,row):
    journal=db.get(EditorJournal,row.journal_id);editor=db.get(Editor,journal.editor_id)
    return {"id":row.id,"journal_id":row.journal_id,"journal_name":journal.name,"editor_id":editor.id,"editor_name":f"{editor.first_name} {editor.last_name}","title":row.title,"start_date":row.start_date,"end_date":row.end_date,"content_html":row.content_html,"status":"Scheduled" if today()<row.start_date else "Expired" if today()>row.end_date else "Active","created_at":row.created_at,"updated_at":row.updated_at}

def save(db,account,data,identifier=None):
    journal=journal_for(db,account,data.journal_id)
    row=accessible(db,account,JournalAnnouncement,identifier) if identifier else JournalAnnouncement(journal_id=journal.id,created_by=account.id)
    if row.journal_id!=journal.id: raise HTTPException(409,"An announcement cannot be moved to a different journal")
    for key,value in data.model_dump(exclude={"journal_id"}).items(): setattr(row,key,value)
    row.updated_at=now();db.add(row)
    pages=db.scalars(select(EditorJournalPage).where(EditorJournalPage.journal_id==journal.id)).all()
    if not any(page.slug=="announcements" for page in pages):
        db.add(EditorJournalPage(journal_id=journal.id,title="Announcements",slug="announcements",content_html="<h1>Announcements</h1>",source_type="editor",menu_group="",position=max((page.position for page in pages),default=-1)+1))
    journal.updated_at=now();db.commit();return output(db,row)

def register(scope,dependency):
    prefix=f"/{scope}/announcements"
    @router.get(prefix)
    def listing(journal_id:int|None=Query(None,gt=0),editor_id:int|None=Query(None,gt=0),status:str="",search:str=Query("",max_length=200),account:Editor=Depends(dependency),db:Session=Depends(get_db)):
        query=select(JournalAnnouncement).join(EditorJournal,EditorJournal.id==JournalAnnouncement.journal_id)
        if account.role!="super_admin": query=query.where(EditorJournal.editor_id==account.id)
        if journal_id: journal_for(db,account,journal_id);query=query.where(JournalAnnouncement.journal_id==journal_id)
        if editor_id: query=query.where(EditorJournal.editor_id==editor_id)
        if search: query=query.where(JournalAnnouncement.title.icontains(search,autoescape=True))
        rows=db.scalars(query.order_by(JournalAnnouncement.created_at.desc(),JournalAnnouncement.id.desc())).all()
        return [item for row in rows if (item:=output(db,row)) and (not status or item["status"]==status)]
    @router.get(prefix+"/{identifier}")
    def detail(identifier:int,account:Editor=Depends(dependency),db:Session=Depends(get_db)):return output(db,accessible(db,account,JournalAnnouncement,identifier))
    @router.post(prefix,status_code=201)
    def create(data:AnnouncementInput,account:Editor=Depends(dependency),db:Session=Depends(get_db)):return save(db,account,data)
    @router.patch(prefix+"/{identifier}")
    def edit(identifier:int,data:AnnouncementInput,account:Editor=Depends(dependency),db:Session=Depends(get_db)):return save(db,account,data,identifier)
    @router.delete(prefix+"/{identifier}",status_code=204)
    def remove(identifier:int,account:Editor=Depends(dependency),db:Session=Depends(get_db)):
        row=accessible(db,account,JournalAnnouncement,identifier);journal=journal_for(db,account,row.journal_id);db.delete(row);journal.updated_at=now();db.commit()
register("editor",editor_account)
register("admin",current_admin)

@router.get("/public/journals/{editor_code}/{journal_slug}/announcements")
def public_announcements(editor_code:str=Path(pattern=r"^[a-z0-9]{8}$"),journal_slug:str=Path(min_length=1,max_length=150,pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$"),db:Session=Depends(get_db)):
    journal_id=public_journal_id(db,editor_code,journal_slug)
    rows=db.scalars(select(JournalAnnouncement).where(JournalAnnouncement.journal_id==journal_id,JournalAnnouncement.start_date<=today(),JournalAnnouncement.end_date>=today()).order_by(JournalAnnouncement.start_date.desc(),JournalAnnouncement.id.desc())).all()
    return {"editor_code":editor_code,"journal_slug":journal_slug,"items":[{"id":row.id,"title":row.title,"start_date":row.start_date,"end_date":row.end_date,"content_html":row.content_html} for row in rows]}
