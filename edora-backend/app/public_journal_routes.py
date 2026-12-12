from app.journal_identity import journal_identity,journal_layout
from app.editor_board import is_board_page,board_html
from app.routes import bearer, current_editor
from fastapi.security import HTTPAuthorizationCredentials
from app.journal_menu import menu_order
from fastapi import APIRouter, Depends, HTTPException, Path, Request
from sqlalchemy import select
from sqlalchemy.orm import Session as DBSession
from app.database import get_db
from app.models import Editor, EditorJournal, EditorJournalPage
from app.page_schemas import PageInput
from app.journal_schemas import PublicJournal

router = APIRouter(prefix="/api/v1/public/journals")

@router.get("/by-id/{editor_id}/{journal_id}/pages/{page_id}")
def public_journal_page(editor_id: int, journal_id: int, page_id: int, db: DBSession = Depends(get_db)):
    result = db.execute(select(EditorJournal, EditorJournalPage).join(Editor, Editor.id == EditorJournal.editor_id).join(
        EditorJournalPage, EditorJournalPage.journal_id == EditorJournal.id
    ).where(Editor.id == editor_id, EditorJournal.id == journal_id, EditorJournalPage.id == page_id,
            EditorJournal.status == "Published", Editor.role == "editor", Editor.is_active.is_(True),
            Editor.is_verified.is_(True), EditorJournalPage.is_active.is_(True))).first()
    if not result:
        raise HTTPException(404, "Page not found")
    journal, page = result
    content = board_html(journal.journal_info) if is_board_page(page.slug, page.title) else page.content_html
    return {"editor_id": editor_id, "journal_id": journal_id, "page_id": page_id, "content_html": content}

@router.get("/{editor_code}/{journal_slug}", response_model=PublicJournal)
def public_journal(request: Request, credentials: HTTPAuthorizationCredentials | None = Depends(bearer), editor_code: str = Path(pattern=r"^[a-z0-9]{8}$"),
                   journal_slug: str = Path(min_length=1, max_length=150, pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$"),
                   db: DBSession = Depends(get_db)):
    result = db.execute(select(EditorJournal, Editor.public_code, Editor.email).join(Editor, Editor.id == EditorJournal.editor_id).where(
        Editor.public_code == editor_code, EditorJournal.slug == journal_slug,
        Editor.role == "editor", Editor.is_active.is_(True), Editor.is_verified.is_(True))).first()
    if not result:
        raise HTTPException(404, "Journal not found")
    journal, code, email = result
    if journal.status != "Published":
        try:
            viewer=current_editor(request,credentials,db)
        except HTTPException:
            raise HTTPException(404,"Journal not found")
        if viewer.role != "super_admin" and viewer.id != journal.editor_id:
            raise HTTPException(404,"Journal not found")
    pages = db.scalars(select(EditorJournalPage).where(EditorJournalPage.journal_id == journal.id).order_by(EditorJournalPage.position)).all()
    inactive_slugs = [page.slug for page in pages if not page.is_active]
    pages = [page for page in pages if page.is_active]
    from app.author_matrix import author_matrix
    return {"author_matrix": author_matrix(db, journal.id), "logo_data_url": journal.logo_data_url, "inactive_page_slugs": inactive_slugs, "menu_order": menu_order(journal, pages, inactive_slugs), "editor_email": email, "journal_info": journal_identity(journal), "name": journal.name, "slug": journal.slug, "editor_code": code, "template_layout": journal_layout(journal),
            "pages": [{**PageInput(title="Editor Board" if is_board_page(p.slug,p.title) else p.title, slug=p.slug, content_html="<p>Editor Board</p>" if is_board_page(p.slug,p.title) else p.content_html).model_dump(), "menu_group": p.menu_group, "content_html":board_html(journal.journal_info) if is_board_page(p.slug,p.title) else p.content_html} for p in pages]}
