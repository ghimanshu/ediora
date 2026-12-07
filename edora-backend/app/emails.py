import smtplib
import ssl
import logging
from contextlib import contextmanager
from email.message import EmailMessage
from app.config import settings
from app.email_templates import render_email

logger=logging.getLogger(__name__)

def smtp_transport():
    if settings.smtp_starttls and settings.smtp_ssl:
        raise ValueError("Choose one SMTP encryption mode: STARTTLS on port 587 (SMTP_SSL=false), or SSL on port 465 (SMTP_STARTTLS=false)")
    if settings.smtp_username and not (settings.smtp_starttls or settings.smtp_ssl):
        raise ValueError("SMTP authentication requires STARTTLS or SSL")
    return "SSL" if settings.smtp_ssl else "STARTTLS" if settings.smtp_starttls else "plain"

@contextmanager
def smtp_connection(timeout=15):
    transport=smtp_transport()
    context=ssl.create_default_context()
    if transport=="SSL":
        connection=smtplib.SMTP_SSL(settings.smtp_host,settings.smtp_port,timeout=timeout,context=context)
    else:
        connection=smtplib.SMTP(settings.smtp_host,settings.smtp_port,timeout=timeout)
    try:
        connection.ehlo()
        if transport=="STARTTLS":
            connection.starttls(context=context)
            connection.ehlo()
        if settings.smtp_username:
            password=settings.smtp_password.get_secret_value() if hasattr(settings.smtp_password,"get_secret_value") else settings.smtp_password
            connection.login(settings.smtp_username,password)
        yield connection
    finally:
        try: connection.quit()
        except (OSError,smtplib.SMTPException): connection.close()

def deliver(message,timeout=15):
    try:
        with smtp_connection(timeout=timeout) as smtp:
            refused=smtp.send_message(message)
            if refused: raise smtplib.SMTPRecipientsRefused(refused)
    except (OSError,smtplib.SMTPException,ValueError) as error:
        # Exclude credentials, message bodies and recipient addresses from diagnostics.
        logger.error("SMTP delivery failed: host=%s port=%s error=%s code=%s",settings.smtp_host,settings.smtp_port,type(error).__name__,getattr(error,"smtp_code","unavailable"))
        raise


def send_email(to: str, subject: str, body: str, attachments=()):
    message = EmailMessage()
    message["From"] = settings.email_from
    message["To"] = to
    if getattr(body,"reply_to",None): message["Reply-To"]=body.reply_to
    message["Subject"] = subject
    message.set_content(str(body))
    if getattr(body,"html",None): message.add_alternative(body.html,subtype="html")
    for filename,content,maintype,subtype in attachments:
        message.add_attachment(content,maintype=maintype,subtype=subtype,filename=filename)
    deliver(message)

def send_manuscript_email(to: str, journal_name: str, submission, journal_description=""):
    message = EmailMessage()
    message["From"] = settings.email_from
    message["To"] = to
    message["Reply-To"] = submission.submitter_email
    subject,body=render_email("manuscript_submission",{"journal_name":journal_name,"journal_description":journal_description,"submission_id":submission.id,"submitter_name":submission.submitter_name,"submitter_email":submission.submitter_email,"article_title":submission.title,"authors":", ".join(submission.authors),"how_to_cite":submission.how_to_cite,"abstract":submission.abstract},journal_id=submission.journal_id)
    message["Subject"] = subject
    message.set_content(str(body))
    message.add_alternative(body.html,subtype="html")
    if getattr(submission,"word_content",None):
        message.add_attachment(submission.word_content,maintype="application",subtype="vnd.openxmlformats-officedocument.wordprocessingml.document",filename=f"manuscript-{submission.id}.docx")
    else:
        message.add_attachment(submission.pdf_content, maintype="application", subtype="pdf", filename=f"manuscript-{submission.id}.pdf")
    deliver(message)
