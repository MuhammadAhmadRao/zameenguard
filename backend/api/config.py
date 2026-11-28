"""Environment-driven application configuration."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    app_name: str = "ZameenGuard"
    app_env: str = "development"
    log_level: str = "INFO"

    # Model IDs are loaded from environment; never hardcoded in source.
    gemini_model_orchestrator: str = ""
    gemini_model_vision: str = ""
    gemini_model_reasoning: str = ""
    gemini_model_report: str = ""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()

