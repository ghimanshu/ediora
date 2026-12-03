from datetime import date
import re
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, StrictBool, field_validator

class DoiCreator(BaseModel):
    name: str = Field(min_length=1,max_length=200)
    affiliation: str = Field(default="",max_length=250)
    orcid: str = Field(default="",max_length=19)
    model_config=ConfigDict(extra="forbid",str_strip_whitespace=True)
    @field_validator("orcid")
    @classmethod
    def valid_orcid(cls,value):
        if not value: return value
        if not re.fullmatch(r"\d{4}-\d{4}-\d{4}-\d{3}[\dX]",value): raise ValueError("Enter a valid ORCID, or leave it empty")
        total=0
        for char in value.replace("-","")[:-1]: total=(total+int(char))*2
        check=(12-total%11)%11
        if value[-1] != ("X" if check==10 else str(check)): raise ValueError("ORCID checksum is invalid")
        return value

class DoiMetadata(BaseModel):
    publication_date: date | None = None
    license: str = Field(default="",max_length=80,pattern=r"^[a-zA-Z0-9._-]*$")
    creators: list[DoiCreator] = Field(default_factory=list,max_length=50)
    keywords: list[str] = Field(default_factory=list,max_length=30)
    journal_pages: str = Field(default="",max_length=100)
    rights_confirmed: StrictBool = False
    model_config=ConfigDict(extra="forbid",str_strip_whitespace=True)
    @field_validator("keywords")
    @classmethod
    def valid_keywords(cls,values):
        if any(not value.strip() or len(value)>100 for value in values): raise ValueError("Keywords must have 1-100 characters")
        return [value.strip() for value in values]

class InitiateDoi(BaseModel):
    confirm_publish: StrictBool
    model_config=ConfigDict(extra="forbid")
class ReconcileDoi(BaseModel):
    deposition_id: int = Field(gt=0,strict=True)
    model_config=ConfigDict(extra="forbid")

class PublishDoi(BaseModel):
    confirm_publish: StrictBool
    prepared_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    source_fingerprint: str = Field(pattern=r"^[a-f0-9]{64}$")
    model_config=ConfigDict(extra="forbid")

class CorrectDoi(BaseModel):
    confirm_publish: StrictBool
    title: str = Field(min_length=1,max_length=300)
    abstract: str = Field(min_length=1,max_length=10000)
    metadata: DoiMetadata
    reason: str = Field(min_length=10,max_length=1000)
    model_config=ConfigDict(extra="forbid",str_strip_whitespace=True)
