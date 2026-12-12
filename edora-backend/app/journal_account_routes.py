from datetime import timedelta
from typing import Literal
import hmac
import logging
import secrets
import string
from fastapi import APIRouter, Depends, HTTPException, Header
from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator
from sqlalchemy import select, delete, func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app.database import get_db
from app.config import settings
from app.models import Editor, EditorJournal, JournalArticle, ReviewerProfile, ReviewerAssignment, SubmissionCaptcha, JournalAccount, JournalAccountSession, JournalPasswordReset, Session as PlatformSession, now
from app.security import password_hasher, DUMMY_HASH, new_token, digest
from app.submission_routes import published_journal, challenge_hash
from app.routes import verification_email
from app.emails import send_email, send_manuscript_email
from app.email_templates import render_email
from app.article_workflow import active_volume, validate_word, event, queue_authors
from app.automatic_issues import automatic_issue
from app.doi_schemas import DoiCreator
from app.reviewer_routes import ReviewInput, submit_review, document
from app.notifications import notify

router=APIRouter(prefix='/api/v1/public/journals/{editor_code}/{journal_slug}/account')
GENERIC={'message':'If the account is eligible, an email has been sent. Please check your inbox.'}
logger=logging.getLogger(__name__)

def generated_password():
    return 'A1'+''.join(secrets.choice(string.ascii_letters+string.digits) for _ in range(18))

def password_email(user,journal,password,template,verification_url=''):
    context={'journal_name':journal.name,'journal_description':(journal.journal_info or {}).get('description',''),'user_name':user.first_name,'password':password,'verification_url':verification_url}
    send_email(user.email,*render_email(template,context,journal_id=journal.id))
class Captcha(BaseModel):
    captcha_id:str=Field(min_length=32,max_length=64)
    captcha_answer:str=Field(min_length=1,max_length=12)
    model_config=ConfigDict(extra='forbid',str_strip_whitespace=True)
class Registration(Captcha):
    name:str=Field(min_length=1,max_length=80)
    institution:str=Field(min_length=1,max_length=250)
    country:str=Field(min_length=1,max_length=100)
    state:str=Field(min_length=1,max_length=100)
    email:EmailStr=Field(max_length=254)
    phone:str=Field(default='',max_length=25,pattern=r'^(?:\+?[0-9 ()-]{7,25})?$')
    role:Literal['author','reviewer']
    expertise:list[str]=Field(default_factory=list,max_length=30)
    @field_validator('expertise')
    @classmethod
    def expertise_valid(cls,v):
        if any(not x.strip() or len(x)>120 for x in v): raise ValueError('Invalid expertise')
        return list(dict.fromkeys(x.strip() for x in v))
class Login(Captcha):
    email:EmailStr
    password:str=Field(min_length=1,max_length=128)
class Recovery(Captcha):
    email:EmailStr
class Reset(Captcha):
    token:str=Field(min_length=20,max_length=200)
    password:str=Field(min_length=6,max_length=128)
    @field_validator('password')
    @classmethod
    def password_valid(cls,v):
        if not any('a'<=c.lower()<='z' for c in v) or not any('0'<=c<='9' for c in v): raise ValueError('Use at least one letter and one number')
        return v
class ArticleInput(Captcha):
    title:str=Field(min_length=1,max_length=300)
    abstract:str=Field(min_length=1,max_length=10000)
    keywords:list[str]=Field(min_length=5,max_length=30)
    orcid:str=Field(min_length=19,max_length=19)
    word_base64:str=Field(max_length=13981020)
    model_config=ConfigDict(extra='forbid',str_strip_whitespace=True)
    @field_validator('keywords')
    @classmethod
    def valid_keywords(cls,v):
        v=[x.strip() for x in v]
        if any(not x or len(x)>100 for x in v) or len(set(x.lower() for x in v))<5: raise ValueError('Enter at least five different keywords')
        return v
    @field_validator('orcid')
    @classmethod
    def valid_orcid(cls,v): return DoiCreator.valid_orcid(v)

def consume(db,journal,data):
    db.scalar(select(EditorJournal.id).where(EditorJournal.id==journal.id).with_for_update())
    item=db.scalar(select(SubmissionCaptcha).where(SubmissionCaptcha.id==data.captcha_id,SubmissionCaptcha.journal_id==journal.id,SubmissionCaptcha.expires_at>now()).with_for_update())
    if not item: raise HTTPException(422,'CAPTCHA expired. Refresh and try again.')
    valid=hmac.compare_digest(item.answer_hash,challenge_hash(data.captcha_id,data.captcha_answer))
    db.delete(item);db.commit()
    if not valid: raise HTTPException(422,'Incorrect CAPTCHA. Refresh and try again.')

def eligible(db,user,journal):
    membership=db.get(JournalAccount,user.id)
    if membership: return membership.journal_id==journal.id
    return user.role=='reviewer' and bool(db.scalar(select(ReviewerAssignment.id).join(JournalArticle,JournalArticle.id==ReviewerAssignment.article_id).where(ReviewerAssignment.reviewer_id==user.id,JournalArticle.journal_id==journal.id).limit(1)))

def authenticated(editor_code:str,journal_slug:str,authorization:str|None=Header(default=None),db:Session=Depends(get_db)):
    journal,_=published_journal(db,editor_code,journal_slug)
    if not authorization or not authorization.startswith('Bearer '): raise HTTPException(401,'Sign in required')
    session=db.scalar(select(JournalAccountSession).where(JournalAccountSession.token_hash==digest(authorization[7:]),JournalAccountSession.journal_id==journal.id,JournalAccountSession.expires_at>now()))
    user=db.get(Editor,session.user_id) if session else None
    if not user or not user.is_active or not user.is_verified or user.role not in {'author','reviewer'} or not eligible(db,user,journal): raise HTTPException(401,'Session expired or invalid')
    return user

@router.post('/register',status_code=202)
def register(data:Registration,editor_code:str,journal_slug:str,db:Session=Depends(get_db)):
    journal,_=published_journal(db,editor_code,journal_slug);consume(db,journal,data)
    if data.role=='reviewer' and not data.expertise: raise HTTPException(422,'Select at least one area of expertise')
    email=str(data.email).lower()
    if db.scalar(select(Editor.id).where(Editor.email==email)): return GENERIC
    password=generated_password()
    user=Editor(first_name=data.name,last_name='',phone=data.phone,gender='Prefer not to say',email=email,role=data.role,is_verified=True,password_hash=password_hasher.hash(password))
    db.add(user)
    try:
        db.flush();db.add(JournalAccount(user_id=user.id,journal_id=journal.id,institution=data.institution,country=data.country,state=data.state))
        if data.role=='reviewer': db.add(ReviewerProfile(reviewer_id=user.id,expertise=data.expertise))
        db.flush()
        password_email(user,journal,password,'journal_account_welcome')
        db.commit()
    except IntegrityError:
        db.rollback();return GENERIC
    except Exception:
        db.rollback();logger.warning('Journal registration email could not be delivered')
    return GENERIC

@router.post('/login')
def login(data:Login,editor_code:str,journal_slug:str,db:Session=Depends(get_db)):
    journal,_=published_journal(db,editor_code,journal_slug);consume(db,journal,data)
    user=db.scalar(select(Editor).where(Editor.email==str(data.email).lower()))
    valid=password_hasher.verify(data.password,user.password_hash if user else DUMMY_HASH)
    if not user or not valid or user.role not in {'author','reviewer'} or not eligible(db,user,journal): raise HTTPException(401,'Invalid email or password')
    if not user.is_active or not user.is_verified: raise HTTPException(403,'Verify your email and ensure your account is active before signing in')
    token=new_token();db.add(JournalAccountSession(token_hash=digest(token),user_id=user.id,journal_id=journal.id,expires_at=now()+timedelta(hours=settings.session_hours)));db.commit()
    return {'access_token':token,'role':user.role,'name':user.first_name}

@router.post('/resend',status_code=202)
def resend(data:Recovery,editor_code:str,journal_slug:str,db:Session=Depends(get_db)):
    journal,_=published_journal(db,editor_code,journal_slug);consume(db,journal,data)
    user=db.scalar(select(Editor).where(Editor.email==str(data.email).lower()).with_for_update())
    if user and user.is_active and not user.is_verified and user.role in {'author','reviewer'} and eligible(db,user,journal): verification_email(db,user)
    return GENERIC

@router.post('/forgot',status_code=202)
def forgot(data:Recovery,editor_code:str,journal_slug:str,db:Session=Depends(get_db)):
    journal,_=published_journal(db,editor_code,journal_slug);consume(db,journal,data)
    user=db.scalar(select(Editor).where(Editor.email==str(data.email).lower()).with_for_update())
    if user and user.is_active and user.role in {'author','reviewer'} and eligible(db,user,journal):
        password=generated_password()
        try:
            password_email(user,journal,password,'journal_password_generated')
            user.password_hash=password_hasher.hash(password)
            db.execute(delete(JournalPasswordReset).where(JournalPasswordReset.user_id==user.id))
            db.execute(delete(JournalAccountSession).where(JournalAccountSession.user_id==user.id))
            db.execute(delete(PlatformSession).where(PlatformSession.editor_id==user.id))
            db.commit()
        except Exception:
            db.rollback();logger.warning('Journal password email could not be delivered')
    return GENERIC

@router.post('/reset')
def reset(data:Reset,editor_code:str,journal_slug:str,db:Session=Depends(get_db)):
    journal,_=published_journal(db,editor_code,journal_slug);consume(db,journal,data)
    row=db.scalar(select(JournalPasswordReset).where(JournalPasswordReset.token_hash==digest(data.token),JournalPasswordReset.journal_id==journal.id,JournalPasswordReset.expires_at>now()).with_for_update())
    if not row: raise HTTPException(400,'Reset link is invalid or expired')
    user=db.get(Editor,row.user_id)
    if not user or not user.is_active or not eligible(db,user,journal): raise HTTPException(400,'Reset link is invalid or expired')
    user.password_hash=password_hasher.hash(data.password);db.execute(delete(JournalPasswordReset).where(JournalPasswordReset.user_id==user.id));db.execute(delete(JournalAccountSession).where(JournalAccountSession.user_id==user.id));db.execute(delete(PlatformSession).where(PlatformSession.editor_id==user.id));db.commit()
    return {'message':'Password updated. Return to your journal to sign in.'}

@router.get('/me')
def me(user:Editor=Depends(authenticated)): return {'name':user.first_name,'role':user.role}
@router.post('/logout')
def logout(authorization:str=Header(),user:Editor=Depends(authenticated),db:Session=Depends(get_db)):
    db.execute(delete(JournalAccountSession).where(JournalAccountSession.token_hash==digest(authorization[7:]),JournalAccountSession.user_id==user.id));db.commit();return {'message':'Signed out'}
@router.get('/articles')
def articles(editor_code:str,journal_slug:str,user:Editor=Depends(authenticated),db:Session=Depends(get_db)):
    journal,_=published_journal(db,editor_code,journal_slug)
    if user.role=='author':
        rows=db.scalars(select(JournalArticle).where(JournalArticle.journal_id==journal.id,JournalArticle.author_account_id==user.id).order_by(JournalArticle.created_at.desc())).all()
        return [{'id':x.id,'title':x.title,'status':x.status,'created_at':x.created_at} for x in rows]
    rows=db.execute(select(ReviewerAssignment,JournalArticle).join(JournalArticle,JournalArticle.id==ReviewerAssignment.article_id).where(ReviewerAssignment.reviewer_id==user.id,ReviewerAssignment.revoked_at.is_(None),JournalArticle.journal_id==journal.id).order_by(ReviewerAssignment.created_at.desc())).all()
    return [{'id':a.id,'title':x.title,'status':x.status,'due_date':a.due_date,'submitted_at':a.submitted_at,'has_document':bool(x.reviewer_manuscript_type)} for a,x in rows]
@router.post('/articles',status_code=201)
def new_article(data:ArticleInput,editor_code:str,journal_slug:str,user:Editor=Depends(authenticated),db:Session=Depends(get_db)):
    if user.role!='author': raise HTTPException(403,'Author account required')
    journal,editor=published_journal(db,editor_code,journal_slug);consume(db,journal,data);word=validate_word(data.word_base64)
    if db.scalar(select(func.count()).select_from(JournalArticle).where(JournalArticle.author_account_id==user.id,JournalArticle.created_at>now()-timedelta(hours=1)))>=5: raise HTTPException(429,'Submission limit reached. Try again later.')
    volume=active_volume(db,journal);today=now().date();issue=automatic_issue(db,journal,volume,today)
    name=user.first_name;contact={'name':name,'email':user.email,'affiliation':'','phone':user.phone}
    article=JournalArticle(author_account_id=user.id,journal_id=journal.id,issue_id=issue.id,submitter_name=name,submitter_email=user.email,title=data.title,authors=[name],author_details=[contact],abstract=data.abstract,word_content=word,pdf_size=0,status='Submitted',is_published=False,doi_metadata={'publication_date':today.isoformat(),'keywords':data.keywords,'creators':[{'name':name,'affiliation':'','orcid':data.orcid}]})
    db.add(article);db.flush();event(article,'Submitted','Author','Submitted through journal account');queue_authors(db,article,journal,'article_received','received');notify(db,editor,'New manuscript submission - '+journal.name,'Article: '+article.title,'/dashboard/articles');db.commit()
    try: send_manuscript_email(editor.email,journal.name,article,journal_description=(journal.journal_info or {}).get('description',''));article.notification_sent=True;db.commit()
    except Exception: pass
    return {'message':'Your manuscript has been submitted.','reference':article.id}
@router.get('/articles/{assignment_id}/document')
def review_document(assignment_id:int,editor_code:str,journal_slug:str,user:Editor=Depends(authenticated),db:Session=Depends(get_db)):
    if user.role!='reviewer': raise HTTPException(403,'Reviewer account required')
    journal,_=published_journal(db,editor_code,journal_slug)
    if not db.scalar(select(ReviewerAssignment.id).join(JournalArticle,JournalArticle.id==ReviewerAssignment.article_id).where(ReviewerAssignment.id==assignment_id,ReviewerAssignment.reviewer_id==user.id,JournalArticle.journal_id==journal.id,ReviewerAssignment.revoked_at.is_(None))): raise HTTPException(404,'Assignment not found')
    return document(assignment_id,user,db)
@router.post('/articles/{assignment_id}/review')
def review(assignment_id:int,data:ReviewInput,editor_code:str,journal_slug:str,user:Editor=Depends(authenticated),db:Session=Depends(get_db)):
    if user.role!='reviewer': raise HTTPException(403,'Reviewer account required')
    journal,_=published_journal(db,editor_code,journal_slug)
    if not db.scalar(select(ReviewerAssignment.id).join(JournalArticle,JournalArticle.id==ReviewerAssignment.article_id).where(ReviewerAssignment.id==assignment_id,ReviewerAssignment.reviewer_id==user.id,JournalArticle.journal_id==journal.id,ReviewerAssignment.revoked_at.is_(None))): raise HTTPException(404,'Assignment not found')
    return submit_review(assignment_id,data,user,db)
