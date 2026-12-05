"""Journal-scoped Word submission, acceptance and manual payment verification."""
import base64,binascii,secrets,hashlib
from datetime import timedelta,timezone
from decimal import Decimal
from html import escape
from io import BytesIO
from zipfile import ZipFile,BadZipFile
from xml.etree import ElementTree
from fastapi import APIRouter,Depends,HTTPException,Query,Header,Response
from pydantic import BaseModel,ConfigDict,Field,EmailStr,StrictBool
from sqlalchemy import select
from sqlalchemy.orm import Session
from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer,Image as PDFImage
from reportlab.lib.styles import getSampleStyleSheet
from app.database import get_db
from app.config import settings
from app.models import Editor,EditorJournal,JournalArticle,JournalVolume,JournalIssue,EditorAccountSettings,ArticleWorkflowEmail,now
from app.journal_routes import editor_account,own_journal
from app.article_volume_routes import article_output,find_article
from app.automatic_issues import automatic_issue,frequency,period
from app.notifications import notify

router=APIRouter(prefix="/api/v1")
class AuthorContact(BaseModel):
    name:str=Field(min_length=1,max_length=120)
    email:EmailStr=Field(max_length=254)
    affiliation:str=Field(default="",max_length=250)
    phone:str=Field(default="",max_length=30)
    model_config=ConfigDict(extra="forbid",str_strip_whitespace=True)
class WordSubmission(BaseModel):
    title:str=Field(min_length=1,max_length=300)
    author_details:list[AuthorContact]=Field(min_length=1,max_length=50)
    word_base64:str=Field(max_length=13981020)
    article_number:str=Field(default="",max_length=100)
    keywords:list[str]=Field(default_factory=list,max_length=30)
    abstract:str=Field(default="",max_length=10000)
    model_config=ConfigDict(extra="forbid",str_strip_whitespace=True)

def active_volume(db,journal):
    rows=db.scalars(select(JournalVolume).where(JournalVolume.journal_id==journal.id,JournalVolume.is_published.is_(True),JournalVolume.is_archived.is_(False))).all()
    if len(rows)!=1: raise HTTPException(409,"Set exactly one active volume for this journal before submitting an article")
    return rows[0]

def validate_word(value):
    try:
        data=base64.b64decode(value,validate=True)
        if not data or len(data)>10485760: raise ValueError()
        with ZipFile(BytesIO(data)) as archive:
            entries=archive.infolist();names=[item.filename for item in entries]
            if len(entries)>2000 or len(set(names))!=len(names) or sum(item.file_size for item in entries)>40000000: raise ValueError()
            if any(item.flag_bits&1 or item.file_size>15000000 for item in entries): raise ValueError()
            if any(".." in name.split("/") or name.startswith("/") or "\\" in name for name in names): raise ValueError()
            if not {"[Content_Types].xml","word/document.xml"}.issubset(names): raise ValueError()
            if any("vba" in name.lower() or name.startswith("word/embeddings/") for name in names): raise ValueError()
            types=archive.read("[Content_Types].xml")
            if b"macroEnabled" in types or b"wordprocessingml.document.main+xml" not in types: raise ValueError()
            xml=archive.read("word/document.xml")
            if b"<!DOCTYPE" in xml.upper() or b"<!ENTITY" in xml.upper(): raise ValueError()
            root=ElementTree.fromstring(xml)
            if root.tag!="{http://schemas.openxmlformats.org/wordprocessingml/2006/main}document": raise ValueError()
        return data
    except (ValueError,binascii.Error,BadZipFile,KeyError,RuntimeError,ElementTree.ParseError,NotImplementedError):
        raise HTTPException(422,"Upload a valid, unencrypted Word .docx document up to 10 MB. Macros and embedded files are not supported.")

def event(article,stage,actor,note=""):
    article.workflow_status=stage
    article.workflow_history=[*(article.workflow_history or []),{"at":now().isoformat(),"status":stage,"actor":actor,"note":note}]
    article.updated_at=now()

def queue_authors(db,article,journal,template,event_key,extra=None):
    context={"journal_name":journal.name,"article_title":article.title,"article_id":article.id,"authors":", ".join(article.authors),"editor_email":db.get(Editor,journal.editor_id).email,"apc_amount":article.apc_amount or "0.00","apc_currency":article.apc_currency or "INR","payment_instructions":article.payment_instructions or "Contact the editorial office for payment instructions.",**(extra or {})}
    seen=set()
    for author in article.author_details:
        email=author["email"].lower()
        if email in seen: continue
        seen.add(email)
        db.add(ArticleWorkflowEmail(article_id=article.id,event_key=event_key,recipient=email,template=template,context={**context,"author_name":author["name"]}))

def workflow_output(db,article):
    account=db.get(EditorAccountSettings,db.get(EditorJournal,article.journal_id).editor_id)
    return {"id":article.id,"status":article.workflow_status,"author_details":article.author_details,"article_number":article.article_number,"has_word":bool(article.word_content),"accepted_at":article.accepted_at,"apc_amount":article.apc_amount if article.apc_amount is not None else account.apc_amount if account else "0.00","apc_currency":article.apc_currency or (account.apc_currency if account else "INR"),"payment_instructions":article.payment_instructions,"payment_reference":article.payment_reference,"payment_verified_at":article.payment_verified_at,"history":article.workflow_history,"has_acceptance_letter":bool(article.acceptance_letter),"emails":[{"id":row.id,"recipient":row.recipient,"template":row.template,"status":row.status,"attempts":row.attempts} for row in db.scalars(select(ArticleWorkflowEmail).where(ArticleWorkflowEmail.article_id==article.id).order_by(ArticleWorkflowEmail.id))]}

def private_article(db,editor,article_id):
    journal=db.scalar(select(EditorJournal).join(JournalArticle,JournalArticle.journal_id==EditorJournal.id).where(JournalArticle.id==article_id,EditorJournal.editor_id==editor.id).with_for_update())
    if not journal: raise HTTPException(404,"Article not found")
    article=db.scalar(select(JournalArticle).where(JournalArticle.id==article_id).with_for_update().execution_options(populate_existing=True))
    return journal,article

@router.get("/editor/article-submission-context")
def submission_context(journal_id:int=Query(gt=0),editor:Editor=Depends(editor_account),db:Session=Depends(get_db)):
    journal=own_journal(db,editor.id,journal_id);volume=active_volume(db,journal);day=now().date();value=frequency(journal);number,start,end=period(value,day)
    return {"volume_id":volume.id,"volume_title":volume.title,"volume_number":volume.volume,"issue_number":number,"year":day.year,"period_start":start,"period_end":end}

@router.post("/editor/articles/submit",status_code=201)
def submit_word(data:WordSubmission,journal_id:int=Query(gt=0),editor:Editor=Depends(editor_account),db:Session=Depends(get_db)):
    journal=own_journal(db,editor.id,journal_id);volume=active_volume(db,journal)
    content=validate_word(data.word_base64)
    if any(not key.strip() or len(key)>100 for key in data.keywords): raise HTTPException(422,"Keywords must have 1 to 100 characters")
    today=now().date();issue=automatic_issue(db,journal,volume,today)
    contacts=[{**author.model_dump(),"email":str(author.email).lower()} for author in data.author_details]
    article=JournalArticle(journal_id=journal.id,issue_id=issue.id,title=data.title,authors=[author["name"] for author in contacts],author_details=contacts,article_number=data.article_number,abstract=data.abstract,word_content=content,pdf_size=0,status="Submitted",is_published=False,doi_metadata={"publication_date":today.isoformat(),"keywords":data.keywords,"creators":[{"name":a["name"],"affiliation":a["affiliation"],"orcid":""} for a in contacts]},submitter_name=contacts[0]["name"],submitter_email=contacts[0]["email"])
    db.add(article);db.flush();event(article,"UnderReview",editor.id,"Word manuscript uploaded")
    queue_authors(db,article,journal,"article_received","received")
    notify(db,editor,"Article received: "+article.title,"Manuscript received. Author acknowledgement emails are queued.",f"/dashboard/articles/{article.id}/edit")
    journal.updated_at=now();db.commit()
    return article_output(db,article)

@router.get("/editor/articles/{article_id}/workflow")
def get_workflow(article_id:int,response:Response,editor:Editor=Depends(editor_account),db:Session=Depends(get_db)):
    _,article=private_article(db,editor,article_id);response.headers["Cache-Control"]="no-store"
    return workflow_output(db,article)

@router.get("/editor/articles/{article_id}/word")
def download_word(article_id:int,editor:Editor=Depends(editor_account),db:Session=Depends(get_db)):
    _,article=private_article(db,editor,article_id)
    if not article.word_content: raise HTTPException(404,"Word document not found")
    return Response(article.word_content,media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",headers={"Content-Disposition":f'attachment; filename="manuscript-{article.id}.docx"',"Cache-Control":"no-store","X-Content-Type-Options":"nosniff"})

class Acceptance(BaseModel):
    apc_amount:Decimal=Field(ge=0,le=999999999,decimal_places=2,allow_inf_nan=False)
    apc_currency:str=Field(pattern=r"^[A-Z]{3}$")
    payment_instructions:str=Field(default="",max_length=3000)
    confirm:StrictBool
    model_config=ConfigDict(extra="forbid",str_strip_whitespace=True)

def acceptance_pdf(article,journal):
    out=BytesIO();styles=getSampleStyleSheet();parts=[]
    if journal.logo_data_url:
        image=PDFImage(BytesIO(base64.b64decode(journal.logo_data_url.split(",",1)[1])));image._restrictSize(180,70);parts.extend([image,Spacer(1,14)])
    for text,style in [(journal.name,"Title"),("ARTICLE ACCEPTANCE LETTER","Heading1"),("Reference: ARTICLE-"+str(article.id)+" | Date: "+article.accepted_at.date().isoformat(),"Normal"),("Article: "+article.title,"Heading2"),("Authors: "+", ".join(article.authors),"Normal"),("We are pleased to confirm that your paper has been reviewed and accepted for publication in "+journal.name+".","Normal"),("Publication will proceed after receipt and verification of the article publication charge: "+article.apc_currency+" "+article.apc_amount+".","Normal"),(article.payment_instructions or "Please contact the editorial office to arrange payment, then return your transaction reference using the secure link in your acceptance email.","Normal"),("Following payment verification, we will publish your paper within 7 days. Acceptance does not mean the article is already published.","Normal"),("Sincerely, Editorial Office | "+journal.name,"Normal")]:
        parts.extend([Paragraph(escape(text).replace("\n","<br/>"),styles[style]),Spacer(1,14)])
    SimpleDocTemplate(out,title="Article acceptance letter",author=journal.name).build(parts)
    return out.getvalue()

@router.post("/editor/articles/{article_id}/accept")
def accept_article(article_id:int,data:Acceptance,editor:Editor=Depends(editor_account),db:Session=Depends(get_db)):
    journal,article=private_article(db,editor,article_id)
    if not data.confirm: raise HTTPException(422,"Confirm acceptance and the publication charge")
    if article.workflow_status!="UnderReview" or not article.word_content: raise HTTPException(409,"Only a Word manuscript awaiting review can be accepted")
    article.apc_amount=format(data.apc_amount,".2f");article.apc_currency=data.apc_currency;article.payment_instructions=data.payment_instructions;article.accepted_at=now()
    token=secrets.token_urlsafe(32);article.payment_token_hash=hashlib.sha256(token.encode()).hexdigest();article.payment_token_expires_at=now()+timedelta(days=30)
    article.acceptance_letter=acceptance_pdf(article,journal)
    event(article,"AwaitingPayment",editor.id,"Accepted; APC "+article.apc_currency+" "+article.apc_amount)
    link=settings.frontend_url.rstrip("/")+"/article-payment#token="+token
    queue_authors(db,article,journal,"article_accepted","accepted",{"payment_url":link})
    notify(db,editor,"Article accepted: "+article.title,"Acceptance letters and payment instructions are queued for all authors.",f"/dashboard/articles/{article.id}/edit")
    journal.updated_at=now();db.commit();return workflow_output(db,article)

@router.get("/editor/articles/{article_id}/acceptance-letter")
def letter(article_id:int,editor:Editor=Depends(editor_account),db:Session=Depends(get_db)):
    _,article=private_article(db,editor,article_id)
    if not article.acceptance_letter: raise HTTPException(404,"Acceptance letter not found")
    return Response(article.acceptance_letter,media_type="application/pdf",headers={"Content-Disposition":f'inline; filename="acceptance-{article.id}.pdf"',"Cache-Control":"no-store","X-Content-Type-Options":"nosniff"})

class PaymentReference(BaseModel):
    transaction_id:str=Field(min_length=3,max_length=150)
    model_config=ConfigDict(extra="forbid",str_strip_whitespace=True)

def record_payment(db,article,journal,reference,actor):
    if article.workflow_status!="AwaitingPayment": raise HTTPException(409,"A payment reference can only be submitted while payment is awaited")
    article.payment_reference=reference;event(article,"PaymentReview",actor,"Transaction reference submitted for manual verification")
    notify(db,db.get(Editor,journal.editor_id),"Payment review required: "+article.title,"A transaction reference has been submitted. Verify payment before confirming.",f"/dashboard/articles/{article.id}/edit")

@router.post("/editor/articles/{article_id}/payment-reference")
def editor_reference(article_id:int,data:PaymentReference,editor:Editor=Depends(editor_account),db:Session=Depends(get_db)):
    journal,article=private_article(db,editor,article_id);record_payment(db,article,journal,data.transaction_id,editor.id);db.commit();return workflow_output(db,article)

class PaymentReview(BaseModel):
    approved:StrictBool
    note:str=Field(default="",max_length=1000)
    model_config=ConfigDict(extra="forbid",str_strip_whitespace=True)

@router.post("/editor/articles/{article_id}/payment-review")
def review_payment(article_id:int,data:PaymentReview,editor:Editor=Depends(editor_account),db:Session=Depends(get_db)):
    journal,article=private_article(db,editor,article_id)
    if article.workflow_status!="PaymentReview": raise HTTPException(409,"Submit a transaction reference before verifying payment")
    if not data.approved and not data.note: raise HTTPException(422,"Explain why the payment could not be verified")
    if data.approved:
        article.payment_verified_at=now();event(article,"PaymentVerified",editor.id,data.note or "Payment manually verified")
        queue_authors(db,article,journal,"article_payment_verified","payment-verified")
    else:
        event(article,"AwaitingPayment",editor.id,data.note)
        queue_authors(db,article,journal,"article_payment_revision","payment-revision-"+str(len(article.workflow_history)),{"review_note":data.note})
    notify(db,editor,"Payment "+("verified" if data.approved else "returned")+": "+article.title,"Author emails are queued.",f"/dashboard/articles/{article.id}/edit")
    journal.updated_at=now();db.commit();return workflow_output(db,article)

def payment_article(db,token):
    article=db.scalar(select(JournalArticle).where(JournalArticle.payment_token_hash==hashlib.sha256(token.encode()).hexdigest()).with_for_update())
    if not article or not article.payment_token_expires_at or article.payment_token_expires_at.replace(tzinfo=timezone.utc)<now(): raise HTTPException(404,"Payment link is invalid or expired. Contact the editorial office.")
    journal=db.get(EditorJournal,article.journal_id);owner=db.get(Editor,journal.editor_id)
    if not owner.is_active or not owner.is_verified: raise HTTPException(404,"Payment link is unavailable")
    return journal,article

@router.get("/article-payments")
def payment_info(response:Response,token:str=Header(alias="X-Article-Payment-Token",min_length=40,max_length=100),db:Session=Depends(get_db)):
    journal,article=payment_article(db,token);response.headers["Cache-Control"]="no-store"
    return {"title":article.title,"journal_name":journal.name,"status":article.workflow_status,"apc_amount":article.apc_amount,"apc_currency":article.apc_currency,"payment_instructions":article.payment_instructions,"editor_email":db.get(Editor,journal.editor_id).email}

@router.post("/article-payments")
def author_reference(data:PaymentReference,response:Response,token:str=Header(alias="X-Article-Payment-Token",min_length=40,max_length=100),db:Session=Depends(get_db)):
    journal,article=payment_article(db,token);record_payment(db,article,journal,data.transaction_id,"Author payment link");db.commit();response.headers["Cache-Control"]="no-store"
    return {"message":"Thank you. Your transaction reference has been sent to the editor for verification.","status":"PaymentReview"}
