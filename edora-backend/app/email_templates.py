"""File-backed email rendering; reload files on every render, never evaluate code."""
from datetime import datetime, timezone
from html import escape
from pathlib import Path
from string import Template
import json
import re
from app.config import settings

TEMPLATE_DIR=Path(__file__).resolve().parent.parent / "email_templates"

class EmailBody(str):
    def __new__(cls,text,html):
        result=super().__new__(cls,text)
        result.html=html
        return result

def render_email(name,context=None):
    if not re.fullmatch(r"[a-z][a-z0-9_]*",name): raise ValueError("Invalid email template name")
    spec=json.loads((TEMPLATE_DIR/(name+".json")).read_text(encoding="utf-8"))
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
    html=Template((TEMPLATE_DIR/"layout.html").read_text(encoding="utf-8")).substitute(layout_values)
    return subject,EmailBody(text,html)
