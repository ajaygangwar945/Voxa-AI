from pathlib import Path
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables or .env."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Voxa-AI Sales Voice Agent"
    environment: str = "development"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    gemini_embedding_model: str = "gemini-embedding-001"

    mongodb_uri: str = ""
    mongodb_db: str = "voxa_ai"

    jwt_secret: str = "voxa-ai-dev-secret-change-in-production"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 1440

    max_upload_mb: int = 10
    cors_origins: List[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
    ]
    data_dir: str = str(Path(__file__).resolve().parents[1] / "data")

    google_calendar_credentials_path: str = ""
    google_calendar_id: str = "primary"

    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = "noreply@voxa-ai.local"

    @property
    def use_mongodb(self) -> bool:
        return bool(self.mongodb_uri.strip())

    @property
    def use_gemini(self) -> bool:
        return bool(self.gemini_api_key.strip())

    @property
    def use_google_calendar(self) -> bool:
        return bool(
            self.google_calendar_credentials_path.strip()
            and Path(self.google_calendar_credentials_path).exists()
        )

    @property
    def use_smtp(self) -> bool:
        return bool(self.smtp_host.strip() and self.smtp_user.strip())


settings = Settings()
