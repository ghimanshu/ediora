from typing import Literal
from pydantic import BaseModel, EmailStr, Field, ConfigDict, field_validator

class EmailInput(BaseModel):
    email: EmailStr = Field(max_length=254)
    @field_validator("email")
    @classmethod
    def normalize(cls, value):
        return value.lower()

class ProfileFields(EmailInput):
    first_name: str = Field(min_length=1, max_length=80)
    last_name: str = Field(min_length=1, max_length=80)
    phone: str = Field(pattern=r"^\+?[0-9 ()-]{7,25}$")
    gender: Literal["Male", "Female", "Other", "Prefer not to say"]
    @field_validator("first_name", "last_name")
    @classmethod
    def nonblank(cls, value):
        if not value.strip():
            raise ValueError("Name cannot be blank")
        return value.strip()

class Register(ProfileFields):
    password: str = Field(min_length=6, max_length=128)
    captcha_id: str = Field(min_length=32, max_length=64)
    captcha_answer: str = Field(min_length=1, max_length=12)
    pending_purchase: dict | None = None

    @field_validator("password")
    @classmethod
    def password_alphanumeric(cls, value):
        if not any("a" <= char.lower() <= "z" for char in value) or not any("0" <= char <= "9" for char in value):
            raise ValueError("Password must contain at least one letter and one number")
        return value

class EditorProfileInput(ProfileFields):
    model_config = ConfigDict(extra="forbid")

class Login(EmailInput):
    password: str = Field(min_length=1, max_length=128)

class TokenInput(BaseModel):
    token: str = Field(min_length=20, max_length=200)

class EditorOutput(EmailInput):
    public_code: str
    id: int
    first_name: str
    last_name: str
    phone: str
    gender: str
    role: Literal["editor", "super_admin", "reviewer", "author"]
    approval_status: str = "Approved"
    is_active: bool
    is_verified: bool
    model_config = ConfigDict(from_attributes=True)

class ContactInput(EmailInput):
    name: str = Field(min_length=1, max_length=100)
    message: str = Field(min_length=10, max_length=5000)

class AdminUserUpdate(EmailInput):
    first_name: str = Field(min_length=1, max_length=80)
    last_name: str = Field(default="", max_length=80)
    phone: str = Field(default="", pattern=r"^(?:\+?[0-9 ()-]{7,25})?$")
    gender: Literal["Male", "Female", "Other", "Prefer not to say"]
    is_active: bool
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    @field_validator("first_name")
    @classmethod
    def nonblank_name(cls, value):
        if not value.strip(): raise ValueError("Name cannot be blank")
        return value.strip()

class UserListItem(EditorOutput):
    associated_journals: list[str] = Field(default_factory=list)

class UserList(BaseModel):
    items: list[UserListItem]
    total: int
