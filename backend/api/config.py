"""Environment-driven application configuration."""

from __future__ import annotations

import logging
import os
from functools import lru_cache
from typing import Annotated

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded strictly from environment variables."""

    app_name: str = "ZameenGuard"
    app_env: str = "development"
    log_level: str = "INFO"
    port: int = 8080
    cors_allowed_origins: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: [
            "http://localhost:3000",
            "http://localhost:8080",
            "http://127.0.0.1:8080",
        ]
    )

    # GCP & Vertex AI (no hardcoded secrets or API keys)
    google_genai_use_vertexai: bool = True
    gcp_project_id: str = "zameenguard"
    gcp_region: str = "us-central1"
    google_cloud_project: str = "zameenguard"
    google_cloud_location: str = "us-central1"

    # Model IDs loaded from environment; empty until verified against official docs
    gemini_model_vision: str = ""
    gemini_model_reasoning: str = ""
    gemini_model_report: str = ""
    gemini_model_orchestrator: str = ""

    # Cloud Storage, Firestore & Firebase Auth
    gcs_bucket: str = ""
    firestore_database: str = "(default)"
    firebase_project_id: str = "zameenguard"

    # Local-only flags
    dev_auth_bypass: bool = False
    mock_pipeline: bool = False
    province_pack: str = "punjab"

    # Upload & abuse-protection limits
    max_upload_bytes: int = Field(default=10_485_760, ge=1)
    max_docs_per_case: int = Field(default=10, ge=1)
    max_cases_per_user: int = Field(default=20, ge=1)
    rate_limit_requests_per_minute: int = Field(default=60, ge=1)

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @field_validator("cors_allowed_origins", mode="before")
    @classmethod
    def _parse_cors_origins(cls, value: object) -> list[str]:
        if isinstance(value, str):
            return [item.strip() for item in value.split(",") if item.strip()]
        if isinstance(value, list):
            return [str(item).strip() for item in value if str(item).strip()]
        raise ValueError("cors_allowed_origins must be a comma-separated string or list.")

    @model_validator(mode="after")
    def _guard_dev_auth_bypass(self) -> Settings:
        """Prevent DEV_AUTH_BYPASS from ever running on Cloud Run or in production."""
        if not self.dev_auth_bypass:
            return self
        running_on_cloud_run = bool(
            os.environ.get("K_SERVICE") or os.environ.get("CLOUD_RUN_JOB")
        )
        if running_on_cloud_run or self.app_env.strip().lower() == "production":
            raise ValueError(
                "DEV_AUTH_BYPASS cannot be enabled in production or on Cloud Run."
            )
        return self


def configure_logging(log_level: str) -> None:
    """Configure standard-library logging without exposing PII."""
    level = getattr(logging, log_level.upper(), logging.INFO)
    logging.basicConfig(
        level=level,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
