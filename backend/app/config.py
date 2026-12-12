from pathlib import Path

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError


class DatabaseSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[1] / ".env",
        env_file_encoding="utf-8",
        hide_input_in_errors=True,
        extra="ignore",
    )

    database_url: SecretStr

    @field_validator("database_url")
    @classmethod
    def validate_database_url(cls, value: SecretStr) -> SecretStr:
        try:
            url = make_url(value.get_secret_value())
        except ArgumentError:
            raise ValueError("DATABASE_URL must be a valid PostgreSQL URL") from None

        if url.drivername != "postgresql+psycopg" or not url.database:
            raise ValueError(
                "DATABASE_URL must use postgresql+psycopg and include a database name"
            )
        return value


class Settings(DatabaseSettings):
    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]
    jwt_secret: SecretStr
    jwt_expiry_minutes: int = Field(default=60, ge=1, le=1440)
    frontend_url: str = "http://localhost:5173"

    auto_bootstrap: bool = False
    default_admin_name: str | None = None
    default_admin_email: str | None = None
    default_admin_password: SecretStr | None = None
    default_admin_staff_type: str = "PROGRAMME_ADMIN"
    secondary_admin_name: str | None = None
    secondary_admin_email: str | None = None
    secondary_admin_password: SecretStr | None = None
    secondary_admin_staff_type: str = "PROGRAMME_COORDINATOR"

    # Platform & communication configuration
    contact_email: str = "contact@rockstarz.dev"
    meeting_base_url: str = "https://meet.jit.si"
    calendar_uid_domain: str = "rockstarz.dev"

    # Email & verification
    email_verification_required: bool = False
    mail_enabled: bool = False
    smtp_host: str | None = None
    smtp_port: int = Field(default=587, ge=1, le=65535)
    smtp_username: str | None = None
    smtp_password: SecretStr | None = None
    smtp_from: str = "no-reply@rockstarz.dev"
    smtp_use_tls: bool = True

    @field_validator("jwt_secret")
    @classmethod
    def validate_jwt_secret(cls, value: SecretStr) -> SecretStr:
        secret = value.get_secret_value()
        if secret == "replace_me" or len(secret.encode()) < 32:
            raise ValueError("JWT_SECRET must contain at least 32 bytes")
        return value
