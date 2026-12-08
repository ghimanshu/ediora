"""Calendar-based journal issues and confirmed, serialized volume activation."""
import calendar
from datetime import date,datetime,timezone
from fastapi import HTTPException
from sqlalchemy import select
from app.models import JournalVolume,JournalIssue

FREQUENCIES={"Monthly":12,"Bi-monthly":24,"Quarterly":4,"Biannually":2,"Annually":1}
def frequency(journal):
    from app.journal_schemas import JournalInfo
    value=JournalInfo.model_validate(journal.journal_info or {}).frequency
    if value not in FREQUENCIES: raise HTTPException(422,"Set a valid journal frequency in Publishing Info before using automatic issues")
    return value

def period(value,day):
    if value=="Bi-monthly":
        second_half=day.day>15
        number=(day.month-1)*2+(2 if second_half else 1)
        return number,date(day.year,day.month,16 if second_half else 1),date(day.year,day.month,calendar.monthrange(day.year,day.month)[1] if second_half else 15)
    count=FREQUENCIES[value];months=12//count;number=(day.month-1)//months+1;month=(number-1)*months+1;last=month+months-1
    return number,date(day.year,month,1),date(day.year,last,calendar.monthrange(day.year,last)[1])

def automatic_issue(db,journal,parent,publication_date):
    if not publication_date: raise HTTPException(422,"Article publication date is required to detect its issue")
    try: day=publication_date if isinstance(publication_date,date) else date.fromisoformat(str(publication_date))
    except ValueError: raise HTTPException(422,"Enter a valid article publication date")
    value=frequency(journal);number,start,end=period(value,day)
    source="Bi-monthly-v2" if value=="Bi-monthly" else value
    row=db.scalar(select(JournalIssue).where(JournalIssue.volume_id==parent.id,JournalIssue.period_start==start,JournalIssue.source_frequency==source))
    if not row:
        row=JournalIssue(journal_id=journal.id,volume_id=parent.id,title=f"Issue {number} ({day.year})",volume=parent.volume,number=str(number),period_start=start,period_end=end,source_frequency=source,is_published=True,is_archived=False,published_at=datetime.combine(start,datetime.min.time(),timezone.utc))
        db.add(row);db.flush()
    return row

def activate_volume(db,journal,row,data):
    # The caller holds the journal row lock; all volume activation paths use it.
    others=db.scalars(select(JournalVolume).where(JournalVolume.journal_id==journal.id,JournalVolume.id!=row.id,JournalVolume.is_published.is_(True),JournalVolume.is_archived.is_(False)).order_by(JournalVolume.id).with_for_update()).all()
    ids=[other.id for other in others]
    if others and (not data.confirm_archive_active or sorted(data.expected_active_volume_ids)!=ids):
        names=", ".join(other.title for other in others)
        raise HTTPException(409,f"Confirm archiving the currently active volume(s): {names}. Refresh active volumes and confirm again.")
    from app.publication_hierarchy import invalidate_preparations
    if others:
        invalidate_preparations(db,list(db.scalars(select(JournalIssue.id).where(JournalIssue.volume_id.in_(ids)))))
    for other in others: other.is_archived=True
    return ids
