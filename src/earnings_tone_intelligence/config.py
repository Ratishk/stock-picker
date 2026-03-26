from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Earnings Tone Intelligence"
    api_prefix: str = "/api/v1"
    database_url: str = "sqlite:///./data/earnings_tone.db"
    api_host: str = "127.0.0.1"
    api_port: int = 8000
    request_timeout_seconds: float = 20.0
    sec_user_agent: str = Field(
        default="earnings-tone-intelligence contact@example.com",
        alias="SEC_USER_AGENT",
    )
    alpha_vantage_api_key: str | None = None
    polygon_api_key: str | None = None
    reddit_user_agent: str = "earnings-tone-intelligence/0.1"
    bootstrap_demo_data: bool = True
    cors_origins: list[str] = Field(
        default_factory=lambda: [
            "http://127.0.0.1:3000",
            "http://localhost:3000",
            "http://127.0.0.1:3001",
            "http://localhost:3001",
        ]
    )

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        populate_by_name=True,
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
