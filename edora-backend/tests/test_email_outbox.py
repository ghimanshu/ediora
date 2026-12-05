import json
from sqlalchemy import select
from test_api import setup,client,SessionLocal
from test_zenodo import prepared
from app import email_templates
from app.models import DoiEmailOutbox,now
from app.doi_service import queue_mail
from app.zenodo_worker import deliver_email


def test_queued_mail_uses_latest_template_and_editor_rule_is_not_subject_based(client,prepared,setup,tmp_path,monkeypatch):
    editor,admin,journal,article,body=prepared
    email=client.get("/api/v1/auth/me",headers=editor).json()["email"]
    with SessionLocal() as db:
        queue_mail(db,[email],"DOI registered","Original snapshot",template_name="doi_registered",template_context={"article_title":"Saved article","doi_url":"https://doi.org/10.1234/example"})
        db.commit()
    monkeypatch.setattr(email_templates,"TEMPLATE_DIR",tmp_path)
    (tmp_path/"layout.html").write_text("<html>${content}</html>")
    (tmp_path/"doi_registered.json").write_text(json.dumps({"subject":"Your DOI is ready","text":"Latest: ${article_title}","html":"<p>${article_title}</p>"}))
    assert deliver_email()
    sent=[message for message in setup if message[0]==email and message[1]=="Your DOI is ready"]
    assert len(sent)==1 and sent[0][2]=="Latest: Saved article"
    assert "<p>Saved article</p>" in sent[0][2].html
    with SessionLocal() as db:
        assert db.scalar(select(DoiEmailOutbox)).sent_at is not None


def test_invalid_email_template_retries_without_marking_sent(client,prepared,setup,tmp_path,monkeypatch):
    editor,admin,journal,article,body=prepared
    email=client.get("/api/v1/auth/me",headers=admin).json()["email"]
    monkeypatch.setattr(email_templates,"TEMPLATE_DIR",tmp_path)
    (tmp_path/"layout.html").write_text("${content}")
    file=tmp_path/"doi_requested.json"
    file.write_text(json.dumps({"subject":"Request","text":"${missing}","html":"${missing}"}))
    with SessionLocal() as db:
        queue_mail(db,[email],"Original","Snapshot",template_name="doi_requested",template_context={"article_title":"Research"});db.commit()
    assert deliver_email()
    with SessionLocal() as db:
        row=db.scalar(select(DoiEmailOutbox));assert row.sent_at is None and row.attempts==1
        row.next_attempt_at=now();db.commit()
    file.write_text(json.dumps({"subject":"Repaired","text":"${article_title}","html":"<p>${article_title}</p>"}))
    assert deliver_email()
    assert any(to==email and subject=="Repaired" for to,subject,body in setup)
