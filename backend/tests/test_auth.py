"""Unit tests for Firebase ID token auth verification and DEV_AUTH_BYPASS guards."""

from __future__ import annotations

import pytest
from fastapi import Depends, FastAPI
from fastapi.responses import JSONResponse
from fastapi.testclient import TestClient

try:
    from backend.api import auth as auth_module
    from backend.api.config import Settings, get_settings
    from backend.api.errors import ApiError
except ModuleNotFoundError:
    from api import auth as auth_module
    from api.config import Settings, get_settings
    from api.errors import ApiError


def _make_auth_app(settings: Settings) -> FastAPI:
    app = FastAPI()

    @app.exception_handler(ApiError)
    async def _handle_api_error(_request, exc: ApiError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"error": {"code": exc.code, "message": exc.message, "details": exc.details}},
        )

    app.dependency_overrides[get_settings] = lambda: settings

    @app.get("/whoami")
    async def whoami(
        user: auth_module.AuthenticatedUser = Depends(auth_module.get_current_user),
    ) -> dict[str, object]:
        return user.model_dump()

    return app


def test_missing_bearer_token_returns_401() -> None:
    """Missing Authorization header must return 401 when DEV_AUTH_BYPASS is false."""
    client = TestClient(_make_auth_app(Settings(_env_file=None, dev_auth_bypass=False)))
    res = client.get("/whoami")
    assert res.status_code == 401
    assert res.json()["error"]["code"] == "UNAUTHORIZED"


def test_valid_google_and_anonymous_tokens_accepted(monkeypatch: pytest.MonkeyPatch) -> None:
    """Mocked Firebase tokens for google.com and anonymous providers are accepted."""
    monkeypatch.setattr(auth_module, "_ensure_firebase_app", lambda _pid: object())
    client = TestClient(_make_auth_app(Settings(_env_file=None, dev_auth_bypass=False)))

    monkeypatch.setattr(
        auth_module.firebase_auth,
        "verify_id_token",
        lambda token: {"uid": "uid_google", "firebase": {"sign_in_provider": "google.com"}},
    )
    res_google = client.get("/whoami", headers={"Authorization": "Bearer fake-google-jwt"})
    assert res_google.status_code == 200
    assert res_google.json() == {
        "uid": "uid_google",
        "sign_in_provider": "google.com",
        "is_anonymous": False,
    }

    monkeypatch.setattr(
        auth_module.firebase_auth,
        "verify_id_token",
        lambda token: {"uid": "uid_anon", "firebase": {"sign_in_provider": "anonymous"}},
    )
    res_anon = client.get("/whoami", headers={"Authorization": "Bearer fake-anon-jwt"})
    assert res_anon.status_code == 200
    assert res_anon.json() == {
        "uid": "uid_anon",
        "sign_in_provider": "anonymous",
        "is_anonymous": True,
    }


def test_unsupported_provider_rejected_with_403(monkeypatch: pytest.MonkeyPatch) -> None:
    """Providers outside Google/Anonymous are rejected."""
    monkeypatch.setattr(auth_module, "_ensure_firebase_app", lambda _pid: object())
    monkeypatch.setattr(
        auth_module.firebase_auth,
        "verify_id_token",
        lambda token: {"uid": "uid_other", "firebase": {"sign_in_provider": "facebook.com"}},
    )
    client = TestClient(_make_auth_app(Settings(_env_file=None, dev_auth_bypass=False)))
    res = client.get("/whoami", headers={"Authorization": "Bearer fake-jwt"})
    assert res.status_code == 403
    assert res.json()["error"]["code"] == "FORBIDDEN"


def test_invalid_token_returns_401(monkeypatch: pytest.MonkeyPatch) -> None:
    """Invalid/expired Firebase token returns 401 UNAUTHORIZED."""
    monkeypatch.setattr(auth_module, "_ensure_firebase_app", lambda _pid: object())

    def _raise(_token: str) -> dict[str, object]:
        raise ValueError("Token expired")

    monkeypatch.setattr(auth_module.firebase_auth, "verify_id_token", _raise)
    client = TestClient(_make_auth_app(Settings(_env_file=None, dev_auth_bypass=False)))
    res = client.get("/whoami", headers={"Authorization": "Bearer bad-jwt"})
    assert res.status_code == 401
    assert res.json()["error"]["code"] == "UNAUTHORIZED"


def test_dev_auth_bypass_works_locally_and_fails_on_cloud_run(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """DEV_AUTH_BYPASS works locally but is blocked at runtime if K_SERVICE appears."""
    local_settings = Settings(_env_file=None, dev_auth_bypass=True)
    client = TestClient(_make_auth_app(local_settings))

    res = client.get("/whoami", headers={"X-Dev-User-Id": "judge-local"})
    assert res.status_code == 200
    assert res.json()["uid"] == "judge-local"
    assert res.json()["sign_in_provider"] == "dev_bypass"

    monkeypatch.setenv("K_SERVICE", "zameenguard-api")
    res_blocked = client.get("/whoami")
    assert res_blocked.status_code == 500
    assert res_blocked.json()["error"]["code"] == "INVALID_SECURITY_CONFIG"
