"""Journal-scoped Word submission, acceptance and manual payment verification."""
import base64,binascii,hashlib
from datetime import timedelta,timezone
from typing import Literal
from decimal import Decimal
from html import escape
from io import BytesIO
from zipfile import ZipFile,BadZipFile
from xml.etree import ElementTree
from fastapi import APIRouter,Depends,HTTPException,Query,Header,Response
from pydantic import BaseModel,ConfigDict,Field,EmailStr,StrictBool,model_validator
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
from app.journal_identity import journal_identity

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
    keywords:list[str]=Field(min_length=1,max_length=30)
    abstract:str=Field(min_length=1,max_length=10000)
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
    article.status=stage
    article.is_published=stage=="Published"
    article.workflow_history=[*(article.workflow_history or []),{"at":now().isoformat(),"status":stage,"actor":actor,"note":note}]
    article.updated_at=now()

def queue_authors(db,article,journal,template,event_key,extra=None):
    context={"journal_description":journal_identity(journal)["description"],"journal_name":journal.name,"article_title":article.title,"article_id":article.id,"authors":", ".join(article.authors),"editor_email":db.get(Editor,journal.editor_id).email,"apc_amount":article.apc_amount or "0.00","apc_currency":article.apc_currency or "INR","payment_instructions":article.payment_instructions or "Contact the editorial office for payment instructions.",**(extra or {})}
    seen=set()
    for author in article.author_details:
        email=author.get("email","").lower()
        if not email: continue
        if email in seen: continue
        seen.add(email)
        db.add(ArticleWorkflowEmail(article_id=article.id,event_key=event_key,recipient=email,template=template,context={**context,"author_name":author["name"]}))

def workflow_output(db,article):
    account=db.get(EditorAccountSettings,db.get(EditorJournal,article.journal_id).editor_id)
    return {"journal_id":article.journal_id,"journal_description":journal_identity(db.get(EditorJournal,article.journal_id)).get("description") or "","journal_name":db.get(EditorJournal,article.journal_id).name,"title":article.title,"id":article.id,"status":article.status if article.workflow_status!="Legacy" else "Legacy","author_details":article.author_details,"article_number":article.article_number,"has_word":bool(article.word_content),"has_reviewer_manuscript":bool(article.reviewer_manuscript_type),"accepted_at":article.accepted_at,"apc_amount":article.apc_amount if article.apc_amount is not None else account.apc_amount if account else "0.00","apc_currency":article.apc_currency or (account.apc_currency if account else "INR"),"payment_instructions":article.payment_instructions,"payment_reference":article.payment_reference,"payment_verified_at":article.payment_verified_at,"history":article.workflow_history,"has_acceptance_letter":bool(article.acceptance_letter),"emails":[{"id":row.id,"recipient":row.recipient,"template":row.template,"status":row.status,"attempts":row.attempts} for row in db.scalars(select(ArticleWorkflowEmail).where(ArticleWorkflowEmail.article_id==article.id).order_by(ArticleWorkflowEmail.id))]}

def private_article(db,editor,article_id):
    query=select(EditorJournal).join(JournalArticle,JournalArticle.journal_id==EditorJournal.id).where(JournalArticle.id==article_id)
    if editor.role!="super_admin": query=query.where(EditorJournal.editor_id==editor.id)
    journal=db.scalar(query.with_for_update())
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
    db.add(article);db.flush();event(article,"Submitted",editor.id,"Word manuscript uploaded")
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
    comments:str=Field(default="",max_length=5000)
    model_config=ConfigDict(extra="forbid",str_strip_whitespace=True)

def acceptance_pdf(article,journal):
    out=BytesIO();styles=getSampleStyleSheet();parts=[]
    if journal.logo_data_url:
        image=PDFImage(BytesIO(base64.b64decode(journal.logo_data_url.split(",",1)[1])));image._restrictSize(180,70);parts.extend([image,Spacer(1,14)])
    for text,style in [(journal.name,"Title"),("ARTICLE ACCEPTANCE LETTER","Heading1"),("Reference: ARTICLE-"+str(article.id)+" | Date: "+article.accepted_at.date().isoformat(),"Normal"),("Article: "+article.title,"Heading2"),("Authors: "+", ".join(article.authors),"Normal"),("We are pleased to confirm that your paper has been reviewed and accepted for publication in "+journal.name+".","Normal"),("Publication will proceed after receipt and verification of the article publication charge: "+article.apc_currency+" "+article.apc_amount+".","Normal"),(article.payment_instructions or "Please contact the editorial office to arrange payment, then reply to your acceptance email with the transaction reference.","Normal"),("Following payment verification, we will publish your paper within 7 days. Acceptance does not mean the article is already published.","Normal"),("Sincerely, Editorial Office | "+journal.name,"Normal")]:
        parts.extend([Paragraph(escape(text).replace("\n","<br/>"),styles[style]),Spacer(1,14)])
    SimpleDocTemplate(out,title="Article acceptance letter",author=journal.name).build(parts)
    return out.getvalue()

@router.post("/editor/articles/{article_id}/accept")
def accept_article(article_id:int,data:Acceptance,editor:Editor=Depends(editor_account),db:Session=Depends(get_db)):
    journal,article=private_article(db,editor,article_id)
    if not data.confirm: raise HTTPException(422,"Confirm acceptance and the publication charge")
    if article.status!="Submitted" or not (article.word_content or article.pdf_size): raise HTTPException(409,"Only a submitted manuscript awaiting review can be accepted")
    article.apc_amount=format(data.apc_amount,".2f");article.apc_currency=data.apc_currency;article.payment_instructions=data.payment_instructions;article.accepted_at=now()
    from app.account_routes import account_output
    account=db.get(EditorAccountSettings,journal.editor_id)
    bank=account_output(account,journal.editor_id)["bank_details"]
    if data.apc_amount>0 and not bank: raise HTTPException(422,"Add bank details in My account before accepting an article with publication charges")
    if len(article.author_details)!=len(article.authors) or any(not a.get("email") for a in article.author_details): raise HTTPException(422,"Add a name and email for every author before accepting")
    article.payment_token_hash=None;article.payment_token_expires_at=None
    article.acceptance_letter=acceptance_pdf(article,journal)
    event(article,"Accepted",editor.id,"Accepted; APC "+article.apc_currency+" "+article.apc_amount+("; Final review: "+data.comments if data.comments else ""))
    queue_authors(db,article,journal,"article_accepted","accepted-"+str(len(article.workflow_history)),{"bank_ciphertext":account.bank_ciphertext if account else None,"bank_editor_id":journal.editor_id})
    notify(db,db.get(Editor,journal.editor_id),"Article accepted: "+article.title,"Acceptance letters and payment instructions are queued for all authors.",f"/dashboard/articles/{article.id}/edit")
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
    if article.status!="Accepted": raise HTTPException(409,"A payment reference can only be submitted while payment is awaited")
    article.payment_reference=reference;event(article,"Accepted",actor,"Transaction reference submitted for manual verification")
    notify(db,db.get(Editor,journal.editor_id),"Payment review required: "+article.title,"A transaction reference has been submitted. Verify payment before confirming.",f"/dashboard/articles/{article.id}/edit")

@router.post("/editor/articles/{article_id}/payment-reference")
def editor_reference(article_id:int,data:PaymentReference,editor:Editor=Depends(editor_account),db:Session=Depends(get_db)):
    journal,article=private_article(db,editor,article_id);record_payment(db,article,journal,data.transaction_id,editor.id);db.commit();return workflow_output(db,article)

class PaymentReview(BaseModel):
    approved:StrictBool
    transaction_id:str=Field(default="",max_length=150)
    note:str=Field(default="",max_length=1000)
    model_config=ConfigDict(extra="forbid",str_strip_whitespace=True)

@router.post("/editor/articles/{article_id}/payment-review")
def review_payment(article_id:int,data:PaymentReview,editor:Editor=Depends(editor_account),db:Session=Depends(get_db)):
    journal,article=private_article(db,editor,article_id)
    if article.status!="Accepted": raise HTTPException(409,"Only an accepted article can have its payment confirmed")
    if data.transaction_id: article.payment_reference=data.transaction_id
    if data.approved and not article.payment_reference and Decimal(article.apc_amount or "0") == 0: article.payment_reference="WAIVED"
    if data.approved and len(article.payment_reference.strip())<3: raise HTTPException(422,"Record the transaction ID received by email before confirming payment")
    if not data.approved and not data.note: raise HTTPException(422,"Explain why the payment could not be verified")
    if data.approved:
        article.payment_verified_at=now();event(article,"Approved",editor.id,data.note or "Payment manually verified")
        queue_authors(db,article,journal,"article_payment_verified","payment-verified-"+str(len(article.workflow_history)))
    else:
        event(article,"Accepted",editor.id,data.note)
        queue_authors(db,article,journal,"article_payment_revision","payment-revision-"+str(len(article.workflow_history)),{"review_note":data.note})
    notify(db,db.get(Editor,journal.editor_id),"Payment "+("verified" if data.approved else "returned")+": "+article.title,"Author emails are queued.",f"/dashboard/articles/{article.id}/edit")
    journal.updated_at=now();db.commit();return workflow_output(db,article)


class Rejection(BaseModel):
    comments:str=Field(min_length=5,max_length=5000)
    model_config=ConfigDict(extra="forbid",str_strip_whitespace=True)

@router.post("/editor/articles/{article_id}/reject")
def reject_article(article_id:int,data:Rejection,editor:Editor=Depends(editor_account),db:Session=Depends(get_db)):
    journal,article=private_article(db,editor,article_id)
    if article.status!="Submitted": raise HTTPException(409,"Only a submitted article can be rejected")
    event(article,"Rejected",editor.id,data.comments)
    queue_authors(db,article,journal,"article_rejected","rejected-"+str(len(article.workflow_history)),{"review_comments":data.comments})
    notify(db,db.get(Editor,journal.editor_id),"Article rejected: "+article.title,"Rejection comments have been queued for all authors. Upload their revision in the same article record.",f"/dashboard/articles/{article.id}/edit")
    journal.updated_at=now();db.commit();return workflow_output(db,article)

class ManuscriptUpdate(BaseModel):
    title:str=Field(min_length=1,max_length=300)
    author_details:list[AuthorContact]=Field(min_length=1,max_length=50)
    word_base64:str|None=Field(default=None,max_length=13981020)
    model_config=ConfigDict(extra="forbid",str_strip_whitespace=True)

@router.patch("/editor/articles/{article_id}/manuscript")
def revise_manuscript(article_id:int,data:ManuscriptUpdate,editor:Editor=Depends(editor_account),db:Session=Depends(get_db)):
    journal,article=private_article(db,editor,article_id)
    if article.status not in {"Submitted","Rejected"}: raise HTTPException(409,"Only submitted or rejected manuscripts can be revised")
    from app.doi_service import protect_article
    protect_article(db,article)
    if article.status=="Rejected" and not data.word_base64: raise HTTPException(422,"Upload the revised Word document to resubmit this article")
    if data.word_base64:
        previous_hash=hashlib.sha256(article.word_content).hexdigest() if article.word_content else ""
        article.word_content=validate_word(data.word_base64)
        article.reviewer_manuscript=None;article.reviewer_manuscript_type=""
        # A revision invalidates the old final PDF; retain its fingerprint in the audit history.
        article.pdf_content=None;article.pdf_size=0;article.pdf_filename=None
    article.title=data.title
    article.author_details=[{**author.model_dump(),"email":str(author.email).lower()} for author in data.author_details]
    article.authors=[author["name"] for author in article.author_details]
    article.submitter_name=article.author_details[0]["name"];article.submitter_email=article.author_details[0]["email"]
    article.doi_metadata={**(article.doi_metadata or {}),"creators":[{"name":a["name"],"affiliation":a["affiliation"],"orcid":""} for a in article.author_details],"rights_confirmed":False}
    event(article,"Submitted",editor.id,"Revised Word manuscript uploaded; previous SHA-256: "+previous_hash if data.word_base64 else "Author details updated")
    if data.word_base64: queue_authors(db,article,journal,"article_received","revision-"+str(len(article.workflow_history)))
    journal.updated_at=now();db.commit();return article_output(db,article)

@router.post("/editor/articles/{article_id}/emails/retry")
def retry_author_emails(article_id:int,editor:Editor=Depends(editor_account),db:Session=Depends(get_db)):
    _,article=private_article(db,editor,article_id)
    for row in db.scalars(select(ArticleWorkflowEmail).where(ArticleWorkflowEmail.article_id==article.id,ArticleWorkflowEmail.status=="Failed").with_for_update()):
        row.status="Pending";row.attempts=0;row.next_attempt_at=now();row.lease_until=None;row.last_error=""
    db.commit();return workflow_output(db,article)

class ReviewerManuscriptInput(BaseModel):
    anonymized_confirmed: StrictBool = False
    use_original: StrictBool = False
    file_type: Literal["docx","pdf"] | None = None
    file_base64: str | None = Field(default=None,max_length=13981020)
    model_config=ConfigDict(extra="forbid")

@router.patch("/editor/articles/{article_id}/reviewer-manuscript")
def save_reviewer_manuscript(article_id:int,data:ReviewerManuscriptInput,editor:Editor=Depends(editor_account),db:Session=Depends(get_db)):
    journal,article=private_article(db,editor,article_id)
    if article.status != "Submitted": raise HTTPException(409,"Review manuscript can only be prepared for a submitted article")
    if data.use_original:
        if data.file_type or data.file_base64: raise HTTPException(422,"Choose the original manuscript or upload a review copy, not both")
        if article.word_content: content=article.word_content;file_type="docx"
        elif article.pdf_content: content=article.pdf_content;file_type="pdf"
        else: raise HTTPException(422,"The original manuscript is not available")
        note="Editor selected the original manuscript for reviewers; author information may be visible"
    else:
        if not data.anonymized_confirmed: raise HTTPException(422,"Confirm that author-identifying information has been removed")
        if not data.file_base64 or not data.file_type: raise HTTPException(422,"Upload a review manuscript")
        file_type=data.file_type
        if file_type=="docx": content=validate_word(data.file_base64)
        else:
            try: content=base64.b64decode(data.file_base64,validate=True)
            except (ValueError,binascii.Error): raise HTTPException(422,"Upload a valid PDF")
            if len(content)>10485760 or not content.startswith(b"%PDF-") or b"%%EOF" not in content[-2048:]: raise HTTPException(422,"Upload a valid PDF up to 10 MB")
        note="Editor uploaded a manuscript prepared for reviewers"
    article.reviewer_manuscript=content;article.reviewer_manuscript_type=file_type
    article.workflow_history=[*(article.workflow_history or []),{"at":now().isoformat(),"status":article.status,"actor":editor.id,"note":note}]
    journal.updated_at=now();db.commit()
    return workflow_output(db,article)

