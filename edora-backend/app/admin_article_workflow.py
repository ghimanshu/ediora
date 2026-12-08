from fastapi import APIRouter,Depends,Response
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.database import get_db
from app.routes import current_admin
from app.models import Editor, ArticleDoiRequest
from app.config import settings
from app import article_workflow as workflow, reviewer_routes as reviewer
from app.doi_service import public_summary,create_request

router=APIRouter(prefix="/api/v1/admin")
@router.get("/articles/{article_id}/workflow")
def get_workflow(article_id:int,response:Response,admin:Editor=Depends(current_admin),db:Session=Depends(get_db)):
    return workflow.get_workflow(article_id,response,editor=admin,db=db)
@router.get("/articles/{article_id}/word")
def word(article_id:int,admin:Editor=Depends(current_admin),db:Session=Depends(get_db)):
    return workflow.download_word(article_id,editor=admin,db=db)
@router.get("/articles/{article_id}/acceptance-letter")
def letter(article_id:int,admin:Editor=Depends(current_admin),db:Session=Depends(get_db)):
    return workflow.letter(article_id,editor=admin,db=db)
@router.post("/articles/{article_id}/accept")
def accept(article_id:int,data:workflow.Acceptance,admin:Editor=Depends(current_admin),db:Session=Depends(get_db)):
    return workflow.accept_article(article_id,data,editor=admin,db=db)
@router.post("/articles/{article_id}/reject")
def reject(article_id:int,data:workflow.Rejection,admin:Editor=Depends(current_admin),db:Session=Depends(get_db)):
    return workflow.reject_article(article_id,data,editor=admin,db=db)
@router.post("/articles/{article_id}/payment-review")
def payment(article_id:int,data:workflow.PaymentReview,admin:Editor=Depends(current_admin),db:Session=Depends(get_db)):
    return workflow.review_payment(article_id,data,editor=admin,db=db)
@router.patch("/articles/{article_id}/manuscript")
def revise(article_id:int,data:workflow.ManuscriptUpdate,admin:Editor=Depends(current_admin),db:Session=Depends(get_db)):
    return workflow.revise_manuscript(article_id,data,editor=admin,db=db)
@router.post("/articles/{article_id}/emails/retry")
def retry(article_id:int,admin:Editor=Depends(current_admin),db:Session=Depends(get_db)):
    return workflow.retry_author_emails(article_id,editor=admin,db=db)
@router.get("/reviewers")
def reviewers(article_id:int|None=None,admin:Editor=Depends(current_admin),db:Session=Depends(get_db)):
    return reviewer.reviewers(article_id=article_id,editor=admin,db=db)
@router.get("/articles/{article_id}/reviewers")
def list_reviewers(article_id:int,admin:Editor=Depends(current_admin),db:Session=Depends(get_db)):
    return reviewer.article_reviewers(article_id,editor=admin,db=db)
@router.post("/articles/{article_id}/reviewers",status_code=201)
def assign(article_id:int,data:reviewer.AssignmentInput,admin:Editor=Depends(current_admin),db:Session=Depends(get_db)):
    return reviewer.assign(article_id,data,editor=admin,db=db)
@router.post("/articles/{article_id}/reviewers/{assignment_id}/reassign",status_code=201)
def reassign(article_id:int,assignment_id:int,data:reviewer.AssignmentInput,admin:Editor=Depends(current_admin),db:Session=Depends(get_db)):
    return reviewer.reassign(article_id,assignment_id,data,editor=admin,db=db)
@router.post("/articles/{article_id}/reviewers/{assignment_id}/email-review")
def email_review(article_id:int,assignment_id:int,data:reviewer.ReviewInput,admin:Editor=Depends(current_admin),db:Session=Depends(get_db)):
    return reviewer.record_email_review(article_id,assignment_id,data,editor=admin,db=db)
@router.get("/articles/{article_id}/doi-request")
def get_doi_request(article_id:int,admin:Editor=Depends(current_admin),db:Session=Depends(get_db)):
    workflow.private_article(db,admin,article_id)
    row=db.scalar(select(ArticleDoiRequest).where(ArticleDoiRequest.article_id==article_id,ArticleDoiRequest.environment==settings.zenodo_environment))
    return public_summary(row) if row else None
@router.post("/articles/{article_id}/doi-request",status_code=201)
def request_doi(article_id:int,admin:Editor=Depends(current_admin),db:Session=Depends(get_db)):
    _,article=workflow.private_article(db,admin,article_id)
    return public_summary(create_request(db,article,admin))

@router.patch("/articles/{article_id}/reviewer-manuscript")
def reviewer_manuscript(article_id:int,data:workflow.ReviewerManuscriptInput,admin:Editor=Depends(current_admin),db:Session=Depends(get_db)):
    return workflow.save_reviewer_manuscript(article_id,data,editor=admin,db=db)
