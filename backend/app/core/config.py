"""Application configuration managed via Pydantic Settings."""

from functools import lru_cache
from pathlib import Path
from urllib.parse import quote_plus

from pydantic import Field, computed_field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_ENV_FILE = PROJECT_ROOT / ".env"


class Settings(BaseSettings):
    """Centralized application settings loaded from environment variables and .env."""

    model_config = SettingsConfigDict(
        env_file=str(DEFAULT_ENV_FILE),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Application
    APP_NAME: str = "ProjectPulse AI"
    APP_VERSION: str = "0.1.0"
    APP_ENV: str = "development"
    APP_DEBUG: bool = False
    ENABLE_DEV_DEMO_ACCOUNTS: bool = False
    API_V1_PREFIX: str = "/api/v1"
    LOG_LEVEL: str = "INFO"

    # Security / JWT
    SECRET_KEY: str = Field(default="dev-only-change-before-production-secret-key-2026")
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # MySQL 8.0 Database
    MYSQL_HOST: str = "127.0.0.1"
    MYSQL_PORT: int = 3306
    MYSQL_USER: str = "projectpulse"
    MYSQL_PASSWORD: str = "projectpulse_dev"
    MYSQL_DATABASE: str = "projectpulse_ai"
    DATABASE_URL: str | None = None

    # Redis & Celery
    REDIS_URL: str = "redis://127.0.0.1:6379/0"
    CELERY_BROKER_URL: str = "redis://127.0.0.1:6379/0"
    CELERY_RESULT_BACKEND: str = "redis://127.0.0.1:6379/1"

    # CORS
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Machine Learning & Risk Scoring
    MODEL_REGISTRY_DIR: str = "machine_learning/saved_models"
    DEFAULT_DELAY_TOLERANCE_DAYS: int = 0
    RISK_THRESHOLD_MEDIUM: int = 30
    RISK_THRESHOLD_HIGH: int = 60
    RISK_THRESHOLD_CRITICAL: int = 80

    @computed_field
    @property
    def sqlalchemy_database_uri(self) -> str:
        """Return explicit DATABASE_URL or build MySQL+PyMySQL URI from discrete parts."""
        if self.DATABASE_URL and self.DATABASE_URL.strip():
            return self.DATABASE_URL.strip()
        encoded_user = quote_plus(self.MYSQL_USER)
        encoded_password = quote_plus(self.MYSQL_PASSWORD)
        return (
            f"mysql+pymysql://{encoded_user}:{encoded_password}"
            f"@{self.MYSQL_HOST}:{self.MYSQL_PORT}/{self.MYSQL_DATABASE}?charset=utf8mb4"
        )

    @computed_field
    @property
    def cors_origins_list(self) -> list[str]:
        """Parse comma-separated CORS origins into a clean list."""
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

    @model_validator(mode="after")
    def validate_security_and_thresholds(self) -> "Settings":
        """Enforce safe secrets in non-dev environments and valid risk thresholds."""
        env = self.APP_ENV.lower().strip()
        if env in {"production", "staging"}:
            insecure_prefixes = ("dev-only", "replace-with", "changeme")
            if len(self.SECRET_KEY.strip()) < 32 or self.SECRET_KEY.lower().startswith(insecure_prefixes):
                raise ValueError(
                    "SECRET_KEY must be at least 32 characters and non-placeholder in production/staging."
                )
            if self.ENABLE_DEV_DEMO_ACCOUNTS:
                raise ValueError(
                    "ENABLE_DEV_DEMO_ACCOUNTS must be disabled in production/staging environments."
                )
        if not (
            0 <= self.RISK_THRESHOLD_MEDIUM < self.RISK_THRESHOLD_HIGH < self.RISK_THRESHOLD_CRITICAL <= 100
        ):
            raise ValueError(
                "Risk thresholds must satisfy 0 <= MEDIUM < HIGH < CRITICAL <= 100."
            )
        if self.ACCESS_TOKEN_EXPIRE_MINUTES <= 0 or self.REFRESH_TOKEN_EXPIRE_DAYS <= 0:
            raise ValueError("Token expiration values must be positive integers.")
        return self


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()


settings = get_settings()
