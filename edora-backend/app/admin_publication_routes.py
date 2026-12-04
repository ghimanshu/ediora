"""Admin article management uses the same ownership-safe publication services."""
from datetime import date
from fastapi import APIRouter,Depends,Query
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import Editor
from app.routes import current_admin
from app import article_volume_routes as service
router=APIRouter(prefix="/api/v1/admin")
@router.get("/articles",response_model=list[service.ArticleOutput])
def articles(journal_id:int|None=Query(None,gt=0),volume_id:int|None=Query(None,gt=0),issue_id:int|None=Query(None,gt=0),date_from:date|None=None,date_to:date|None=None,status_filter:str=Query("",alias="status"),search:str=Query("",max_length=200),admin:Editor=Depends(current_admin),db:Session=Depends(get_db)):
    return service.articles(journal_id=journal_id,volume_id=volume_id,issue_id=issue_id,date_from=date_from,date_to=date_to,status_filter=status_filter,search=search,editor=admin,db=db)
@router.get("/articles/{article_id}",response_model=service.ArticleOutput)
def detail(article_id:int,admin:Editor=Depends(current_admin),db:Session=Depends(get_db)): return service.article_detail(article_id,admin,db)
@router.post("/articles",response_model=service.ArticleOutput,status_code=201)
def create(data:service.ArticleInput,journal_id:int=Query(gt=0),admin:Editor=Depends(current_admin),db:Session=Depends(get_db)): return service.create_article(data,journal_id,admin,db)
@router.patch("/articles/{article_id}",response_model=service.ArticleOutput)
def edit(article_id:int,data:service.ArticleInput,journal_id:int=Query(gt=0),admin:Editor=Depends(current_admin),db:Session=Depends(get_db)): return service.edit_article(article_id,data,journal_id,admin,db)
@router.delete("/articles/{article_id}",status_code=204)
def delete(article_id:int,journal_id:int=Query(gt=0),admin:Editor=Depends(current_admin),db:Session=Depends(get_db)): return service.delete_article(article_id,journal_id,admin,db)
@router.get("/articles/{article_id}/pdf")
def pdf(article_id:int,journal_id:int=Query(gt=0),inline:bool=False,admin:Editor=Depends(current_admin),db:Session=Depends(get_db)): return service.private_pdf(article_id,journal_id,inline,admin,db)
@router.patch("/articles/{article_id}/status",response_model=service.ArticleOutput)
def status(article_id:int,data:service.ArticleStatusUpdate,admin:Editor=Depends(current_admin),db:Session=Depends(get_db)): return service.article_status(article_id,data,admin,db)
