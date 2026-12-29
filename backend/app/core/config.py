from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    APP_NAME: str = "ResearchHub"
    DATABASE_URL: str = "postgresql+asyncpg://researchhub:researchhub_secret_change_me@db:5432/researchhub"
    SYNC_DATABASE_URL: str = "postgresql+psycopg://researchhub:researchhub_secret_change_me@db:5432/researchhub"
    REDIS_URL: str = "redis://redis:6379/0"
    CELERY_BROKER_URL: str = "redis://redis:6379/0"
    CELERY_RESULT_BACKEND: str = "redis://redis:6379/1"

    ENCRYPTION_KEY: str = ""
    UPLOAD_DIR: str = "/app/uploads"

    # Default OpenAI-compatible LLM gateway config
    LLM_BASE_URL: str = "https://api.openai.com/v1"
    LLM_API_KEY: str = ""
    LLM_MODEL: str = "gpt-4o-mini"
    LLM_EMBEDDING_MODEL: str = "text-embedding-3-small"
    LLM_TEMPERATURE: float = 0.2

    # External academic APIs
    OPENALEX_EMAIL: str = "researcher@example.com"
    SEMANTIC_SCHOLAR_API_KEY: str = ""
    CROSSREF_MAILTO: str = "researcher@example.com"

    # Optional full-profile services
    GROBID_URL: str = "http://grobid:8070"
    LANGUAGETOOL_URL: str = "http://languagetool:8010"


@lru_cache
def get_settings() -> Settings:
    return Settings()
