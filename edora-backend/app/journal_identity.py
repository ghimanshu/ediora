"""Journal-owned identity overrides shared template header defaults."""
from copy import deepcopy

def journal_identity(journal):
    header=next((section for section in (journal.template_layout or {}).get("sections",[]) if section.get("type")=="header"),{})
    info=dict(journal.journal_info or {})
    info["journal_name"]=journal.name
    if info.get("description") is None: info["description"]=header.get("content","")
    return info

def journal_layout(journal):
    layout=deepcopy(journal.template_layout)
    info=journal_identity(journal)
    if info.get("show_author_matrix") is not None:
        layout["show_author_matrix"] = info["show_author_matrix"]
    for section in layout.get("sections",[]):
        if section.get("type")=="header":
            section["title"]=journal.name
            section["content"]=info["description"]
    return layout
