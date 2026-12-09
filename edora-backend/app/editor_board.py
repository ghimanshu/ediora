"""Journal-level publication lock and generated Editor Board pages."""
from html import escape
import json
from pathlib import Path
from sqlalchemy import select
from fastapi import HTTPException
from app.models import EditorJournalPage,now

COUNTRIES=json.loads((Path(__file__).parent/"countries.json").read_text())
BOARD_SLUGS={"editorial-team","editorialteam","editor-board","editorial-board"}

def is_board_page(slug,title=""):
    return slug in BOARD_SLUGS or title.strip().casefold() in {"editorial team","editor board","editorial board"}

def journal_level(info):
    from app.journal_schemas import JournalInfo
    return JournalInfo.model_validate(info or {}).journal_level

def protect_journal_level(journal,data):
    if journal.editorial_locked_at and journal_level(journal.journal_info)!=journal_level(data):
        raise HTTPException(409,"Journal level cannot be changed after first publication.")

def protect_existing_board_members(journal,members):
    if not journal.editorial_locked_at: return
    from app.journal_schemas import EditorialBoardMember
    saved=(journal.journal_info or {}).get("editorial_board",[])
    saved_members=[EditorialBoardMember.model_validate(member).model_dump() for member in saved]
    proposed_members=[member.model_dump() for member in members]
    if proposed_members[:len(saved_members)]!=saved_members:
        raise HTTPException(409,"Existing editorial board members cannot be edited, removed, or reordered after first publication. New members may only be added at the end.")

def lock_journal_level(journal):
    if journal.editorial_locked_at is None: journal.editorial_locked_at=now()

BOARD_CATEGORIES=[("Editor-in-Chief","Editor-in-Chief"),("Managing Editor","Managing Editors"),("Associate Editor","Associate Editors"),("Editorial Board Member","Editorial Board Members")]

def board_html(info):
    parts=['<section class="editor-board-page" data-editor-board><h1>Editor Board</h1>']
    groups={role:[] for role,_ in BOARD_CATEGORIES}
    for member in (info or {}).get("editorial_board",[]):
        role=member.get("role","Editorial Board Member")
        groups[role if role in groups else "Editorial Board Member"].append(member)
    for role,label in BOARD_CATEGORIES:
        members=groups[role]
        if not members: continue
        count=str(len(members))+(' member' if len(members)==1 else ' members')
        parts.append('<section class="editor-board-category"><header class="editor-board-category-heading"><h2>'+label+'</h2><span>'+count+'</span></header><div class="editor-board-grid">')
        for member in members:
            name=(member.get("first_name","")+" "+member.get("last_name","")).strip() or member.get("name","")
            parts.append('<article class="editor-board-card"><h3>'+escape(name)+'</h3>')
            for key,detail_label in [("institution","Institution"),("country","Country")]:
                value=member.get(key,"")
                if value: parts.append('<p><strong>'+detail_label+':</strong> '+escape(COUNTRIES.get(value,value))+'</p>')
            email=member.get("official_email") or member.get("email","")
            if email: parts.append('<p class="editor-board-email"><strong>Official email:</strong> <a href="mailto:'+escape(email,quote=True)+'">'+escape(email)+'</a></p>')
            parts.append('</article>')
        parts.append('</div></section>')
    if not any(groups.values()): parts.append('<p>Editor board information will appear here.</p>')
    parts.append('</section>');return ''.join(parts)


def ensure_board_page(db,journal):
    pages=db.scalars(select(EditorJournalPage).where(EditorJournalPage.journal_id==journal.id)).all()
    board=[page for page in pages if is_board_page(page.slug,page.title)]
    if not board:
        page=EditorJournalPage(journal_id=journal.id,title="Editor Board",slug="editor-board",source_type="editor",menu_group="",position=max((p.position for p in pages),default=-1)+1,content_html=board_html(journal.journal_info),is_active=True)
        db.add(page)
    else:
        for page in board:
            page.title="Editor Board";page.content_html=board_html(journal.journal_info);page.is_active=True
