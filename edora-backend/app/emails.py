import smtplib
from email.message import EmailMessage
from app.config import settings
from app.email_templates import render_email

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
    with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=10) as smtp:
        if settings.smtp_starttls:
            smtp.starttls()
        if settings.smtp_username:
            smtp.login(settings.smtp_username, settings.smtp_password)
        smtp.send_message(message)

def send_manuscript_email(to: str, journal_name: str, submission):
    message = EmailMessage()
    message["From"] = settings.email_from
    message["To"] = to
    message["Reply-To"] = submission.submitter_email
    subject,body=render_email("manuscript_submission",{"journal_name":journal_name,"submission_id":submission.id,"submitter_name":submission.submitter_name,"submitter_email":submission.submitter_email,"article_title":submission.title,"authors":", ".join(submission.authors),"how_to_cite":submission.how_to_cite,"abstract":submission.abstract})
    message["Subject"] = subject
    message.set_content(str(body))
    message.add_alternative(body.html,subtype="html")
    if getattr(submission,"word_content",None):
        message.add_attachment(submission.word_content,maintype="application",subtype="vnd.openxmlformats-officedocument.wordprocessingml.document",filename=f"manuscript-{submission.id}.docx")
    else:
        message.add_attachment(submission.pdf_content, maintype="application", subtype="pdf", filename=f"manuscript-{submission.id}.pdf")
    with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=15) as smtp:
        if settings.smtp_starttls:
            smtp.starttls()
        if settings.smtp_username:
            smtp.login(settings.smtp_username, settings.smtp_password)
        smtp.send_message(message)
