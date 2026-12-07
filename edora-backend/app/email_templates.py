"""Database-backed email rendering; template values are escaped in HTML."""
from datetime import datetime, timezone
from html import escape
from string import Template
import re
from app.config import settings

from app.database import SessionLocal
from app.models import EmailTemplate, JournalEmailTemplate, EmailTemplateLayout

class EmailBody(str):
    def __new__(cls,text,html):
        result=super().__new__(cls,text)
        result.html=html
        return result

def render_email(name,context=None,journal_id=None):
    if not re.fullmatch(r"[a-z][a-z0-9_]*",name): raise ValueError("Invalid email template name")
    with SessionLocal() as db:
        template = db.get(JournalEmailTemplate, (journal_id, name)) if journal_id is not None else None
        if journal_id is None: template = db.get(EmailTemplate, name)
        layout = db.get(EmailTemplateLayout, 1)
        if template is None or layout is None: raise ValueError("Email template is not configured")
        spec={"subject":template.subject,"text":template.text,"html":template.html}
        layout_html=layout.html
    values={"app_name":"JournalSetu","platform_website_url":settings.platform_website_url.rstrip("/"),"frontend_url":settings.frontend_url.rstrip("/"),"year":str(datetime.now(timezone.utc).year),**(context or {})}
    values={key:str(value) if value is not None else "" for key,value in values.items()}
    values["email_header_name"]=values.get("journal_name") or values["app_name"]
    values["email_header_description"]=values.get("journal_description","") if values.get("journal_name") else ""
    subject=Template(spec["subject"]).substitute(values)
    if "\r" in subject or "\n" in subject: raise ValueError("Email subject must be a single line")
    text=Template(spec["text"]).substitute(values)
    if values.get("journal_name"): text=values["journal_name"]+"\n"+values["email_header_description"]+"\n\n"+text
    text+="\n\nPowered by JournalSetu - "+values["platform_website_url"]
    content=Template(spec["html"]).substitute({key:escape(value,quote=True) for key,value in values.items()})
    layout_values={key:escape(value,quote=True) for key,value in values.items()}
    layout_values.update(subject=escape(subject),content=content)
    html=Template(layout_html).substitute(layout_values)
    return subject,EmailBody(text,html)
