import json
from pathlib import Path
from string import Template
from types import SimpleNamespace
import pytest
from app import email_templates,emails


def sample_context(spec):
    return {key:"Example" for value in spec.values() for key in Template(value).get_identifiers()}


def test_every_email_template_renders_text_and_html():
    files=list(email_templates.TEMPLATE_DIR.glob("*.json"))
    assert len(files)==15
    for path in files:
        spec=json.loads(path.read_text())
        subject,body=email_templates.render_email(path.stem,sample_context(spec))
        assert subject and str(body) and "<!doctype html>" in body.html
        assert "${" not in subject+body+body.html


def test_live_template_edits_and_escaped_values(tmp_path,monkeypatch):
    monkeypatch.setattr(email_templates,"TEMPLATE_DIR",tmp_path)
    (tmp_path/"layout.html").write_text("<html>${subject}${content}</html>")
    file=tmp_path/"example.json"
    file.write_text(json.dumps({"subject":"Hello ${name}","text":"${message}","html":"<p>${message}</p>"}))
    subject,body=email_templates.render_email("example",{"name":"Editor","message":"<script>alert(1)</script>"})
    assert "<script>" in body and "<script>" not in body.html
    assert "&lt;script&gt;" in body.html
    file.write_text(json.dumps({"subject":"Changed ${name}","text":"Updated","html":"<p>Updated</p>"}))
    assert email_templates.render_email("example",{"name":"Editor"})[0]=="Changed Editor"
    with pytest.raises(KeyError): email_templates.render_email("example",{})
    with pytest.raises(ValueError): email_templates.render_email("../example",{})
    with pytest.raises(ValueError): email_templates.render_email("example",{"name":"Bad\nSubject"})


def test_smtp_plain_html_and_manuscript_attachment(monkeypatch):
    messages=[]
    class SMTP:
        def __init__(self,*args,**kwargs): pass
        def __enter__(self): return self
        def __exit__(self,*args): pass
        def starttls(self): pass
        def login(self,*args): pass
        def send_message(self,message): messages.append(message)
    monkeypatch.setattr(emails.smtplib,"SMTP",SMTP)
    subject,body=email_templates.render_email("verification",{"verification_minutes":30,"verification_url":"https://example.com/verify?token=test"})
    emails.send_email("reader@example.com",subject,body)
    assert messages[0].get_body(preferencelist=("plain",))
    assert 'href="https://example.com/verify?token=test"' in messages[0].get_body(preferencelist=("html",)).get_content()
    submission=SimpleNamespace(id=3,submitter_email="visitor@example.com",submitter_name="Visitor",title="Article",authors=["One","Two"],how_to_cite="Citation",abstract="Abstract",pdf_content=b"%PDF-test")
    emails.send_manuscript_email("editor@example.com","Journal",submission)
    assert messages[1]["Reply-To"]==submission.submitter_email
    assert "One, Two" in messages[1].get_body(preferencelist=("plain",)).get_content()
    assert messages[1].get_body(preferencelist=("html",))
    attachment=list(messages[1].iter_attachments())[0]
    assert attachment.get_payload(decode=True)==b"%PDF-test"
    assert attachment.get_filename()=="manuscript-3.pdf"
