from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from the repository-root .env file."""

    mongodb_uri: str = "mongodb://127.0.0.1:27017"
    mongodb_db: str = "twiggy_genie"
    jwt_secret_key: str = "development-only-change-me"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 720
    cors_origins: list[str] = ["http://localhost:5173"]
    # Public API origin used as the MCP resource-server issuer base.
    # Set this to the deployed API origin in production (no trailing /mcp).
    mcp_public_url: str = "http://127.0.0.1:8000"
    mcp_allowed_hosts: list[str] = ["127.0.0.1:*", "localhost:*", "[::1]:*"]
    mcp_allowed_origins: list[str] = [
        "http://127.0.0.1:*", "http://localhost:*", "http://[::1]:*"
    ]

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )


@lru_cache

def get_settings() -> Settings:
    return Settings()


settings = get_settings()
