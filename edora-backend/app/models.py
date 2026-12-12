from datetime import date, datetime, timezone
import secrets
import string
from sqlalchemy import String, Date, DateTime, Boolean, ForeignKey, Text, JSON, UniqueConstraint, CheckConstraint, ForeignKeyConstraint, LargeBinary
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column
from app.database import Base

def now():
    return datetime.now(timezone.utc)

def new_editor_code():
    return "".join(secrets.choice(string.ascii_lowercase + string.digits) for _ in range(8))

class RegistrationCaptcha(Base):
    __tablename__ = "registration_captchas"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    answer_hash: Mapped[str] = mapped_column(String(64))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)

class Editor(Base):
    __tablename__ = "editors"
    id: Mapped[int] = mapped_column(primary_key=True)
    public_code: Mapped[str] = mapped_column(String(8), unique=True, default=new_editor_code)
    first_name: Mapped[str] = mapped_column(String(80))
    last_name: Mapped[str] = mapped_column(String(80))
    phone: Mapped[str] = mapped_column(String(25))
    gender: Mapped[str] = mapped_column(String(30))
    email: Mapped[str] = mapped_column(String(254), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(20), default="editor")
    approval_status: Mapped[str] = mapped_column(String(24), default="Approved", server_default="Approved")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class ReviewerProfile(Base):
    __tablename__ = "reviewer_profiles"
    reviewer_id: Mapped[int] = mapped_column(ForeignKey("editors.id", ondelete="CASCADE"), primary_key=True)
    expertise: Mapped[list] = mapped_column(JSON, default=list)

class ReviewerAssignment(Base):
    __tablename__ = "reviewer_assignments"
    __table_args__ = (UniqueConstraint("article_id", "reviewer_id", name="uq_reviewer_article"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    article_id: Mapped[int] = mapped_column(ForeignKey("journal_articles.id", ondelete="CASCADE"), index=True)
    reviewer_id: Mapped[int] = mapped_column(ForeignKey("editors.id", ondelete="CASCADE"), index=True)
    comments: Mapped[str] = mapped_column(Text, default="", server_default="")
    due_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    review_source: Mapped[str] = mapped_column(String(20), default="", server_default="")
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)

class EditorAccountSettings(Base):
    __tablename__ = "editor_account_settings"
    editor_id: Mapped[int] = mapped_column(ForeignKey("editors.id", ondelete="CASCADE"), primary_key=True)
    bank_ciphertext: Mapped[str | None] = mapped_column(Text, nullable=True)
    apc_amount: Mapped[str] = mapped_column(String(20), default="0.00", server_default="0.00")
    apc_currency: Mapped[str] = mapped_column(String(3), default="INR", server_default="INR")
    apc_configured: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")

class Verification(Base):
    __tablename__ = "verifications"
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    editor_id: Mapped[int] = mapped_column(ForeignKey("editors.id", ondelete="CASCADE"), index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

class Session(Base):
    __tablename__ = "sessions"
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    editor_id: Mapped[int] = mapped_column(ForeignKey("editors.id", ondelete="CASCADE"), index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

class Contact(Base):
    __tablename__ = "contacts"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    email: Mapped[str] = mapped_column(String(254))
    message: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class WebsiteTemplate(Base):
    __tablename__ = "website_templates"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True)
    description: Mapped[str] = mapped_column(String(500), default="")
    layout: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now, onupdate=now)

class WebsiteTemplateSelection(Base):
    __tablename__ = "website_template_selections"
    editor_id: Mapped[int] = mapped_column(ForeignKey("editors.id", ondelete="CASCADE"), primary_key=True)
    template_id: Mapped[int] = mapped_column(ForeignKey("website_templates.id"), index=True)


class WebPage(Base):
    __tablename__ = "web_pages"
    menu_group: Mapped[str] = mapped_column(String(40), default="", server_default="")
    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(150))
    slug: Mapped[str] = mapped_column(String(150), unique=True)
    content_html: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now, onupdate=now)


class EditorJournal(Base):
    __tablename__ = "editor_journals"
    __table_args__ = (
        UniqueConstraint("editor_id", "slug", name="uq_editor_journal_slug"),
        CheckConstraint("status IN ('Draft', 'Published', 'NotPublished')", name="ck_journal_status"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    editor_id: Mapped[int] = mapped_column(ForeignKey("editors.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(150))
    slug: Mapped[str] = mapped_column(String(150))
    status: Mapped[str] = mapped_column(String(20), default="Draft", server_default="Draft")
    menu_order: Mapped[list] = mapped_column(JSON, default=list, server_default="[]")
    logo_data_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    editorial_locked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True),nullable=True)
    journal_info: Mapped[dict] = mapped_column(JSON, default=dict, server_default="{}")
    template_name: Mapped[str] = mapped_column(String(100))
    template_description: Mapped[str] = mapped_column(String(500))
    template_layout: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now, onupdate=now)

class EditorJournalPage(Base):
    __tablename__ = "editor_journal_pages"
    __table_args__ = (UniqueConstraint("journal_id", "slug", name="uq_journal_page_slug"),)
    source_type: Mapped[str] = mapped_column(String(10), default="editor", server_default="editor")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")
    menu_group: Mapped[str] = mapped_column(String(40), default="", server_default="")
    id: Mapped[int] = mapped_column(primary_key=True)
    journal_id: Mapped[int] = mapped_column(ForeignKey("editor_journals.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(150))
    slug: Mapped[str] = mapped_column(String(150))
    content_html: Mapped[str] = mapped_column(Text)
    position: Mapped[int] = mapped_column()
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now, onupdate=now)


class JournalVolume(Base):
    __tablename__="journal_volumes"
    __table_args__=(UniqueConstraint("id","journal_id",name="uq_volume_journal"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    journal_id: Mapped[int] = mapped_column(ForeignKey("editor_journals.id",ondelete="CASCADE"),index=True)
    title: Mapped[str] = mapped_column(String(200))
    volume: Mapped[str] = mapped_column(String(40))
    is_published: Mapped[bool] = mapped_column(Boolean,default=False,server_default="false")
    is_archived: Mapped[bool] = mapped_column(Boolean,default=False,server_default="false")
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True),nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True),default=now)

class JournalIssue(Base):
    period_start:Mapped[date|None]=mapped_column(Date,nullable=True)
    period_end:Mapped[date|None]=mapped_column(Date,nullable=True)
    source_frequency:Mapped[str|None]=mapped_column(String(20),nullable=True)

    __tablename__ = "journal_issues"
    __table_args__ = (UniqueConstraint("id", "journal_id", name="uq_issue_journal"), UniqueConstraint("volume_id","period_start","source_frequency",name="uq_automatic_issue_period"), ForeignKeyConstraint(["volume_id","journal_id"],["journal_volumes.id","journal_volumes.journal_id"],name="fk_issue_volume_journal"))
    volume_id: Mapped[int] = mapped_column(index=True)
    id: Mapped[int] = mapped_column(primary_key=True)
    journal_id: Mapped[int] = mapped_column(ForeignKey("editor_journals.id", ondelete="CASCADE"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    title: Mapped[str] = mapped_column(String(200))
    volume: Mapped[str] = mapped_column(String(40), default="")
    number: Mapped[str] = mapped_column(String(40), default="")
    is_archived: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    is_published: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

class JournalArticle(Base):
    author_account_id: Mapped[int | None] = mapped_column(ForeignKey("editors.id", ondelete="SET NULL"), nullable=True, index=True)
    author_details: Mapped[list] = mapped_column(JSON,default=list,server_default="[]")
    article_number: Mapped[str] = mapped_column(String(100),default="",server_default="")
    word_content: Mapped[bytes | None] = mapped_column(LargeBinary,nullable=True,deferred=True)
    reviewer_manuscript: Mapped[bytes | None] = mapped_column(LargeBinary,nullable=True,deferred=True)
    reviewer_manuscript_type: Mapped[str] = mapped_column(String(10),default="",server_default="")
    workflow_status: Mapped[str] = mapped_column(String(30),default="Legacy",server_default="Legacy")
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True),nullable=True)
    acceptance_letter: Mapped[bytes | None] = mapped_column(LargeBinary,nullable=True,deferred=True)
    apc_amount: Mapped[str | None] = mapped_column(String(20),nullable=True)
    apc_currency: Mapped[str | None] = mapped_column(String(3),nullable=True)
    payment_instructions: Mapped[str] = mapped_column(Text,default="",server_default="")
    payment_token_hash: Mapped[str | None] = mapped_column(String(64),nullable=True,unique=True)
    payment_token_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True),nullable=True)
    payment_reference: Mapped[str] = mapped_column(String(150),default="",server_default="")
    payment_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True),nullable=True)
    workflow_history: Mapped[list] = mapped_column(JSON,default=list,server_default="[]")

    article_version: Mapped[int] = mapped_column(default=1, server_default="1")
    source_article_id: Mapped[int | None] = mapped_column(nullable=True,unique=True)
    doi_metadata: Mapped[dict] = mapped_column(JSON, default=dict, server_default="{}")
    doi: Mapped[str | None] = mapped_column(String(255), nullable=True, unique=True)
    doi_record_url: Mapped[str] = mapped_column(String(500), default="", server_default="")
    __tablename__ = "journal_articles"
    __table_args__ = (
        ForeignKeyConstraint(["issue_id", "journal_id"], ["journal_issues.id", "journal_issues.journal_id"], name="fk_article_volume_journal"),
        CheckConstraint("pdf_size >= 0 AND pdf_size <= 10485760", name="ck_article_pdf_size"),
    )
    status: Mapped[str] = mapped_column(String(20), default=lambda context: "Published" if context.get_current_parameters().get("is_published") else "UnPublished", server_default="UnPublished")
    submitter_name: Mapped[str] = mapped_column(String(150), default="", server_default="")
    submitter_email: Mapped[str] = mapped_column(String(254), default="", server_default="")
    notification_sent: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    source_submission_id: Mapped[int | None] = mapped_column(nullable=True, unique=True)
    id: Mapped[int] = mapped_column(primary_key=True)
    journal_id: Mapped[int] = mapped_column(ForeignKey("editor_journals.id", ondelete="CASCADE"), index=True)
    issue_id: Mapped[int | None] = mapped_column(nullable=True, index=True)
    pdf_content: Mapped[bytes | None] = mapped_column(LargeBinary, nullable=True, deferred=True)
    pdf_filename: Mapped[str | None] = mapped_column(String(255), nullable=True)
    pdf_size: Mapped[int] = mapped_column(default=0, server_default="0")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now, onupdate=now)
    title: Mapped[str] = mapped_column(String(300))
    authors: Mapped[list] = mapped_column(JSON, default=list)
    how_to_cite: Mapped[str] = mapped_column(Text, default="", server_default="")
    abstract: Mapped[str] = mapped_column(Text, default="")
    article_url: Mapped[str] = mapped_column(String(2048), default="")
    position: Mapped[int] = mapped_column(default=0)
    is_published: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")

class SubmissionCaptcha(Base):
    __tablename__ = "submission_captchas"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    journal_id: Mapped[int] = mapped_column(ForeignKey("editor_journals.id", ondelete="CASCADE"), index=True)
    answer_hash: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

class ManuscriptSubmission(Base):
    __tablename__ = "manuscript_submissions"
    id: Mapped[int] = mapped_column(primary_key=True)
    journal_id: Mapped[int] = mapped_column(ForeignKey("editor_journals.id", ondelete="CASCADE"), index=True)
    full_name: Mapped[str] = mapped_column(String(150))
    email: Mapped[str] = mapped_column(String(254))
    title: Mapped[str] = mapped_column(String(300))
    authors: Mapped[str] = mapped_column(String(2000))
    abstract: Mapped[str] = mapped_column(Text)
    pdf_content: Mapped[bytes] = mapped_column(LargeBinary, deferred=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    notification_sent: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")


class JournalDeployment(Base):
    __tablename__ = "journal_deployments"
    __table_args__ = (UniqueConstraint("journal_id", "version", name="uq_journal_deployment_version"), CheckConstraint("status IN ('Requested', 'Deployed')", name="ck_deployment_status"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    journal_id: Mapped[int] = mapped_column(ForeignKey("editor_journals.id", ondelete="CASCADE"), index=True)
    version: Mapped[int] = mapped_column()
    page_count: Mapped[int] = mapped_column()
    snapshot: Mapped[dict] = mapped_column(JSON)
    website_zip: Mapped[bytes] = mapped_column(LargeBinary, deferred=True)
    requested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    status: Mapped[str] = mapped_column(String(20), default="Requested", server_default="Requested")
    deployed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    deployed_by: Mapped[int | None] = mapped_column(ForeignKey("editors.id", ondelete="SET NULL"), nullable=True)
    live_url: Mapped[str] = mapped_column(String(1000), default="", server_default="")


class Notification(Base):
    __tablename__ = "notifications"
    id: Mapped[int] = mapped_column(primary_key=True)
    editor_id: Mapped[int] = mapped_column(ForeignKey("editors.id", ondelete="CASCADE"), index=True)
    subject: Mapped[str] = mapped_column(String(300))
    body: Mapped[str] = mapped_column(Text)
    link: Mapped[str] = mapped_column(String(500), default="")
    is_read: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class ArticleDoiRequest(Base):
    __tablename__ = "article_doi_requests"
    __table_args__ = (UniqueConstraint("article_id", "article_version", "environment", name="uq_article_doi_primary_version"), UniqueConstraint("article_id", "article_version", "provider", "environment", name="uq_article_doi_provider_version"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    article_id: Mapped[int] = mapped_column(ForeignKey("journal_articles.id"), index=True)
    requested_by: Mapped[int] = mapped_column(ForeignKey("editors.id"))
    environment: Mapped[str] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(30), default="REQUESTED")
    metadata_snapshot: Mapped[dict] = mapped_column(JSON().with_variant(JSONB,"postgresql"))
    pdf_snapshot: Mapped[bytes] = mapped_column(LargeBinary, deferred=True)
    pdf_sha256: Mapped[str] = mapped_column(String(64))
    operation: Mapped[str] = mapped_column(String(30), default="registration", server_default="registration")
    correction_payload: Mapped[dict] = mapped_column(JSON().with_variant(JSONB,"postgresql"), default=dict, server_default="{}")
    parent_request_id: Mapped[int | None] = mapped_column(nullable=True)
    provider: Mapped[str] = mapped_column(String(30), default="zenodo", server_default="zenodo")
    registration_agency: Mapped[str] = mapped_column(String(30), default="datacite", server_default="datacite")
    article_version: Mapped[int] = mapped_column(default=1, server_default="1")
    source_fingerprint: Mapped[str] = mapped_column(String(64), default="", server_default="")
    reserved_doi: Mapped[str] = mapped_column(String(255), default="", server_default="")
    doi_url: Mapped[str] = mapped_column(String(500), default="", server_default="")
    record_id: Mapped[int | None] = mapped_column(nullable=True)
    prepared_pdf: Mapped[bytes | None] = mapped_column(LargeBinary, deferred=True, nullable=True)
    prepared_sha256: Mapped[str] = mapped_column(String(64), default="", server_default="")
    pdf_filename: Mapped[str] = mapped_column(String(200), default="article.pdf", server_default="article.pdf")
    file_details: Mapped[dict] = mapped_column(JSON().with_variant(JSONB,"postgresql"), default=dict, server_default="{}")
    provider_response: Mapped[dict] = mapped_column(JSON().with_variant(JSONB,"postgresql"), default=dict, server_default="{}")
    prepared_by: Mapped[int | None] = mapped_column(ForeignKey("editors.id"), nullable=True)
    publish_approved_by: Mapped[int | None] = mapped_column(ForeignKey("editors.id"), nullable=True)
    prepared_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    doi_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    verification_method: Mapped[str] = mapped_column(String(30), default="", server_default="")
    checkpoint: Mapped[str] = mapped_column(String(30), default="REQUESTED", server_default="REQUESTED")
    failures: Mapped[int] = mapped_column(default=0, server_default="0")
    manual_check: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    tracking_key: Mapped[str] = mapped_column(String(64), unique=True)
    deposition_id: Mapped[int | None] = mapped_column(nullable=True)
    bucket_url: Mapped[str] = mapped_column(String(500), default="")
    doi: Mapped[str] = mapped_column(String(255), default="")
    record_url: Mapped[str] = mapped_column(String(500), default="")
    last_http_status: Mapped[int | None] = mapped_column(nullable=True)
    error_code: Mapped[str] = mapped_column(String(80), default="")
    error_message: Mapped[str] = mapped_column(String(1000), default="")
    attempts: Mapped[int] = mapped_column(default=0)
    next_check_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    lease_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    lease_token: Mapped[str] = mapped_column(String(64), default="")
    history: Mapped[list] = mapped_column(JSON().with_variant(JSONB,"postgresql"), default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now, onupdate=now)


class DoiEmailOutbox(Base):
    __tablename__="doi_email_outbox"
    id: Mapped[int] = mapped_column(primary_key=True)
    recipient: Mapped[str] = mapped_column(String(254))
    subject: Mapped[str] = mapped_column(String(300))
    body: Mapped[str] = mapped_column(Text)
    template_name: Mapped[str] = mapped_column(String(80),default="",server_default="")
    template_context: Mapped[dict] = mapped_column(JSON,default=dict,server_default="{}")
    attempts: Mapped[int] = mapped_column(default=0)
    next_attempt_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class DoiActivity(Base):
    __tablename__="doi_activities"
    id: Mapped[int] = mapped_column(primary_key=True)
    request_id: Mapped[int] = mapped_column(ForeignKey("article_doi_requests.id"),index=True)
    article_id: Mapped[int] = mapped_column(ForeignKey("journal_articles.id"),index=True)
    actor_id: Mapped[int | None] = mapped_column(nullable=True)
    operation: Mapped[str] = mapped_column(String(80))
    correlation_id: Mapped[str] = mapped_column(String(64),default="")
    details: Mapped[dict] = mapped_column(JSON().with_variant(JSONB,"postgresql"),default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True),default=now)


class JournalAnnouncement(Base):
    __tablename__="journal_announcements"
    __table_args__=(CheckConstraint("end_date >= start_date",name="ck_announcement_dates"),)
    id:Mapped[int]=mapped_column(primary_key=True)
    journal_id:Mapped[int]=mapped_column(ForeignKey("editor_journals.id",ondelete="CASCADE"),index=True)
    created_by:Mapped[int|None]=mapped_column(ForeignKey("editors.id",ondelete="SET NULL"),nullable=True)
    title:Mapped[str]=mapped_column(String(200))
    start_date:Mapped[date]=mapped_column(Date)
    end_date:Mapped[date]=mapped_column(Date)
    content_html:Mapped[str]=mapped_column(Text)
    created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=now)
    updated_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=now)


class ArticleWorkflowEmail(Base):
    __tablename__ = "article_workflow_emails"
    __table_args__ = (UniqueConstraint("article_id","event_key","recipient",name="uq_article_workflow_email"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    article_id: Mapped[int] = mapped_column(ForeignKey("journal_articles.id",ondelete="CASCADE"),index=True)
    event_key: Mapped[str] = mapped_column(String(80))
    recipient: Mapped[str] = mapped_column(String(254))
    template: Mapped[str] = mapped_column(String(50))
    context: Mapped[dict] = mapped_column(JSON)
    status: Mapped[str] = mapped_column(String(20),default="Pending",server_default="Pending")
    attempts: Mapped[int] = mapped_column(default=0,server_default="0")
    next_attempt_at: Mapped[datetime] = mapped_column(DateTime(timezone=True),default=now)
    lease_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True),nullable=True)
    last_error: Mapped[str] = mapped_column(String(200),default="",server_default="")


class EmailTemplate(Base):
    __tablename__ = "email_templates"
    name: Mapped[str] = mapped_column(String(80), primary_key=True)
    subject: Mapped[str] = mapped_column(Text)
    text: Mapped[str] = mapped_column(Text)
    html: Mapped[str] = mapped_column(Text)
    placeholders: Mapped[list] = mapped_column(JSON)

class JournalEmailTemplate(Base):
    __tablename__ = "journal_email_templates"
    journal_id: Mapped[int] = mapped_column(ForeignKey("editor_journals.id", ondelete="CASCADE"), primary_key=True)
    name: Mapped[str] = mapped_column(ForeignKey("email_templates.name", ondelete="RESTRICT"), primary_key=True)
    subject: Mapped[str] = mapped_column(Text)
    text: Mapped[str] = mapped_column(Text)
    html: Mapped[str] = mapped_column(Text)

class EmailTemplateLayout(Base):
    __tablename__ = "email_template_layout"
    id: Mapped[int] = mapped_column(primary_key=True)
    html: Mapped[str] = mapped_column(Text)


class JournalEmailOutbox(Base):
    __tablename__ = "journal_email_outbox"
    id: Mapped[int] = mapped_column(primary_key=True)
    journal_id: Mapped[int] = mapped_column(ForeignKey("editor_journals.id", ondelete="CASCADE"), index=True)
    recipient: Mapped[str] = mapped_column(String(254))
    template: Mapped[str] = mapped_column(String(80))
    context: Mapped[dict] = mapped_column(JSON)
    status: Mapped[str] = mapped_column(String(20), default="Pending", server_default="Pending")
    attempts: Mapped[int] = mapped_column(default=0, server_default="0")
    next_attempt_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    lease_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_error: Mapped[str] = mapped_column(String(200), default="", server_default="")


class EditorApprovalEvent(Base):
    __tablename__ = "editor_approval_events"
    id: Mapped[int] = mapped_column(primary_key=True)
    editor_id: Mapped[int] = mapped_column(ForeignKey("editors.id", ondelete="CASCADE"), index=True)
    admin_id: Mapped[int | None] = mapped_column(ForeignKey("editors.id", ondelete="SET NULL"), nullable=True)
    action: Mapped[str] = mapped_column(String(24))
    message: Mapped[str] = mapped_column(Text, default="", server_default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)

class AccountEmailOutbox(Base):
    __tablename__ = "account_email_outbox"
    id: Mapped[int] = mapped_column(primary_key=True)
    editor_id: Mapped[int] = mapped_column(ForeignKey("editors.id", ondelete="CASCADE"), index=True)
    recipient: Mapped[str] = mapped_column(String(254))
    template: Mapped[str] = mapped_column(String(80))
    context: Mapped[dict] = mapped_column(JSON)
    status: Mapped[str] = mapped_column(String(20), default="Pending", server_default="Pending")
    attempts: Mapped[int] = mapped_column(default=0, server_default="0")
    next_attempt_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    lease_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_error: Mapped[str] = mapped_column(String(200), default="", server_default="")


class JournalAccount(Base):
    __tablename__ = "journal_accounts"
    user_id: Mapped[int] = mapped_column(ForeignKey("editors.id", ondelete="CASCADE"), primary_key=True)
    journal_id: Mapped[int] = mapped_column(ForeignKey("editor_journals.id", ondelete="CASCADE"), index=True)
    institution: Mapped[str] = mapped_column(String(250), default="", server_default="")
    country: Mapped[str] = mapped_column(String(100), default="", server_default="")
    state: Mapped[str] = mapped_column(String(100), default="", server_default="")

class JournalAccountSession(Base):
    __tablename__ = "journal_account_sessions"
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("editors.id", ondelete="CASCADE"), index=True)
    journal_id: Mapped[int] = mapped_column(ForeignKey("editor_journals.id", ondelete="CASCADE"))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

class JournalPasswordReset(Base):
    __tablename__ = "journal_password_resets"
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("editors.id", ondelete="CASCADE"), index=True)
    journal_id: Mapped[int] = mapped_column(ForeignKey("editor_journals.id", ondelete="CASCADE"))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

class PdfTemplate(Base):
    __tablename__ = 'pdf_templates'
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True)
    description: Mapped[str] = mapped_column(String(500), default='')
    html: Mapped[str] = mapped_column(Text)
