from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, StrictBool
from sqlalchemy import select, func, update
from sqlalchemy.orm import Session as DBSession
from app.database import get_db
from app.models import Notification, Editor
from app.routes import current_editor

router=APIRouter(prefix="/api/v1/notifications")

class NotificationOutput(BaseModel):
    id: int
    subject: str
    body: str
    link: str
    is_read: bool
    created_at: datetime
    model_config=ConfigDict(from_attributes=True)

class NotificationList(BaseModel):
    items: list[NotificationOutput]
    total: int
    unread_count: int

class ReadStatus(BaseModel):
    is_read: StrictBool
    model_config=ConfigDict(extra="forbid")

@router.get("",response_model=NotificationList)
def notifications(unread_only:bool=False,offset:int=Query(0,ge=0),limit:int=Query(20,ge=1,le=100),account:Editor=Depends(current_editor),db:DBSession=Depends(get_db)):
    own=Notification.editor_id==account.id
    filters=[own]
    if unread_only: filters.append(Notification.is_read.is_(False))
    return {"items":db.scalars(select(Notification).where(*filters).order_by(Notification.created_at.desc(),Notification.id.desc()).offset(offset).limit(limit)).all(),
            "total":db.scalar(select(func.count()).select_from(Notification).where(*filters)),
            "unread_count":db.scalar(select(func.count()).select_from(Notification).where(own,Notification.is_read.is_(False)))}

@router.patch("/read-all",status_code=204)
def read_all(account:Editor=Depends(current_editor),db:DBSession=Depends(get_db)):
    db.execute(update(Notification).where(Notification.editor_id==account.id,Notification.is_read.is_(False)).values(is_read=True))
    db.commit()

@router.patch("/{notification_id}",response_model=NotificationOutput)
def read_notification(notification_id:int,data:ReadStatus,account:Editor=Depends(current_editor),db:DBSession=Depends(get_db)):
    row=db.scalar(select(Notification).where(Notification.id==notification_id,Notification.editor_id==account.id))
    if not row: raise HTTPException(404,"Notification not found")
    row.is_read=data.is_read
    db.commit()
    return row
