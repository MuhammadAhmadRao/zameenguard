"""Tests for MOCK_PIPELINE extraction/analysis, SSE Last-Event-ID replay, and stubs."""

from __future__ import annotations

import json
import time

from fastapi.testclient import TestClient

try:
    from backend.api.config import Settings
    from backend.api.main import create_app
except ModuleNotFoundError:
    from api.config import Settings
    from api.main import create_app


def test_real_pipeline_endpoints_return_501_stubs_when_mock_disabled() -> None:
    """With MOCK_PIPELINE=false, /extract and /analyze return 501 PIPELINE_NOT_IMPLEMENTED."""
    client = TestClient(
        create_app(Settings(_env_file=None, dev_auth_bypass=True, mock_pipeline=False))
    )
    h = {"X-Dev-User-Id": "stub-user"}
    case_id = client.post("/api/v1/cases", json={"title": "Stub Case"}, headers=h).json()[
        "case_id"
    ]
    client.post(
        f"/api/v1/cases/{case_id}/documents",
        files={"file": ("deed.pdf", b"%PDF-1.4\nbody", "application/pdf")},
        headers=h,
    )

    ext_res = client.post(f"/api/v1/cases/{case_id}/extract", headers=h)
    assert ext_res.status_code == 501
    assert ext_res.json()["error"]["code"] == "PIPELINE_NOT_IMPLEMENTED"

    ana_res = client.post(
        f"/api/v1/cases/{case_id}/analyze",
        json={"confirm_all": True},
        headers=h,
    )
    assert ana_res.status_code == 501
    assert ana_res.json()["error"]["code"] == "PIPELINE_NOT_IMPLEMENTED"


def test_mock_pipeline_end_to_end_with_sse_replay_and_report() -> None:
    """MOCK_PIPELINE=true emits ordered SSE timeline events, supports Last-Event-ID, and builds report/PDF."""
    with TestClient(
        create_app(Settings(_env_file=None, dev_auth_bypass=True, mock_pipeline=True))
    ) as client:
        _run_mock_pipeline_assertions(client)


def _run_mock_pipeline_assertions(client: TestClient) -> None:
    h = {"X-Dev-User-Id": "mock-user"}

    case_id = client.post("/api/v1/cases", json={"title": "Mock Demo"}, headers=h).json()[
        "case_id"
    ]
    up = client.post(
        f"/api/v1/cases/{case_id}/documents",
        files={"file": ("fard.png", b"\x89PNG\r\n\x1a\ncontent", "image/png")},
        data={"document_type_hint": "fard"},
        headers=h,
    )
    doc_id = up.json()["document_id"]

    # Stage 1: Trigger mock extraction and consume until review_required appears in case detail
    ext_trigger = client.post(f"/api/v1/cases/{case_id}/extract", headers=h)
    assert ext_trigger.status_code == 202

    # Wait briefly for async mock extraction task via polling GET /cases/{id}
    detail = None
    for _ in range(40):
        detail = client.get(f"/api/v1/cases/{case_id}", headers=h).json()
        if detail["status"] == "REVIEW_REQUIRED":
            break
        time.sleep(0.03)
    assert detail is not None and detail["status"] == "REVIEW_REQUIRED"
    assert detail["extractions"][0]["fields"]["party_cnic_masked"]["value"] == "*****-****567-1"

    # HITL patch with an accidental unmasked CNIC -> must be redacted automatically
    patch_res = client.patch(
        f"/api/v1/cases/{case_id}/extractions/{doc_id}",
        json={
            "field_overrides": {
                "khasra_number": "142/9",
                "party_cnic_masked": "35202-7654321-9",
            },
            "confirmed": True,
        },
        headers=h,
    )
    assert patch_res.status_code == 200
    patched = patch_res.json()
    assert patched["confirmed_by_user"] is True
    assert patched["fields"]["khasra_number"]["value"] == "142/9"
    assert patched["fields"]["party_cnic_masked"]["value"] == "*****-****321-9"

    # Stage 2: Trigger mock analysis and stream SSE events
    ana_trigger = client.post(
        f"/api/v1/cases/{case_id}/analyze",
        json={"preferred_language": "ur", "confirm_all": True},
        headers=h,
    )
    assert ana_trigger.status_code == 202

    sse_events: list[tuple[int, str, dict[str, object]]] = []
    with client.stream("GET", f"/api/v1/cases/{case_id}/events", headers=h) as stream:
        assert stream.status_code == 200
        current_id = 0
        current_event = ""
        for raw_line in stream.iter_lines():
            line = raw_line.strip()
            if line.startswith("id: "):
                current_id = int(line[4:])
            elif line.startswith("event: "):
                current_event = line[7:]
            elif line.startswith("data: "):
                sse_events.append((current_id, current_event, json.loads(line[6:])))

    event_types = [ev[1] for ev in sse_events]
    assert "agent_started" in event_types
    assert "tool_called" in event_types
    assert "finding_raised" in event_types
    assert "finding_downgraded" in event_types
    assert event_types[-1] == "report_ready"

    # Verify Last-Event-ID replay returns only newer events
    midpoint_id = sse_events[-3][0]
    replayed: list[int] = []
    with client.stream(
        "GET",
        f"/api/v1/cases/{case_id}/events",
        headers={**h, "Last-Event-ID": str(midpoint_id)},
    ) as replay_stream:
        for raw_line in replay_stream.iter_lines():
            line = raw_line.strip()
            if line.startswith("id: "):
                replayed.append(int(line[4:]))
    assert replayed == [ev[0] for ev in sse_events if ev[0] > midpoint_id]

    # Verify report JSON + PDF download
    rep_res = client.get(f"/api/v1/cases/{case_id}/report", headers=h)
    assert rep_res.status_code == 200
    rep_json = rep_res.json()
    assert "NOT legal advice" in rep_json["disclaimer"]
    assert rep_json["language"] == "ur"
    assert len(rep_json["findings"]) == 2

    pdf_res = client.get(f"/api/v1/cases/{case_id}/report/pdf", headers=h)
    assert pdf_res.status_code == 200
    assert pdf_res.headers["content-type"] == "application/pdf"
    assert pdf_res.content.startswith(b"%PDF-1.4")
