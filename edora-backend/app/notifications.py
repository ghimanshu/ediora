"""Queue notifications in the same transaction as the email-producing event."""
from sqlalchemy import select
from app.models import Notification, Editor

def notify(db, account, subject, body, link=""):
    db.add(Notification(editor_id=account.id,subject=subject,body=body,link=link,is_read=False))

def notify_admins(db, subject, body, link="", recipient_email=""):
    admins=db.scalars(select(Editor).where(Editor.role=="super_admin",Editor.is_active.is_(True))).all()
    ids=set()
    for account in admins:
        notify(db,account,subject,body,link);ids.add(account.id)
    if recipient_email:
        account=db.scalar(select(Editor).where(Editor.email==recipient_email))
        if account and account.id not in ids: notify(db,account,subject,body,link if account.role=="super_admin" else "")
