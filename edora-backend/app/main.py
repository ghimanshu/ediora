import hmac
from fastapi import Request
from fastapi.responses import JSONResponse
from app.config import settings
from fastapi import FastAPI
from app.routes import router
from app.template_routes import router as template_router

from app.page_routes import router as page_router

from app.journal_routes import router as journal_router

from app.public_journal_routes import router as public_journal_router

from app.admin_journal_routes import router as admin_journal_router

from app.journal_feed_routes import router as journal_feed_router

from app.article_volume_routes import router as article_volume_router

from app.submission_routes import router as submission_router


app = FastAPI(title="JournalSetu API", version="1.0.0")
@app.middleware("http")
async def require_internal_gateway(request: Request, call_next):
    if request.method not in {"GET", "HEAD", "OPTIONS"}:
        if not settings.internal_api_key:
            return JSONResponse({"detail": "Internal API gateway is not configured"},status_code=503)
        supplied=request.headers.get("x-internal-api-key", "")
        if not hmac.compare_digest(supplied,settings.internal_api_key):
            return JSONResponse({"detail": "Use the website internal API"},status_code=403)
    return await call_next(request)

app.include_router(router)
app.include_router(template_router)
app.include_router(page_router)
app.include_router(journal_router)
from app.account_routes import router as account_router
app.include_router(account_router)
app.include_router(public_journal_router)
app.include_router(admin_journal_router)
app.include_router(journal_feed_router)
app.include_router(article_volume_router)
app.include_router(submission_router)

@app.get("/health")
def health():
    return {"status": "ok"}

from app.deployment_routes import router as deployment_router
app.include_router(deployment_router)

from app.notification_routes import router as notification_router
app.include_router(notification_router)

from app.doi_routes import router as doi_router
app.include_router(doi_router)

from app.publication_hierarchy import router as hierarchy_router
from app.admin_publication_routes import router as admin_publication_router
app.include_router(hierarchy_router)
app.include_router(admin_publication_router)

from app.announcement_routes import router as announcement_router
app.include_router(announcement_router)

from app.article_workflow import router as article_workflow_router
app.include_router(article_workflow_router)

from app.reviewer_routes import router as reviewer_router
app.include_router(reviewer_router)

from app.email_template_routes import router as email_template_router
app.include_router(email_template_router)

from app.admin_article_workflow import router as admin_article_workflow_router
app.include_router(admin_article_workflow_router)

from app.editor_approval_routes import router as editor_approval_router
app.include_router(editor_approval_router)

from app.journal_account_routes import router as journal_account_router
app.include_router(journal_account_router)

from app.pdf_templates import router as pdf_template_router
app.include_router(pdf_template_router)
