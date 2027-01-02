"""Application settings loaded from environment variables and .env files."""

import json
from functools import lru_cache
from typing import Annotated, Literal

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    """Centralized, environment-driven application configuration."""

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=True,
    )

    # Application
    APP_NAME: str = "Chief of Staff AI"
    APP_VERSION: str = "0.1.0"
    ENV: Literal["dev", "test", "staging", "prod"] = "dev"
    LOG_LEVEL: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"

    # API & Security
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    CORS_ORIGINS: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: ["http://localhost:3000", "http://127.0.0.1:3000"]
    )
    RATE_LIMIT_ENABLED: bool = True
    RATE_LIMIT_REQUESTS: int = Field(default=120, ge=1)
    RATE_LIMIT_WINDOW_SECONDS: int = Field(default=60, ge=1)

    # Infrastructure
    DATABASE_URL: str = "postgresql+psycopg://cos:cos@localhost:5432/cos"
    REDIS_URL: str = "redis://localhost:6379/0"

    # Auth & Cryptographic Secrets
    JWT_SECRET: str = "change-me"
    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(default=30, ge=1)
    JWT_REFRESH_TOKEN_EXPIRE_DAYS: int = Field(default=30, ge=1)
    RADAR_HMAC_SECRET: str = ""
    PASSPORT_SIGNING_KEY: str = ""

    # LLM Configuration (provider-agnostic; models configured via env)
    LLM_PROVIDER: Literal["mock", "gemini", "anthropic", "openai"] = "mock"
    LLM_TIMEOUT_SECONDS: float = Field(default=30.0, gt=0.0)
    ANTHROPIC_API_KEY: str = ""
    OPENAI_API_KEY: str = ""
    GEMINI_API_KEY: str = ""
    GEMINI_BASE_URL: str = "https://generativelanguage.googleapis.com/v1beta"
    LLM_MODEL_MAIN: str = ""
    LLM_MODEL_FAST: str = ""
    LLM_MODEL_JUDGE: str = ""

    # Embeddings
    EMBEDDING_PROVIDER: Literal["local", "mock", "hosted"] = "local"
    EMBEDDING_MODEL: str = "intfloat/multilingual-e5-base"
    EMBEDDING_DIMENSION: int = Field(default=768, ge=1)

    # Regional & Language Defaults
    DEFAULT_COUNTRY: str = "LK"
    DEFAULT_CURRENCY: str = "LKR"
    DEFAULT_TIMEZONE: str = "Asia/Colombo"
    DEFAULT_LOCALE: str = "en-LK"
    SUPPORTED_LANGUAGES: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: ["en", "si", "ta"]
    )
    QUIET_HOURS_START: str = "22:00"
    QUIET_HOURS_END: str = "07:00"
    REMINDER_SCAN_INTERVAL_SECONDS: int = Field(default=300, ge=10)

    # Speech-to-Text
    STT_PROVIDER: str = ""

    # External Integrations
    GOOGLE_CLIENT_ID: str = ""
    GOOGLE_CLIENT_SECRET: str = ""
    GOOGLE_REDIRECT_URI: str = "http://localhost:8000/api/v1/auth/google/callback"
    GOOGLE_OAUTH_SCOPES: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: ["openid", "email", "profile"]
    )
    GOOGLE_TOKEN_URL: str = "https://oauth2.googleapis.com/token"
    GOOGLE_USERINFO_URL: str = "https://openidconnect.googleapis.com/v1/userinfo"
    TELEGRAM_BOT_TOKEN: str = ""
    TELEGRAM_WEBHOOK_SECRET: str = ""

    # Billing
    STRIPE_SECRET_KEY: str = ""
    STRIPE_WEBHOOK_SECRET: str = ""
    REVENUECAT_WEBHOOK_SECRET: str = ""

    # Observability
    SENTRY_DSN: str = ""
    OTEL_EXPORTER_OTLP_ENDPOINT: str = ""

    # Feature Flags & Budgets
    FEATURE_RADAR_ENABLED: bool = False
    FEATURE_LEAD_SCOUT_FULL: bool = False
    MONTHLY_LLM_BUDGET_USD_FREE: float = Field(default=0.5, ge=0.0)
    MONTHLY_LLM_BUDGET_USD_PRO: float = Field(default=4.0, ge=0.0)

    @field_validator("CORS_ORIGINS", "SUPPORTED_LANGUAGES", "GOOGLE_OAUTH_SCOPES", mode="before")
    @classmethod
    def _parse_comma_list(cls, value: object) -> object:
        if isinstance(value, str):
            stripped = value.strip()
            if not stripped:
                return []
            if stripped.startswith("["):
                return json.loads(stripped)
            return [item.strip() for item in stripped.split(",") if item.strip()]
        return value

    @model_validator(mode="after")
    def _validate_non_dev_secrets(self) -> "Settings":
        if self.ENV in {"staging", "prod"} and (
            not self.JWT_SECRET or self.JWT_SECRET == "change-me"
        ):
            raise ValueError(
                "JWT_SECRET must be set to a strong secret when ENV is staging or prod"
            )
        return self


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
