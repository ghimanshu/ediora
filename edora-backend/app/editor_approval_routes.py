from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field, ConfigDict, model_validator
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import Editor, EditorApprovalEvent, AccountEmailOutbox
from app.routes import current_admin, verification_email
from app.config import settings

router=APIRouter(prefix="/api/v1/admin/editor-approvals")

class Decision(BaseModel):
    action: Literal["approve","reject","clarify"]
    message: str = Field(default="",max_length=3000)
    model_config=ConfigDict(extra="forbid",str_strip_whitespace=True)
    @model_validator(mode="after")
    def check_message(self):
        if self.action in {"reject","clarify"} and len(self.message)<5: raise ValueError("Enter at least 5 characters for the reason or question")
        return self

@router.get("")
def requests(status:str=Query("",max_length=24),offset:int=Query(0,ge=0),limit:int=Query(30,ge=1,le=100),admin:Editor=Depends(current_admin),db:Session=Depends(get_db)):
    filters=[Editor.role=="editor",Editor.approval_status!="Approved"]
    if status:
        if status not in {"Pending","Clarification","Rejected"}: raise HTTPException(422,"Invalid approval status")
        filters.append(Editor.approval_status==status)
    users=db.scalars(select(Editor).where(*filters).order_by(Editor.created_at.desc(),Editor.id.desc()).offset(offset).limit(limit)).all()
    return {"items":[{"id":u.id,"name":f"{u.first_name} {u.last_name}","email":u.email,"phone":u.phone,"status":u.approval_status,"created_at":u.created_at,"events":[{"action":e.action,"message":e.message,"created_at":e.created_at} for e in db.scalars(select(EditorApprovalEvent).where(EditorApprovalEvent.editor_id==u.id).order_by(EditorApprovalEvent.id.desc()))]} for u in users],"total":db.scalar(select(func.count()).select_from(Editor).where(*filters))}

@router.post("/{editor_id}/decision")
def decide(editor_id:int,data:Decision,admin:Editor=Depends(current_admin),db:Session=Depends(get_db)):
    editor=db.scalar(select(Editor).where(Editor.id==editor_id,Editor.role=="editor").with_for_update())
    if not editor: raise HTTPException(404,"Editor request not found")
    if editor.approval_status not in {"Pending","Clarification"}: raise HTTPException(409,"This registration has already been decided")
    if data.action=="approve" and not editor.is_active: raise HTTPException(409,"Activate the account before approving it")
    editor.approval_status={"approve":"Approved","reject":"Rejected","clarify":"Clarification"}[data.action]
    db.add(EditorApprovalEvent(editor_id=editor.id,admin_id=admin.id,action=data.action,message=data.message))
    if data.action!="approve":
        db.add(AccountEmailOutbox(editor_id=editor.id,recipient=editor.email,template="editor_registration_rejected" if data.action=="reject" else "editor_registration_clarification",context={"editor_name":f"{editor.first_name} {editor.last_name}","message":data.message,"admin_contact":settings.contact_to}))
    db.commit()
    if data.action=="approve":
        editor=db.scalar(select(Editor).where(Editor.id==editor_id).with_for_update())
        delivered=verification_email(db,editor)
        return {"message":"Registration approved and verification email sent." if delivered else "Registration approved, but verification email could not be sent. The editor can request a new verification email after mail delivery is restored."}
    return {"message":"Rejection email queued." if data.action=="reject" else "Clarification email queued; the request remains undecided."}
