from typing import Literal
from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    article_mail_poll_seconds: int = Field(default=10,ge=1,le=300)
    bank_encryption_keys: SecretStr = SecretStr("")
    zenodo_user_agent: str = "JournalSetuDOI/2.0"
    zenodo_verify_resolver: bool = False
    zenodo_max_backoff_seconds: int = Field(default=3600,ge=60,le=86400)
    zenodo_token: SecretStr = SecretStr("")
    zenodo_environment: Literal["production", "sandbox"] = "production"
    zenodo_poll_interval_seconds: int = Field(default=120,ge=15,le=86400)
    zenodo_worker_tick_seconds: int = Field(default=5,ge=1,le=60)
    zenodo_http_timeout_seconds: int = Field(default=45,ge=5,le=120)
    zenodo_max_retries: int = Field(default=8,ge=1,le=50)

    internal_api_key: str = ""
    super_admin_email: str = ""
    super_admin_password: str = ""
    database_url: str = "postgresql+psycopg://edora:edora@localhost:5432/edora"
    platform_website_url: str = "https://journalsetu.com"
    frontend_url: str = "http://localhost:3000"
    smtp_host: str = "localhost"
    smtp_port: int = 1025
    smtp_username: str = ""
    smtp_password: SecretStr = SecretStr("")
    smtp_starttls: bool = False
    smtp_ssl: bool = False
    email_from: str = "noreply@journalsetu.local"
    contact_to: str = "support@journalsetu.local"
    session_hours: int = 24
    verification_minutes: int = 60
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

settings = Settings()
