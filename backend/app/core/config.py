"""Application configuration loaded from environment variables."""

from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Centralized settings compatible with SQLite and PostgreSQL."""

    APP_NAME: str = "AI-Powered Invoice & Payment Reconciliation System"
    APP_ENV: str = "development"
    DEBUG: bool = True

    DATABASE_URL: str = f"sqlite:///{(BASE_DIR / 'reconciliation.db').as_posix()}"

    MAX_UPLOAD_SIZE_MB: int = 15
    UPLOAD_DIR: str = str(BASE_DIR / "uploads")

    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"

    OCR_ENGINE: str = "auto"
    TESSERACT_CMD: str = ""

    RECON_VENDOR_FUZZY_THRESHOLD: float = 80.0
    RECON_AMOUNT_TOLERANCE: float = 0.01
    RECON_PARTIAL_PAYMENT_MIN_RATIO: float = 0.05
    RECON_DATE_WINDOW_DAYS: int = 60

    model_config = SettingsConfigDict(
        env_file=[str(BASE_DIR.parent / ".env"), str(BASE_DIR / ".env")],
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def max_upload_bytes(self) -> int:
        return self.MAX_UPLOAD_SIZE_MB * 1024 * 1024

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def invoice_upload_dir(self) -> Path:
        path = Path(self.UPLOAD_DIR) / "invoices"
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def payment_upload_dir(self) -> Path:
        path = Path(self.UPLOAD_DIR) / "payments"
        path.mkdir(parents=True, exist_ok=True)
        return path


@lru_cache
def get_settings() -> Settings:
    return Settings()
