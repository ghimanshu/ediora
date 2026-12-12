from datetime import datetime, timedelta, timezone
import base64
import hashlib
import hmac
import secrets
from io import BytesIO
from PIL import Image, ImageDraw, ImageFont
import logging
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select, delete, func, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session as DBSession
from app.config import settings
from app.database import get_db
from app.models import Editor, Verification, Session, Contact, WebsiteTemplateSelection, EditorJournal, EditorJournalPage, JournalIssue, JournalVolume, JournalArticle, JournalAccount, ReviewerAssignment, RegistrationCaptcha
from app.schemas import AdminUserUpdate, UserList, Register, Login, TokenInput, EditorOutput, EmailInput, ContactInput
from app.security import password_hasher, DUMMY_HASH, new_token, digest
from app.emails import send_email
from app.email_templates import render_email
from app.notifications import notify, notify_admins

router = APIRouter(prefix="/api/v1")
bearer = HTTPBearer(auto_error=False)
logger = logging.getLogger(__name__)
GENERIC = {"message": "If eligible, a verification email has been sent. Check your inbox."}
REGISTRATION_RECEIVED = {"message": "Registration received. Check your email for the verification link."}

def now():
    return datetime.now(timezone.utc)

def verification_email(db, editor):
    # Caller locks the editor row so concurrent resends cannot create extra valid links.
    db.execute(delete(Verification).where(Verification.editor_id == editor.id))
    token = new_token()
    db.add(Verification(token_hash=digest(token), editor_id=editor.id,
                        expires_at=now() + timedelta(minutes=settings.verification_minutes)))
    notify(db, editor, "Verify your JournalSetu email", "A verification email was requested for your account. Follow the link in your email to verify your address.")
    db.commit()
    try:
        send_email(editor.email,*render_email("verification",{"verification_minutes":settings.verification_minutes,"verification_url":f"{settings.frontend_url}/verify-email?token={token}"}))
        return True
    except Exception:
        # Keep account recoverable via resend; never log tokens or mail body.
        logger.warning("Verification delivery failed; use resend after checking SMTP configuration")
        return False

@router.get("/auth/register/captcha")
def registration_captcha(db: DBSession = Depends(get_db)):
    db.execute(delete(RegistrationCaptcha).where(RegistrationCaptcha.expires_at < now()))
    token = secrets.token_hex(24)
    answer = "".join(secrets.choice("ABCDEFGHJKLMNPQRSTUVWXYZ23456789") for _ in range(6))
    answer_hash = hashlib.sha256((token + answer).encode()).hexdigest()
    db.add(RegistrationCaptcha(id=token, answer_hash=answer_hash, expires_at=now() + timedelta(minutes=10)))
    db.commit()
    image = Image.new("RGB", (190, 55), "#85e8ad")
    draw = ImageDraw.Draw(image)
    for _ in range(6):
        draw.line((0, secrets.randbelow(55), 190, secrets.randbelow(55)), fill="#09341cd5", width=1)
    try:
        font = ImageFont.truetype("DejaVuSans-Bold.ttf", 29)
    except OSError:
        font = ImageFont.load_default()
    for i, char in enumerate(answer):
        glyph = Image.new("RGBA", (36, 45), (0, 0, 0, 0))
        ImageDraw.Draw(glyph).text((5, 3), char, font=font, fill="#0b9c6b")
        glyph = glyph.rotate(secrets.randbelow(31) - 15, resample=Image.Resampling.BICUBIC)
        image.paste(glyph, (11 + i * 27, 2 + secrets.randbelow(8)), glyph)
    for _ in range(55):
        x, y = secrets.randbelow(190), secrets.randbelow(55)
        draw.point((x, y), fill="#43ae7c")
    output = BytesIO()
    image.save(output, format="PNG")
    return {"captcha_id": token, "image": "data:image/png;base64," + base64.b64encode(output.getvalue()).decode(), "expires_in": 600}

@router.post("/auth/register", status_code=202)
def register(data: Register, db: DBSession = Depends(get_db)):
    challenge = db.scalar(select(RegistrationCaptcha).where(RegistrationCaptcha.id == data.captcha_id, RegistrationCaptcha.expires_at > now()).with_for_update())
    if not challenge:
        raise HTTPException(422, "Verification code expired or already used. Refresh the code and try again.")
    answer_hash = hashlib.sha256((data.captcha_id + data.captcha_answer.strip().upper()).encode()).hexdigest()
    valid = hmac.compare_digest(challenge.answer_hash, answer_hash)
    db.delete(challenge)
    db.commit()
    if not valid:
        raise HTTPException(422, "Incorrect verification code. Please try the new code.")
    if db.scalar(select(Editor).where(Editor.email == data.email)):
        return REGISTRATION_RECEIVED
    purchase = data.pending_purchase
    editor = Editor(**data.model_dump(exclude={"password", "captcha_id", "captcha_answer", "pending_purchase"}), password_hash=password_hasher.hash(data.password), approval_status="Approved")
    db.add(editor)
    try:
        db.flush()
        db.commit()
    except IntegrityError:
        db.rollback()
        return REGISTRATION_RECEIVED
    verification_email(db, editor)
    if purchase:
        plan = str(purchase.get("plan", "Selected plan"))[:120]
        addons = str(purchase.get("addons", "No add-ons selected"))[:2000]
        notify(db, editor, "Continue your JournalSetu purchase", f"Your pending purchase is saved. Plan: {plan}. Add-ons: {addons}. Sign in after verifying your email to continue checkout.", "/pricing/checkout")
        db.commit()
    return REGISTRATION_RECEIVED

@router.post("/auth/resend-verification", status_code=202)
def resend(data: EmailInput, db: DBSession = Depends(get_db)):
    editor = db.scalar(select(Editor).where(Editor.email == data.email).with_for_update())
    if editor and editor.is_active and not editor.is_verified and (editor.role != "editor" or editor.approval_status == "Approved"):
        verification_email(db, editor)
    return GENERIC

@router.post("/auth/verify-email")
def verify(data: TokenInput, db: DBSession = Depends(get_db)):
    record = db.scalar(select(Verification).where(Verification.token_hash == digest(data.token),
                       Verification.expires_at > now()).with_for_update())
    if not record:
        raise HTTPException(400, "Verification link is invalid or expired. Request a new link.")
    editor = db.get(Editor, record.editor_id)
    if not editor or not editor.is_active or (editor.role == "editor" and editor.approval_status != "Approved"):
        raise HTTPException(400, "Verification link is invalid or expired. Request a new link after approval.")
    editor.is_verified = True
    db.execute(delete(Verification).where(Verification.editor_id == editor.id))
    db.commit()
    return {"message": "Email verified. You can now sign in."}

@router.post("/auth/login")
def login(data: Login, db: DBSession = Depends(get_db)):
    editor = db.scalar(select(Editor).where(Editor.email == data.email))
    valid = password_hasher.verify(data.password, editor.password_hash if editor else DUMMY_HASH)
    if not editor or not valid:
        raise HTTPException(401, "Invalid email or password")
    if editor.role in {"author", "reviewer"}:
        raise HTTPException(403, "Sign in through your journal website")
    if not editor.is_active:
        raise HTTPException(403, "Account is inactive")
    if editor.role == "editor" and editor.approval_status != "Approved":
        raise HTTPException(403, "Your editor registration has not been approved")
    if not editor.is_verified:
        raise HTTPException(403, "Verify your email before signing in")
    token = new_token()
    db.add(Session(token_hash=digest(token), editor_id=editor.id,
                   expires_at=now() + timedelta(hours=settings.session_hours)))
    db.commit()
    return {"access_token": token, "token_type": "bearer", "expires_in": settings.session_hours * 3600}

def current_editor(request: Request, credentials: HTTPAuthorizationCredentials | None = Depends(bearer), db: DBSession = Depends(get_db)):
    if not credentials:
        raise HTTPException(401, "Sign in required")
    session = db.scalar(select(Session).where(Session.token_hash == digest(credentials.credentials), Session.expires_at > now()))
    if not session:
        raise HTTPException(401, "Session expired or invalid")
    editor = db.get(Editor, session.editor_id)
    if not editor or not editor.is_verified or not editor.is_active or (editor.role == "editor" and editor.approval_status != "Approved"):
        raise HTTPException(401, "Sign in required")
    requested_code=request.query_params.get("editor_code")
    header_code=request.headers.get("x-editor-code")
    if request.method not in {"GET","HEAD","OPTIONS"} and not (header_code or requested_code):
        raise HTTPException(422,"Editor code is required")
    for code in (requested_code,header_code):
        if code is not None and code != editor.public_code:
            raise HTTPException(403,"Editor code does not match the authenticated account")
    return editor

@router.get("/auth/me", response_model=EditorOutput)
def me(editor: Editor = Depends(current_editor)):
    return editor

@router.post("/auth/logout", status_code=204)
def logout(editor: Editor = Depends(current_editor), credentials: HTTPAuthorizationCredentials | None = Depends(bearer), db: DBSession = Depends(get_db)):
    if credentials:
        db.execute(delete(Session).where(Session.token_hash == digest(credentials.credentials)))
        db.commit()

@router.post("/contact", status_code=201)
def contact(data: ContactInput, db: DBSession = Depends(get_db)):
    record = Contact(**data.model_dump())
    db.add(record)
    notify_admins(db, "New JournalSetu contact request", f"Name: {data.name}\nEmail: {data.email}\n\n{data.message}", recipient_email=settings.contact_to)
    db.commit()
    try:
        send_email(settings.contact_to,*render_email("contact_request",{"sender_name":data.name,"sender_email":data.email,"message":data.message}))
    except Exception:
        logger.warning("Contact notification failed; contact remains saved in database")
    return {"message": "Thank you. Your message has been saved."}

def current_admin(editor: Editor = Depends(current_editor)):
    if editor.role != "super_admin":
        raise HTTPException(403, "Super admin access required")
    return editor

@router.get("/admin/users", response_model=UserList)
def list_users(offset: int = Query(0, ge=0), limit: int = Query(20, ge=1, le=100),
               search: str = Query("", max_length=254),
               admin: Editor = Depends(current_admin), db: DBSession = Depends(get_db)):
    filters = []
    if search.strip():
        term = "%" + search.strip().replace("!", "!!").replace("%", "!%").replace("_", "!_") + "%"
        filters.append(or_(*(column.ilike(term, escape="!") for column in
                            (Editor.email, Editor.first_name, Editor.last_name))))
    users = db.scalars(select(Editor).where(*filters).order_by(Editor.id.desc()).offset(offset).limit(limit)).all()
    ids = [user.id for user in users]
    journals = {user.id: set() for user in users}
    if ids:
        for user_id, name in db.execute(select(JournalAccount.user_id, EditorJournal.name).join(EditorJournal, EditorJournal.id == JournalAccount.journal_id).where(JournalAccount.user_id.in_(ids))):
            journals[user_id].add(name)
        # Existing global reviewers may have assignments across multiple journals.
        for user_id, name in db.execute(select(ReviewerAssignment.reviewer_id, EditorJournal.name).join(JournalArticle, JournalArticle.id == ReviewerAssignment.article_id).join(EditorJournal, EditorJournal.id == JournalArticle.journal_id).where(ReviewerAssignment.reviewer_id.in_(ids))):
            journals[user_id].add(name)
    items = [{**EditorOutput.model_validate(user).model_dump(), "associated_journals": sorted(journals[user.id])} for user in users]
    return {"items": items, "total": db.scalar(select(func.count()).select_from(Editor).where(*filters))}

def managed_user(db, user_id, allow_admin=False):
    editor = db.scalar(select(Editor).where(Editor.id == user_id).with_for_update())
    if not editor:
        raise HTTPException(404, "User not found")
    if editor.role == "super_admin" and not allow_admin:
        raise HTTPException(403, "Super admin accounts are protected")
    return editor

@router.patch("/admin/users/{user_id}", response_model=EditorOutput)
def update_user(user_id: int, data: AdminUserUpdate, admin: Editor = Depends(current_admin),
                db: DBSession = Depends(get_db)):
    editor = managed_user(db, user_id, allow_admin=True)
    if editor.role == "super_admin" and not data.is_active:
        raise HTTPException(403, "Super admin accounts cannot be deactivated here")
    if editor.role == "editor" and (not data.last_name.strip() or not data.phone):
        raise HTTPException(422, "Last name and phone are required for editors")
    email_changed = editor.email != data.email
    try:
        for key, value in data.model_dump(exclude={"password"}).items():
            setattr(editor, key, value)
        if email_changed:
            editor.is_verified = False
            db.execute(delete(Verification).where(Verification.editor_id == user_id))
        if email_changed or not editor.is_active:
            db.execute(delete(Session).where(Session.editor_id == user_id))
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Email is already registered")
    return editor

@router.delete("/admin/users/{user_id}", status_code=204)
def delete_user(user_id: int, admin: Editor = Depends(current_admin), db: DBSession = Depends(get_db)):
    editor = managed_user(db, user_id)
    journal_ids = select(EditorJournal.id).where(EditorJournal.editor_id == user_id)
    from app.models import ArticleDoiRequest
    if db.scalar(select(ArticleDoiRequest.id).join(JournalArticle,JournalArticle.id==ArticleDoiRequest.article_id).where(JournalArticle.journal_id.in_(journal_ids))):
        raise HTTPException(409,"Preserve this editor: their journals have DOI request history")
    issue_ids = select(JournalIssue.id).where(JournalIssue.journal_id.in_(journal_ids))
    db.execute(delete(JournalArticle).where(JournalArticle.journal_id.in_(journal_ids)))
    db.execute(delete(JournalIssue).where(JournalIssue.journal_id.in_(journal_ids)))
    db.execute(delete(JournalVolume).where(JournalVolume.journal_id.in_(journal_ids)))
    db.execute(delete(EditorJournalPage).where(EditorJournalPage.journal_id.in_(journal_ids)))
    db.execute(delete(EditorJournal).where(EditorJournal.editor_id == user_id))
    for model in (Session, Verification, WebsiteTemplateSelection):
        db.execute(delete(model).where(model.editor_id == user_id))
    db.delete(editor)
    db.commit()
