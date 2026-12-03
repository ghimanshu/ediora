"""Credential-free, append-only article DOI activity records."""
import hashlib
import re
from app.config import settings
from app.models import DoiActivity

def sanitize(value,depth=0):
    if depth>12: return "[depth limit]"
    if isinstance(value,dict):
        return {str(k):sanitize(v,depth+1) for k,v in list(value.items())[:200] if not any(s in str(k).casefold() for s in ["token","authorization","secret","password","cookie","lease"])}
    if isinstance(value,(list,tuple)): return [sanitize(v,depth+1) for v in value[:200]]
    if isinstance(value,bytes): return {"bytes":len(value),"sha256":hashlib.sha256(value).hexdigest(),"content":"[binary omitted]"}
    if isinstance(value,str):
        token=settings.zenodo_token.get_secret_value()
        if token: value=value.replace(token,"[redacted]")
        value=re.sub(r"(?i)bearer\s+[a-z0-9._~+/-]+=*","Bearer [redacted]",value)
        value=re.sub(r"https?://[^\s\"]*[?][^\s\"]*","[query URL removed]",value)
        return value[:12000]+("[truncated]" if len(value)>12000 else "")
    return value

def record(db,row,operation,details=None,actor_id=None,correlation_id=""):
    db.add(DoiActivity(request_id=row.id,article_id=row.article_id,actor_id=actor_id,operation=operation,
        correlation_id=correlation_id,details=sanitize({"environment":row.environment,"stage":row.status,"attempt":row.attempts,**(details or {})})))
