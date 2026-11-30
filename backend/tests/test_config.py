"""Unit tests for environment configuration and Cloud Run safety guards."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

try:
    from backend.api.config import Settings
except ModuleNotFoundError:
    from api.config import Settings


def test_settings_defaults_are_safe() -> None:
    """Default settings must keep DEV_AUTH_BYPASS off and model IDs empty."""
    settings = Settings(_env_file=None)
    assert settings.dev_auth_bypass is False
    assert settings.mock_pipeline is False
    assert settings.gcp_project_id == "zameenguard"
    assert settings.gcp_region == "us-central1"
    assert settings.google_cloud_location == "us-central1"
    assert settings.gemini_model_vision == ""
    assert settings.gemini_model_reasoning == ""
    assert settings.gemini_model_report == ""
    assert settings.max_upload_bytes == 10_485_760
    assert settings.max_docs_per_case == 10


def test_settings_parses_comma_separated_cors_origins() -> None:
    """CORS_ALLOWED_ORIGINS parses comma-separated strings cleanly."""
    settings = Settings(
        _env_file=None,
        cors_allowed_origins="https://zameenguard.web.app, http://localhost:3000",
    )
    assert settings.cors_allowed_origins == [
        "https://zameenguard.web.app",
        "http://localhost:3000",
    ]


def test_dev_auth_bypass_rejected_on_cloud_run(monkeypatch: pytest.MonkeyPatch) -> None:
    """DEV_AUTH_BYPASS=true must raise ValidationError when K_SERVICE is set."""
    monkeypatch.setenv("K_SERVICE", "zameenguard-api")
    with pytest.raises(ValidationError, match="Cloud Run"):
        Settings(_env_file=None, dev_auth_bypass=True)


def test_dev_auth_bypass_rejected_in_production() -> None:
    """DEV_AUTH_BYPASS=true must raise ValidationError when app_env is production."""
    with pytest.raises(ValidationError, match="production"):
        Settings(_env_file=None, app_env="production", dev_auth_bypass=True)

