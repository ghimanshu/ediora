"""At-least-once durable delivery of author workflow emails."""
import logging,time
from datetime import timedelta
from sqlalchemy import select,or_
from app.database import SessionLocal
from app.models import ArticleWorkflowEmail,JournalArticle,ReviewerAssignment,JournalEmailOutbox,AccountEmailOutbox,now
from app.email_templates import render_email
from app.emails import send_email
from app.config import settings
logger=logging.getLogger(__name__)

def process_one():
    with SessionLocal() as db:
        row=db.scalar(select(ArticleWorkflowEmail).where(ArticleWorkflowEmail.status.in_(["Pending","Retrying","Sending"]),ArticleWorkflowEmail.next_attempt_at<=now(),or_(ArticleWorkflowEmail.lease_until.is_(None),ArticleWorkflowEmail.lease_until<now())).order_by(ArticleWorkflowEmail.id).with_for_update(skip_locked=True).limit(1))
        if not row:return False
        row.status="Sending";row.lease_until=now()+timedelta(minutes=3);row.attempts+=1
        identifier=row.id;db.commit()
    with SessionLocal() as db:
        row=db.get(ArticleWorkflowEmail,identifier)
        try:
            context=dict(row.context)
            if row.template=="reviewer_assignment":
                assignment=db.scalar(select(ReviewerAssignment).where(ReviewerAssignment.id==context.get("assignment_id"),ReviewerAssignment.article_id==row.article_id).with_for_update())
                if not assignment or assignment.revoked_at or assignment.submitted_at:
                    row.status="Cancelled";row.lease_until=None;db.commit();return True
            ciphertext=context.pop("bank_ciphertext",None);editor_id=context.pop("bank_editor_id",None)
            context["bank_details"]="No bank transfer is required for a waived publication charge."
            if ciphertext:
                from app.account_routes import account_output
                from types import SimpleNamespace
                bank=account_output(SimpleNamespace(bank_ciphertext=ciphertext,apc_amount="0.00",apc_currency="INR"),editor_id)["bank_details"]
                labels=[("account_holder","Account holder"),("bank_name","Bank"),("account_number","Account number"),("branch","Branch"),("routing_code","IFSC / routing / sort code"),("swift_code","SWIFT / BIC"),("iban","IBAN"),("country","Country")]
                context["bank_details"]="\n".join(label+": "+bank[key] for key,label in labels if bank.get(key))
            article=db.get(JournalArticle,row.article_id)
            if not article: raise ValueError("Article unavailable")
            subject,body=render_email(row.template,context,journal_id=article.journal_id)
            body.reply_to=row.context.get("editor_email","")
            attachments=[]
            if row.template=="article_accepted":
                article=db.get(JournalArticle,row.article_id)
                if not article or not article.acceptance_letter:raise ValueError("Acceptance letter unavailable")
                attachments=[(f"acceptance-{article.id}.pdf",article.acceptance_letter,"application","pdf")]
            if row.template=="reviewer_assignment":
                if article.reviewer_manuscript and article.reviewer_manuscript_type=="docx": attachments=[("review-manuscript.docx",article.reviewer_manuscript,"application","vnd.openxmlformats-officedocument.wordprocessingml.document")]
                elif article.reviewer_manuscript and article.reviewer_manuscript_type=="pdf": attachments=[("review-manuscript.pdf",article.reviewer_manuscript,"application","pdf")]
                else: raise ValueError("Anonymized manuscript unavailable")
            send_email(row.recipient,subject,body,attachments=attachments)
            row.status="Sent";row.last_error=""
        except Exception as error:
            # Never record recipient, payment token, bank details or exception bodies in logs.
            row.status="Failed" if row.attempts>=8 else "Retrying";row.last_error=type(error).__name__
            row.next_attempt_at=now()+timedelta(seconds=min(3600,30*2**row.attempts))
            logger.warning("Article email %s delivery failed (%s)",identifier,type(error).__name__)
        row.lease_until=None;db.commit()
    return True

def process_journal_email():
    with SessionLocal() as db:
        row=db.scalar(select(JournalEmailOutbox).where(JournalEmailOutbox.status.in_(["Pending","Retrying","Sending"]),JournalEmailOutbox.next_attempt_at<=now(),or_(JournalEmailOutbox.lease_until.is_(None),JournalEmailOutbox.lease_until<now())).order_by(JournalEmailOutbox.id).with_for_update(skip_locked=True).limit(1))
        if not row: return False
        row.status="Sending";row.lease_until=now()+timedelta(minutes=3);row.attempts+=1
        identifier=row.id;db.commit()
    with SessionLocal() as db:
        row=db.get(JournalEmailOutbox,identifier)
        if not row: return True
        try:
            subject,body=render_email(row.template,row.context,journal_id=row.journal_id)
            body.reply_to=row.context.get("editor_email","")
            send_email(row.recipient,subject,body)
            row.status="Sent";row.last_error=""
        except Exception as error:
            row.status="Failed" if row.attempts>=8 else "Retrying";row.last_error=type(error).__name__
            row.next_attempt_at=now()+timedelta(seconds=min(3600,30*2**row.attempts))
            logger.warning("Journal email %s delivery failed (%s)",identifier,type(error).__name__)
        row.lease_until=None;db.commit()
    return True

def process_account_email():
    with SessionLocal() as db:
        row=db.scalar(select(AccountEmailOutbox).where(AccountEmailOutbox.status.in_(["Pending","Retrying","Sending"]),AccountEmailOutbox.next_attempt_at<=now(),or_(AccountEmailOutbox.lease_until.is_(None),AccountEmailOutbox.lease_until<now())).order_by(AccountEmailOutbox.id).with_for_update(skip_locked=True).limit(1))
        if not row: return False
        row.status="Sending";row.lease_until=now()+timedelta(minutes=3);row.attempts+=1
        identifier=row.id;db.commit()
    with SessionLocal() as db:
        row=db.get(AccountEmailOutbox,identifier)
        if not row: return True
        try:
            subject,body=render_email(row.template,row.context)
            body.reply_to=row.context.get("admin_contact","")
            send_email(row.recipient,subject,body)
            row.status="Sent";row.last_error=""
        except Exception as error:
            row.status="Failed" if row.attempts>=8 else "Retrying";row.last_error=type(error).__name__
            row.next_attempt_at=now()+timedelta(seconds=min(3600,30*2**row.attempts))
            logger.warning("Account email %s delivery failed (%s)",identifier,type(error).__name__)
        row.lease_until=None;db.commit()
    return True

def main():
    logging.basicConfig(level=logging.INFO)
    while True:
        try:
            article_processed=process_one()
            journal_processed=process_journal_email()
            account_processed=process_account_email()
            if not article_processed and not journal_processed and not account_processed:time.sleep(settings.article_mail_poll_seconds)
        except Exception:
            logger.exception("Article mail worker failed")
            time.sleep(settings.article_mail_poll_seconds)
if __name__=="__main__": main()
