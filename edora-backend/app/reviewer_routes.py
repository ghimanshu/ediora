from datetime import date, datetime, timezone
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, EmailStr, Field, field_validator
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import Editor, EditorJournal, JournalArticle, ReviewerProfile, ReviewerAssignment, JournalAccount, JournalDeployment, ArticleWorkflowEmail, now
from app.routes import current_editor, verification_email, GENERIC
from app.journal_routes import editor_account
from app.security import password_hasher
from app.notifications import notify
from app.config import settings

router = APIRouter(prefix="/api/v1")

class ReviewerRegistration(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    email: EmailStr = Field(max_length=254)
    phone: str = Field(default="", max_length=25, pattern=r"^(?:\+?[0-9 ()-]{7,25})?$")
    expertise: list[str] = Field(min_length=1, max_length=30)
    password: str = Field(min_length=6, max_length=128)
    @field_validator("name")
    @classmethod
    def check_name(cls, value):
        if not value.strip(): raise ValueError("Name is required")
        return value.strip()
    @field_validator("expertise")
    @classmethod
    def check_expertise(cls, value):
        if any(not x.strip() or len(x.strip()) > 120 for x in value): raise ValueError("Invalid expertise")
        return list(dict.fromkeys(x.strip() for x in value))
    @field_validator("password")
    @classmethod
    def check_password(cls, value):
        if not any("a" <= c.lower() <= "z" for c in value) or not any("0" <= c <= "9" for c in value): raise ValueError("Use a letter and a number")
        return value

@router.post("/auth/register-reviewer", status_code=202)
def register_reviewer(data: ReviewerRegistration, db: Session = Depends(get_db)):
    raise HTTPException(410, "Register as a reviewer through a published journal")

def reviewer_account(user: Editor = Depends(current_editor)):
    if user.role != "reviewer": raise HTTPException(403, "Reviewer account required")
    return user

def owned_article(db, editor, article_id):
    query=select(JournalArticle).join(EditorJournal, EditorJournal.id == JournalArticle.journal_id).where(JournalArticle.id == article_id)
    if editor.role != "super_admin": query=query.where(EditorJournal.editor_id == editor.id)
    article=db.scalar(query)
    if not article: raise HTTPException(404, "Article not found")
    return article

@router.get("/editor/reviewers")
def reviewers(article_id: int | None = None, editor: Editor = Depends(editor_account), db: Session = Depends(get_db)):
    rows = db.execute(select(Editor, ReviewerProfile).join(ReviewerProfile, ReviewerProfile.reviewer_id == Editor.id).where(Editor.role == "reviewer", Editor.is_active.is_(True), Editor.is_verified.is_(True)).order_by(Editor.first_name)).all()
    article = owned_article(db, editor, article_id) if article_id else None
    return [{"id": u.id, "name": u.first_name, "expertise": p.expertise} for u,p in rows if not db.get(JournalAccount,u.id) or (article and db.get(JournalAccount,u.id).journal_id == article.journal_id)]

class AssignmentInput(BaseModel):
    reviewer_id: int = Field(gt=0)
    due_date: date

    @field_validator("due_date")
    @classmethod
    def validate_due_date(cls, value):
        if value < datetime.now(timezone.utc).date(): raise ValueError("Choose today or a future date")
        return value

@router.get("/editor/articles/{article_id}/reviewers")
def article_reviewers(article_id: int, editor: Editor = Depends(editor_account), db: Session = Depends(get_db)):
    owned_article(db, editor, article_id)
    rows=db.execute(select(ReviewerAssignment,Editor).join(Editor,Editor.id==ReviewerAssignment.reviewer_id).where(ReviewerAssignment.article_id==article_id)).all()
    return [{"id":a.id,"reviewer_id":u.id,"name":u.first_name,"comments":a.comments,"submitted_at":a.submitted_at,"due_date":a.due_date,"revoked_at":a.revoked_at,"review_source":a.review_source} for a,u in rows]

def create_assignment(db, article, reviewer, editor, due_date):
    membership=db.get(JournalAccount,reviewer.id)
    if membership and membership.journal_id != article.journal_id: raise HTTPException(403,"Reviewer belongs to another journal")
    if article.status != "Submitted": raise HTTPException(409,"Only submitted articles can be assigned for review")
    if not article.reviewer_manuscript or article.reviewer_manuscript_type not in {"docx","pdf"}: raise HTTPException(422,"Upload an anonymized manuscript before assigning a reviewer")
    row=ReviewerAssignment(article_id=article.id,reviewer_id=reviewer.id,due_date=due_date)
    db.add(row); db.flush()
    journal=db.get(EditorJournal,article.journal_id)
    notify(db,reviewer,"Article assigned for review",f"Review {article.title} by {due_date.isoformat()}.","/reviewer")
    deployment=db.scalar(select(JournalDeployment).where(JournalDeployment.journal_id==journal.id,JournalDeployment.status=="Deployed",JournalDeployment.live_url!="").order_by(JournalDeployment.deployed_at.desc()).limit(1))
    review_url=deployment.live_url if deployment else settings.frontend_url.rstrip("/")+"/"+db.get(Editor,journal.editor_id).public_code+"/"+journal.slug
    context={"reviewer_name":reviewer.first_name,"article_title":article.title,"journal_name":journal.name,"journal_description":(journal.journal_info or {}).get("description", ""),"due_date":due_date.isoformat(),"review_url":review_url,"editor_email":db.get(Editor,journal.editor_id).email,"assignment_id":row.id}
    db.add(ArticleWorkflowEmail(article_id=article.id,event_key=f"reviewer-assignment-{row.id}",recipient=reviewer.email,template="reviewer_assignment",context=context))
    return row

@router.post("/editor/articles/{article_id}/reviewers", status_code=201)
def assign(article_id: int, data: AssignmentInput, editor: Editor = Depends(editor_account), db: Session = Depends(get_db)):
    article=owned_article(db,editor,article_id)
    reviewer=db.scalar(select(Editor).where(Editor.id==data.reviewer_id,Editor.role=="reviewer",Editor.is_verified.is_(True),Editor.is_active.is_(True)))
    if not reviewer: raise HTTPException(404,"Reviewer not found")
    try:
        row=create_assignment(db,article,reviewer,editor,data.due_date);db.commit()
    except IntegrityError:
        db.rollback();raise HTTPException(409,"Reviewer has already been assigned to this article")
    return {"id":row.id,"message":"Reviewer assigned; email queued."}

@router.post("/editor/articles/{article_id}/reviewers/{assignment_id}/reassign", status_code=201)
def reassign(article_id:int,assignment_id:int,data:AssignmentInput,editor:Editor=Depends(editor_account),db:Session=Depends(get_db)):
    article=owned_article(db,editor,article_id)
    old=db.scalar(select(ReviewerAssignment).where(ReviewerAssignment.id==assignment_id,ReviewerAssignment.article_id==article.id).with_for_update())
    if not old: raise HTTPException(404,"Assignment not found")
    if old.submitted_at or old.revoked_at: raise HTTPException(409,"Only an active, unreviewed assignment can be reassigned")
    if old.due_date and old.due_date >= datetime.now(timezone.utc).date(): raise HTTPException(409,"Reassignment is available after the review deadline")
    reviewer=db.scalar(select(Editor).where(Editor.id==data.reviewer_id,Editor.role=="reviewer",Editor.is_verified.is_(True),Editor.is_active.is_(True)))
    if not reviewer: raise HTTPException(404,"Reviewer not found")
    try:
        old.revoked_at=now();row=create_assignment(db,article,reviewer,editor,data.due_date);db.commit()
    except IntegrityError:
        db.rollback();raise HTTPException(409,"Reviewer has already been assigned to this article")
    return {"id":row.id,"message":"Assignment reassigned; email queued."}

@router.get("/reviewer/articles")
def my_articles(user: Editor = Depends(reviewer_account), db: Session = Depends(get_db)):
    rows=db.execute(select(ReviewerAssignment,JournalArticle).join(JournalArticle,JournalArticle.id==ReviewerAssignment.article_id).where(ReviewerAssignment.reviewer_id==user.id,ReviewerAssignment.revoked_at.is_(None)).order_by(ReviewerAssignment.created_at.desc())).all()
    return [{"id":a.id,"title":article.title,"submitted_at":a.submitted_at,"comments":a.comments,"due_date":a.due_date,"has_word":article.reviewer_manuscript_type=="docx","has_pdf":article.reviewer_manuscript_type=="pdf"} for a,article in rows]

def my_assignment(db,user,assignment_id,lock=False):
    query=select(ReviewerAssignment,JournalArticle).join(JournalArticle,JournalArticle.id==ReviewerAssignment.article_id).where(ReviewerAssignment.id==assignment_id,ReviewerAssignment.reviewer_id==user.id,ReviewerAssignment.revoked_at.is_(None))
    result=db.execute(query.with_for_update() if lock else query).first()
    if not result: raise HTTPException(404,"Assignment not found")
    return result

@router.get("/reviewer/articles/{assignment_id}/document")
def document(assignment_id:int,user:Editor=Depends(reviewer_account),db:Session=Depends(get_db)):
    assignment,article=my_assignment(db,user,assignment_id)
    if article.reviewer_manuscript and article.reviewer_manuscript_type=="docx": return Response(article.reviewer_manuscript,media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",headers={"Content-Disposition":"attachment; filename=review-manuscript.docx","Cache-Control":"no-store","X-Content-Type-Options":"nosniff"})
    if article.reviewer_manuscript and article.reviewer_manuscript_type=="pdf": return Response(article.reviewer_manuscript,media_type="application/pdf",headers={"Content-Disposition":"attachment; filename=review-manuscript.pdf","Cache-Control":"no-store","X-Content-Type-Options":"nosniff"})
    raise HTTPException(404,"Document not found")

class ReviewInput(BaseModel):
    comments: str = Field(min_length=5,max_length=5000)
    @field_validator("comments")
    @classmethod
    def check_comments(cls,value):
        if len(value.strip())<5: raise ValueError("Enter at least 5 characters")
        return value.strip()

@router.post("/reviewer/articles/{assignment_id}/review")
def submit_review(assignment_id:int,data:ReviewInput,user:Editor=Depends(reviewer_account),db:Session=Depends(get_db)):
    assignment,article=my_assignment(db,user,assignment_id,lock=True)
    if assignment.submitted_at: raise HTTPException(409,"Review already submitted")
    assignment.comments=data.comments; assignment.submitted_at=now(); assignment.review_source="portal"
    journal=db.get(EditorJournal,article.journal_id); owner=db.get(Editor,journal.editor_id)
    if owner: notify(db,owner,"Review submitted",f"A review was submitted for {article.title}.",f"/dashboard/articles/{article.id}/edit")
    db.commit(); return {"message":"Review submitted"}

@router.post("/editor/articles/{article_id}/reviewers/{assignment_id}/email-review")
def record_email_review(article_id:int,assignment_id:int,data:ReviewInput,editor:Editor=Depends(editor_account),db:Session=Depends(get_db)):
    article=owned_article(db,editor,article_id)
    assignment=db.scalar(select(ReviewerAssignment).where(ReviewerAssignment.id==assignment_id,ReviewerAssignment.article_id==article.id).with_for_update())
    if not assignment: raise HTTPException(404,"Assignment not found")
    if assignment.revoked_at or assignment.submitted_at: raise HTTPException(409,"This assignment cannot accept another review")
    assignment.comments=data.comments;assignment.submitted_at=now();assignment.review_source="email"
    db.commit();return {"message":"Email review recorded"}
