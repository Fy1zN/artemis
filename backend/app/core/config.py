from typing import List
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(Path(__file__).parent.parent.parent / ".env"),
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )
    ENVIRONMENT: str = "development"
    DEBUG: bool = True
    SECRET_KEY: str = "keep it urself"
    ALLOWED_ORIGINS: List[str] = ["http://localhost:3000"]
    DATABASE_URL: str = "postgresql+asyncpg://user:password@localhost:5432/dbname"
    FIREBASE_PROJECT_ID: str = ""
    FIREBASE_SERVICE_ACCOUNT_PATH: str = "firebase-service-account.json"
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    OLLAMA_EMBED_MODEL: str = "nomic-embed-text"
    OLLAMA_INFERENCE_MODEL: str = "qwen3:8b"
    MODEL_CHECKPOINT_PATH: str = "/data/models/seq2seq_best.pt"
    RECOVERY_CONFIDENCE_THRESHOLD: float = 0.75


settings = Settings()