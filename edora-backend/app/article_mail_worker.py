"""At-least-once durable delivery of author workflow emails."""
import logging,time
from datetime import timedelta
from sqlalchemy import select,or_
from app.database import SessionLocal
from app.models import ArticleWorkflowEmail,JournalArticle,now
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
            subject,body=render_email(row.template,row.context)
            attachments=[]
            if row.template=="article_accepted":
                article=db.get(JournalArticle,row.article_id)
                if not article or not article.acceptance_letter:raise ValueError("Acceptance letter unavailable")
                attachments=[(f"acceptance-{article.id}.pdf",article.acceptance_letter,"application","pdf")]
            send_email(row.recipient,subject,body,attachments=attachments)
            row.status="Sent";row.last_error=""
        except Exception as error:
            # Never record recipient, payment token, bank details or exception bodies in logs.
            row.status="Failed" if row.attempts>=8 else "Retrying";row.last_error=type(error).__name__
            row.next_attempt_at=now()+timedelta(seconds=min(3600,30*2**row.attempts))
            logger.warning("Article email %s delivery failed (%s)",identifier,type(error).__name__)
        row.lease_until=None;db.commit()
    return True

def main():
    logging.basicConfig(level=logging.INFO)
    while True:
        try:
            if not process_one():time.sleep(settings.article_mail_poll_seconds)
        except Exception:
            logger.exception("Article mail worker failed")
            time.sleep(settings.article_mail_poll_seconds)
if __name__=="__main__": main()
