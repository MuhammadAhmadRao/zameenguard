"""Tests for case CRUD, upload validation, abuse protection, CORS, and delete cascade."""

from __future__ import annotations

from fastapi.testclient import TestClient

try:
    from backend.api.config import Settings
    from backend.api.main import create_app
except ModuleNotFoundError:
    from api.config import Settings
    from api.main import create_app


def _make_client(**overrides: object) -> TestClient:
    defaults: dict[str, object] = {
        "_env_file": None,
        "dev_auth_bypass": True,
        "mock_pipeline": False,
        "max_upload_bytes": 1024,
        "max_docs_per_case": 2,
        "max_cases_per_user": 2,
        "rate_limit_requests_per_minute": 50,
        "cors_allowed_origins": ["https://app.zameenguard.example"],
    }
    defaults.update(overrides)
    return TestClient(create_app(Settings(**defaults)))


def test_case_crud_ownership_and_delete_cascade() -> None:
    """Create, list, get, enforce owner check, upload, and cascade delete."""
    client = _make_client()
    h_u1 = {"X-Dev-User-Id": "user-1"}
    h_u2 = {"X-Dev-User-Id": "user-2"}

    create_res = client.post(
        "/api/v1/cases",
        json={"title": "Lahore Plot", "province": "punjab", "preferred_language": "en"},
        headers=h_u1,
    )
    assert create_res.status_code == 201
    case_id = create_res.json()["case_id"]

    assert len(client.get("/api/v1/cases", headers=h_u1).json()["cases"]) == 1
    assert client.get("/api/v1/cases", headers=h_u2).json()["cases"] == []
    assert client.get(f"/api/v1/cases/{case_id}", headers=h_u2).status_code == 403

    png_bytes = b"\x89PNG\r\n\x1a\n" + b"0" * 32
    up_res = client.post(
        f"/api/v1/cases/{case_id}/documents",
        files={"file": ("fard.png", png_bytes, "image/png")},
        data={"document_type_hint": "fard"},
        headers=h_u1,
    )
    assert up_res.status_code == 201
    assert up_res.json()["mime_type"] == "image/png"

    detail = client.get(f"/api/v1/cases/{case_id}", headers=h_u1).json()
    assert detail["document_count"] == 1
    assert "NOT legal advice" in detail["disclaimer"]

    del_res = client.delete(f"/api/v1/cases/{case_id}", headers=h_u1)
    assert del_res.status_code == 204
    assert client.get(f"/api/v1/cases/{case_id}", headers=h_u1).status_code == 404


def test_upload_magic_bytes_size_and_doc_limits() -> None:
    """Reject spoofed magic bytes, oversized files, and > max_docs_per_case."""
    client = _make_client(max_upload_bytes=128, max_docs_per_case=2)
    h = {"X-Dev-User-Id": "user-1"}
    case_id = client.post("/api/v1/cases", json={"title": "Limits"}, headers=h).json()[
        "case_id"
    ]

    # Spoofed extension/MIME: plain text pretending to be JPEG
    spoof = client.post(
        f"/api/v1/cases/{case_id}/documents",
        files={"file": ("fake.jpg", b"not-a-jpeg-file", "image/jpeg")},
        headers=h,
    )
    assert spoof.status_code == 415
    assert spoof.json()["error"]["code"] == "UNSUPPORTED_MEDIA_TYPE"

    # Oversized PDF
    big_pdf = client.post(
        f"/api/v1/cases/{case_id}/documents",
        files={"file": ("big.pdf", b"%PDF-1.4" + b"a" * 200, "application/pdf")},
        headers=h,
    )
    assert big_pdf.status_code == 413
    assert big_pdf.json()["error"]["code"] == "UPLOAD_TOO_LARGE"

    # Valid JPEG + WEBP (2 docs max), 3rd fails
    assert (
        client.post(
            f"/api/v1/cases/{case_id}/documents",
            files={"file": ("a.jpg", b"\xff\xd8\xff\xe0abc", "image/jpeg")},
            headers=h,
        ).status_code
        == 201
    )
    assert (
        client.post(
            f"/api/v1/cases/{case_id}/documents",
            files={"file": ("b.webp", b"RIFF\x00\x00\x00\x00WEBP", "image/webp")},
            headers=h,
        ).status_code
        == 201
    )
    third = client.post(
        f"/api/v1/cases/{case_id}/documents",
        files={"file": ("c.pdf", b"%PDF-1.4\n", "application/pdf")},
        headers=h,
    )
    assert third.status_code == 409
    assert third.json()["error"]["code"] == "MAX_DOCUMENTS_EXCEEDED"


def test_max_cases_per_user_and_rate_limit_and_cors() -> None:
    """Enforce per-user case cap, per-minute rate limit, and CORS headers."""
    client = _make_client(max_cases_per_user=1, rate_limit_requests_per_minute=3)
    h = {"X-Dev-User-Id": "user-cap"}

    r1 = client.post("/api/v1/cases", json={"title": "Case 1"}, headers=h)
    assert r1.status_code == 201
    r2 = client.post("/api/v1/cases", json={"title": "Case 2"}, headers=h)
    assert r2.status_code == 429
    assert r2.json()["error"]["code"] == "MAX_CASES_EXCEEDED"

    # 3rd request allowed, 4th hits rate limit
    assert client.get("/api/v1/cases", headers=h).status_code == 200
    r4 = client.get("/api/v1/cases", headers=h)
    assert r4.status_code == 429
    assert r4.json()["error"]["code"] == "RATE_LIMIT_EXCEEDED"

    # CORS preflight check
    cors_res = client.options(
        "/api/v1/cases",
        headers={
            "Origin": "https://app.zameenguard.example",
            "Access-Control-Request-Method": "POST",
        },
    )
    assert cors_res.status_code == 200
    assert (
        cors_res.headers.get("access-control-allow-origin")
        == "https://app.zameenguard.example"
    )

