"""Firebase ID token verification and local-only DEV_AUTH_BYPASS dependency."""

from __future__ import annotations

import logging
import os
from functools import lru_cache
from typing import Any

import firebase_admin
from fastapi import Depends, Header
from firebase_admin import auth as firebase_auth
from pydantic import BaseModel

from .config import Settings, get_settings
from .errors import ApiError

logger = logging.getLogger(__name__)

ALLOWED_FIREBASE_PROVIDERS: frozenset[str] = frozenset({"google.com", "anonymous"})


class AuthenticatedUser(BaseModel):
    """Authenticated caller identity extracted from Firebase Auth or dev bypass."""

    uid: str
    sign_in_provider: str
    is_anonymous: bool = False


def is_running_on_cloud_run() -> bool:
    """Return True if executing inside a Cloud Run service or job container."""
    return bool(os.environ.get("K_SERVICE") or os.environ.get("CLOUD_RUN_JOB"))


def is_dev_auth_bypass_allowed(settings: Settings) -> bool:
    """Double-check runtime environment before allowing local auth bypass."""
    if not settings.dev_auth_bypass:
        return False
    if is_running_on_cloud_run() or settings.app_env.strip().lower() == "production":
        raise ApiError(
            status_code=500,
            code="INVALID_SECURITY_CONFIG",
            message="DEV_AUTH_BYPASS is forbidden on Cloud Run or in production.",
        )
    return True


@lru_cache(maxsize=1)
def _ensure_firebase_app(project_id: str) -> firebase_admin.App:
    """Lazily initialize default Firebase Admin app using ADC in cloud environments."""
    try:
        return firebase_admin.get_app()
    except ValueError:
        options = {"projectId": project_id} if project_id else None
        return firebase_admin.initialize_app(options=options)


def _decode_bearer_token(token: str, settings: Settings) -> dict[str, Any]:
    """Verify a Firebase ID token via firebase_admin.auth."""
    _ensure_firebase_app(settings.firebase_project_id)
    try:
        decoded: dict[str, Any] = firebase_auth.verify_id_token(token)
        return decoded
    except Exception as exc:
        logger.warning("Firebase token verification failed: %s", type(exc).__name__)
        raise ApiError(
            status_code=401,
            code="UNAUTHORIZED",
            message="Invalid or expired authentication token.",
        ) from exc


def _user_from_claims(claims: dict[str, Any]) -> AuthenticatedUser:
    uid = str(claims.get("uid") or claims.get("sub") or "").strip()
    if not uid:
        raise ApiError(
            status_code=401,
            code="UNAUTHORIZED",
            message="Authentication token is missing user identity.",
        )

    firebase_meta = claims.get("firebase")
    provider = ""
    if isinstance(firebase_meta, dict):
        provider = str(firebase_meta.get("sign_in_provider") or "").strip()

    if provider not in ALLOWED_FIREBASE_PROVIDERS:
        raise ApiError(
            status_code=403,
            code="FORBIDDEN",
            message="Unsupported authentication provider.",
        )

    return AuthenticatedUser(
        uid=uid,
        sign_in_provider=provider,
        is_anonymous=(provider == "anonymous"),
    )


async def get_current_user(
    authorization: str | None = Header(default=None),
    x_dev_user_id: str | None = Header(default=None),
    settings: Settings = Depends(get_settings),
) -> AuthenticatedUser:
    """FastAPI dependency returning the verified caller or local dev-bypass user."""
    if is_dev_auth_bypass_allowed(settings) and not authorization:
        dev_uid = (x_dev_user_id or "local-dev-user").strip() or "local-dev-user"
        return AuthenticatedUser(
            uid=dev_uid,
            sign_in_provider="dev_bypass",
            is_anonymous=True,
        )

    if not authorization or not authorization.lower().startswith("bearer "):
        raise ApiError(
            status_code=401,
            code="UNAUTHORIZED",
            message="Missing Bearer authentication token.",
        )

    token = authorization[7:].strip()
    if not token:
        raise ApiError(
            status_code=401,
            code="UNAUTHORIZED",
            message="Empty Bearer authentication token.",
        )

    claims = _decode_bearer_token(token, settings)
    return _user_from_claims(claims)

