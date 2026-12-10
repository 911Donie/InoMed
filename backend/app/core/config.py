from functools import lru_cache
from pathlib import Path
from typing import List
import os

from cryptography.fernet import Fernet
from pydantic_settings import BaseSettings, SettingsConfigDict


def _default_dev_fernet_key() -> str:
    # Deterministic only if not provided in dev; in production STORAGE_ENCRYPTION_KEY must be set via env.
    return os.environ.get("DEV_FALLBACK_FERNET_KEY") or Fernet.generate_key().decode("utf-8")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "MediBridge"
    APP_ENV: str = "development"
    DEBUG: bool = True
    API_V1_PREFIX: str = "/api/v1"

    DATABASE_URL: str = "sqlite:///./unifiedcare_dev.db"

    JWT_SECRET_KEY: str = ""
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    PASSWORD_RESET_EXPIRE_MINUTES: int = 15
    DOCUMENT_URL_SIGNING_KEY: str = ""
    STORAGE_ENCRYPTION_KEY: str = ""

    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"

    STORAGE_BACKEND: str = "local"
    LOCAL_STORAGE_PATH: str = "../storage/private"
    MAX_UPLOAD_SIZE_MB: int = 10

    S3_ENDPOINT_URL: str = ""
    S3_BUCKET_NAME: str = "unifiedcare-private-docs"
    S3_ACCESS_KEY_ID: str = ""
    S3_SECRET_ACCESS_KEY: str = ""
    S3_REGION: str = "ap-south-1"

    AI_PROVIDER: str = "rule_based"
    AI_API_KEY: str = ""
    AI_API_BASE_URL: str = ""
    AI_MODEL_NAME: str = ""

    # Google Meet teleconsultations (optional; manual Meet links are used when unset)
    GOOGLE_CLIENT_ID: str = ""
    GOOGLE_CLIENT_SECRET: str = ""
    GOOGLE_REFRESH_TOKEN: str = ""
    GOOGLE_CALENDAR_ID: str = "primary"

    LOGIN_RATE_LIMIT_ATTEMPTS: int = 10
    LOGIN_RATE_LIMIT_WINDOW_SECONDS: int = 300

    def model_post_init(self, __context) -> None:
        if self.APP_ENV != "development":
            missing = [
                name
                for name in ("JWT_SECRET_KEY", "DOCUMENT_URL_SIGNING_KEY", "STORAGE_ENCRYPTION_KEY")
                if not getattr(self, name) or "REPLACE_WITH" in getattr(self, name)
            ]
            if missing:
                raise RuntimeError(f"Missing required production secrets: {', '.join(missing)}")
        else:
            # Ephemeral per-process dev keys if env is unset (never hardcoded static secrets)
            if not self.JWT_SECRET_KEY or "REPLACE_WITH" in self.JWT_SECRET_KEY:
                self.JWT_SECRET_KEY = os.urandom(32).hex()
            if not self.DOCUMENT_URL_SIGNING_KEY or "REPLACE_WITH" in self.DOCUMENT_URL_SIGNING_KEY:
                self.DOCUMENT_URL_SIGNING_KEY = os.urandom(32).hex()
            if not self.STORAGE_ENCRYPTION_KEY or "REPLACE_WITH" in self.STORAGE_ENCRYPTION_KEY:
                self.STORAGE_ENCRYPTION_KEY = _default_dev_fernet_key()

    @property
    def cors_origins_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def resolved_storage_path(self) -> Path:
        p = Path(self.LOCAL_STORAGE_PATH)
        if not p.is_absolute():
            p = (Path(__file__).resolve().parents[2] / p).resolve()
        p.mkdir(parents=True, exist_ok=True)
        return p


@lru_cache
def get_settings() -> Settings:
    return Settings()

