from datetime import datetime, timezone
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, StrictInt, StrictBool, EmailStr, field_validator, model_validator
from app.page_schemas import PageInput, PageOutput
from app.template_schemas import TemplateLayout

JournalStatus = Literal["Draft", "Published", "NotPublished"]

class JournalStatusUpdate(BaseModel):
    status: JournalStatus
    model_config = ConfigDict(extra="forbid")

BoardRole=Literal["Editor-in-Chief","Managing Editor","Associate Editor","Editorial Board Member"]

class EditorialBoardMember(BaseModel):
    role:BoardRole="Editorial Board Member"
    first_name:str=Field(default="",max_length=150)
    last_name:str=Field(default="",max_length=150)
    official_email:EmailStr|Literal[""]=""
    institution:str=Field(default="",max_length=250)
    country:str=Field(default="",max_length=100)
    name:str=Field(min_length=1,max_length=301)
    email:EmailStr=Field(max_length=254)
    phone:str=Field(default="",max_length=50)
    model_config=ConfigDict(extra="forbid",str_strip_whitespace=True)

    @model_validator(mode="before")
    @classmethod
    def aliases(cls,value):
        if isinstance(value,dict):
            value=dict(value)
            if value.get("first_name") or value.get("last_name"): value["name"]=(value.get("first_name","").strip()+" "+value.get("last_name","").strip()).strip()
            if value.get("official_email"): value["email"]=value["official_email"]
            elif value.get("email"): value["official_email"]=value["email"]
        return value

    @field_validator("country")
    @classmethod
    def valid_country(cls,value):
        from app.editor_board import COUNTRIES
        if not value: return value
        if value.upper() in COUNTRIES: return value.upper()
        aliases={"uk":"GB","usa":"US","united states of america":"US"}
        if value.casefold() in aliases: return aliases[value.casefold()]
        for code,name in COUNTRIES.items():
            if name.casefold()==value.casefold(): return code
        raise ValueError("Select a valid country")

class JournalInfo(BaseModel):
    show_author_matrix: bool | None = None
    journal_name: str | None = Field(default=None,min_length=1,max_length=150)
    description: str | None = Field(default=None,max_length=2000)
    journal_level:Literal["","National","International"]=""
    editorial_board:list[EditorialBoardMember]=Field(default_factory=list)
    languages:list[str]=Field(default_factory=list,max_length=30)
    access:Literal["","Open","Gold","Premium"]=""

    editor_in_chief: str = ""
    frequency: str = Field(default="", max_length=150)
    final_decision: str = Field(default="", max_length=150)
    acceptance_rate: str = Field(default="", max_length=150)
    plagiarism: str = Field(default="", max_length=150)
    language: str = Field(default="", max_length=2500)
    review_process: str = Field(default="", max_length=150)
    open_access: str = Field(default="", max_length=150)
    copyright: str = Field(default="", max_length=150)
    eissn: str = Field(default="", max_length=150)
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    @field_validator("languages")
    @classmethod
    def valid_languages(cls,values):
        cleaned=[value.strip() for value in values]
        if any(not value or len(value)>80 for value in cleaned): raise ValueError("Enter language names between 1 and 80 characters")
        if len({value.casefold() for value in cleaned})!=len(cleaned): raise ValueError("Select each language once")
        return cleaned

    @model_validator(mode="after")
    def normalize_display(self):
        if not self.languages and self.language:
            self.languages=list(dict.fromkeys(part.strip() for part in self.language.split(",") if part.strip()))
        if self.languages: self.language=", ".join(self.languages)
        aliases={"monthly":"Monthly","bi-monthly":"Bi-monthly","bimonthly":"Bi-monthly","quarterly":"Quarterly","four iss./ year":"Quarterly","four issues / year":"Quarterly","biannually":"Biannually","byannually":"Biannually","annually":"Annually"}
        self.frequency=aliases.get(self.frequency.casefold(),self.frequency)
        self.review_process={"single-blind":"Single Blind","single blind":"Single Blind","double-blind":"Double Blind","double blind":"Double Blind","peer review":"Peer Review"}.get(self.review_process.casefold(),self.review_process)
        if not self.access: self.access={"yes":"Open","open":"Open","gold":"Gold","premium":"Premium"}.get(self.open_access.casefold(),"")
        if self.access: self.open_access=self.access
        chiefs=[member.name for member in self.editorial_board if member.role=="Editor-in-Chief"]
        if chiefs: self.editor_in_chief=", ".join(chiefs)
        return self


def journal_publication_missing(info):
    try: data=JournalInfo.model_validate(info or {})
    except ValueError: return ["Valid editorial and publishing details (check board member names and email addresses)"]
    missing=[]
    if not data.journal_level: missing.append("Journal level")
    if not data.editorial_board: missing.append("Editor board (at least one member)")
    if any(not member.first_name or not member.last_name or not member.official_email or not member.institution or not member.country for member in data.editorial_board): missing.append("Every editor needs first name, last name, official email, institution and country")
    if data.journal_level=="International" and len({member.country for member in data.editorial_board if member.country})<2: missing.append("International journals need editors from at least two different countries")
    if data.frequency not in {"Monthly","Bi-monthly","Quarterly","Biannually","Annually"}: missing.append("Frequency")
    if not data.languages: missing.append("Language (at least one)")
    if data.review_process not in {"Single Blind","Double Blind","Peer Review"}: missing.append("Review process")
    if not data.access: missing.append("Access")
    if not data.copyright: missing.append("Copyright")
    return missing


def require_publishable_journal(journal,info=None):
    from fastapi import HTTPException
    missing=journal_publication_missing(journal.journal_info if info is None else info)
    if missing: raise HTTPException(422,"Complete Journal Info before publishing: "+"; ".join(missing)+".")


class PublicEditorialBoardMember(BaseModel):
    role:BoardRole
    name:str
    first_name:str=""
    last_name:str=""
    official_email:str=""
    institution:str=""
    country:str=""

class PublicJournalInfo(JournalInfo):
    editorial_board:list[PublicEditorialBoardMember]=Field(default_factory=list)

class JournalCreate(BaseModel):
    description: str | None = Field(default=None,max_length=2000)
    name: str = Field(min_length=1, max_length=150)
    template_id: int = Field(gt=0)
    page_ids: list[int] = Field(default_factory=list, max_length=100)
    new_pages: list[PageInput] = Field(default_factory=list, max_length=100)
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    @field_validator("page_ids")
    @classmethod
    def unique_pages(cls, values):
        if any(isinstance(value, int) and value <= 0 for value in values) or len(set(values)) != len(values):
            raise ValueError("Choose distinct valid pages")
        return values

    @model_validator(mode="after")
    def validate_pages(self):
        if not 1 <= len(self.page_ids) + len(self.new_pages) <= 100:
            raise ValueError("Include between 1 and 100 pages in total")
        slugs = [page.slug for page in self.new_pages]
        if len(slugs) != len(set(slugs)):
            raise ValueError("New pages must have different URL slugs")
        if sum(len(page.content_html) for page in self.new_pages) > 1000000:
            raise ValueError("Combined new page HTML must not exceed 1000000 characters")
        return self

class JournalPageOutput(PageOutput):
    source_type: Literal["admin", "editor"]
    is_active: bool

class JournalPageStatus(BaseModel):
    is_active: StrictBool
    model_config = ConfigDict(extra="forbid")

class JournalOutput(BaseModel):
    logo_data_url: str | None = None
    editorial_locked_at:datetime|None=None
    @field_validator("editorial_locked_at")
    @classmethod
    def lock_timezone(cls,value):
        return value.replace(tzinfo=timezone.utc) if value and value.tzinfo is None else value

    menu_order: list[str] = Field(default_factory=list)
    journal_info: JournalInfo = Field(default_factory=JournalInfo)
    status: JournalStatus
    editor_code: str
    slug: str
    preview_path: str
    id: int
    name: str
    template_name: str
    template_description: str
    template_layout: TemplateLayout
    pages: list[JournalPageOutput]
    created_at: datetime
    updated_at: datetime


class PublicJournalPage(BaseModel):
    menu_group: Literal["", "Ethics", "For Authors"] = ""
    title: str
    slug: str
    content_html: str

class PublicJournal(BaseModel):
    author_matrix: dict[str, int] = Field(default_factory=dict)
    logo_data_url: str | None = None
    inactive_page_slugs: list[str] = Field(default_factory=list)
    menu_order: list[str] = Field(default_factory=list)
    editor_email: str
    journal_info: PublicJournalInfo = Field(default_factory=PublicJournalInfo)
    name: str
    slug: str
    editor_code: str
    template_layout: TemplateLayout
    pages: list[PublicJournalPage]


class JournalPageOrder(BaseModel):
    page_ids: list[StrictInt | Literal["current", "archives", "submission"]] = Field(min_length=1, max_length=105)
    model_config = ConfigDict(extra="forbid")

    @field_validator("page_ids")
    @classmethod
    def unique_positive_ids(cls, values):
        if any(isinstance(value, int) and value <= 0 for value in values) or len(values) != len(set(values)):
            raise ValueError("Include each journal page exactly once")
        return values


class JournalSummary(BaseModel):
    status: JournalStatus
    id: int
    name: str
    slug: str
    template_name: str
    page_count: int
    created_at: datetime
    updated_at: datetime
