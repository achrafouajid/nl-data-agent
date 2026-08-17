from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import Optional


class Settings(BaseSettings):
    # App info
    APP_NAME: str = "Unified NL Data Agent"
    DEBUG: bool = False

    # Database URLs
    DB_URL: str = "postgresql://postgres:postgres_master_pass@localhost:5432/portfolio"
    DB_READONLY_URL: str = "postgresql://app_readonly:readonly_secure_pass@localhost:5432/portfolio"

    # LLM Settings
    LLM_PROVIDER: str = "mock"  # mock | groq | deepseek | gemini
    SLM_MODEL: str = "llama-3.1-8b-instant"
    MEDIUM_MODEL: str = "deepseek-chat"

    # API Keys
    GROQ_API_KEY: Optional[str] = None
    DEEPSEEK_API_KEY: Optional[str] = None
    GEMINI_API_KEY: Optional[str] = None

    # Embeddings
    EMBEDDING_PROVIDER: str = "local"
    EMBEDDING_MODEL_NAME: str = "sentence-transformers/all-MiniLM-L6-v2"
    EMBEDDING_DIM: int = 384

    # API Security
    API_KEY: Optional[str] = None  # When set, all endpoints require X-API-Key header

    # Cost optimization & limits
    MAX_TOKENS_ROUTER: int = 150
    MAX_TOKENS_SQL: int = 250
    MAX_TOKENS_SYNTHESIS: int = 500
    ENABLE_RESPONSE_CACHE: bool = True

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")


settings = Settings()
