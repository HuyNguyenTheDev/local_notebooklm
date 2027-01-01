"""Application settings, read from environment variables or the root .env file."""

from functools import lru_cache
from typing import Self

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL


class Settings(BaseSettings):
    # Real environment variables take priority over .env.
    model_config = SettingsConfigDict(env_file=".env", env_ignore_empty=True, extra="ignore")

    # Browsers may call the API only from these addresses.
    cors_origins: list[str] = ["http://localhost:3000"]

    # Signs access tokens. Anyone who knows it can log in as any user.
    jwt_secret: SecretStr = Field(min_length=32)
    # Send login cookies over HTTPS only. Turn off for local development over plain HTTP.
    cookie_secure: bool = True

    postgres_host: str = "localhost"
    postgres_port: int = 5432
    postgres_db: str = "notebook"
    postgres_user: str = "notebook"
    postgres_password: SecretStr  # Required: the app refuses to start without it.

    # OpenRouter serves both the chat and the embedding model.
    openrouter_api_key: str = ""
    chat_model: str = "anthropic/claude-haiku-5.5"
    embed_model: str = "BAAI/bge-m3"
    # What each user may spend on AI in any 24 hours, in US dollars. 0 means no limit.
    daily_budget_usd: float = Field(default=0, ge=0)
    openrouter_site_url: str = ""
    openrouter_site_name: str = ""

    # Langfuse shows every step of the AI. Nothing is sent without both keys.
    langfuse_public_key: str = ""
    langfuse_secret_key: SecretStr = SecretStr("")
    langfuse_base_url: str = "https://cloud.langfuse.com"
    # Also send questions, answers and passages. Otherwise only names of steps, numbers and IDs.
    langfuse_send_content: bool = False

    # Cloudflare R2 keeps the uploaded files.
    r2_account_id: str = ""
    r2_bucket: str = ""
    r2_access_key_id: str = ""
    r2_secret_access_key: SecretStr = SecretStr("")
    max_upload_mb: int = 50
    max_pdf_pages: int = 1000

    redis_url: str = "redis://localhost:6379/0"

    # Qdrant holds the search index. Only a server that asks for a key needs one.
    qdrant_url: str = "http://localhost:6333"
    qdrant_api_key: SecretStr = SecretStr("")

    pdf_parse_api_url: str = ""

    chunk_size: int = 1024
    chunk_overlap: int = 128

    @model_validator(mode="after")
    def _reject_development_secret(self) -> Self:
        if self.cookie_secure and self.jwt_secret.get_secret_value().startswith("local_dev_only"):
            raise ValueError("JWT_SECRET is the public development value. Generate your own.")
        return self

    @property
    def database_url(self) -> URL:
        # URL.create escapes special characters in the password.
        return URL.create(
            "postgresql+asyncpg",
            username=self.postgres_user,
            password=self.postgres_password.get_secret_value(),
            host=self.postgres_host,
            port=self.postgres_port,
            database=self.postgres_db,
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()
